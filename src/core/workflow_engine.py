# -*- coding: utf-8 -*-
"""
工作流引擎 - 管理小说创作的各阶段流程
"""
import os
from typing import Dict, Any, Optional, List, Callable
from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime
from collections import OrderedDict
import asyncio
import json
import logging
import threading
import hashlib
import importlib.util

try:
    from . import cross_process_lock
except ImportError:
    # 兼容测试用 importlib.spec_from_file_location 独立加载本模块（无父包）的场景
    _lock_spec = importlib.util.spec_from_file_location(
        "cross_process_lock_ctx",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "cross_process_lock.py"),
    )
    cross_process_lock = importlib.util.module_from_spec(_lock_spec)
    _lock_spec.loader.exec_module(cross_process_lock)

try:
    from . import workflow_state_store as _state_store
except Exception:
    # 独立加载（无父包 / 无 DB 依赖）时降级为纯文件模式，保证本模块可单测。
    class _NoDBStore:
        @staticmethod
        def is_enabled():
            return False

        @staticmethod
        def empty_payload():
            return {
                "current_phase": "init",
                "phase_history": [],
                "phase_locked": False,
                "user_confirmations": {},
            }

        @staticmethod
        def load(key):
            return None

        @staticmethod
        def mutate(key, op, max_retries=1):
            return None

        @staticmethod
        def delete(key):
            pass

    _state_store = _NoDBStore()

logger = logging.getLogger(__name__)


class _PersistentDict(dict):
    """变更时把「增量操作」交给 sink 的字典。

    工作流状态里有 user_confirmations[key]=... 这类直接改可变引用的写法，
    纯 setter 拦截不到；用自保存容器在写入点发操作，调用方无需改动。

    sink 收到 (key, operation)，operation 在 DB 最新 payload 上重放（乐观锁），
    而不是把本进程的整段旧状态覆盖回去——后者正是 L3 丢失更新的根因。
    """

    def __init__(self, *args, _sink=None, _key=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._sink = _sink
        self._key = _key

    def _emit(self, operation):
        if self._sink is not None and self._key is not None:
            self._sink(self._key, operation)

    def __setitem__(self, key, value):
        super().__setitem__(key, value)
        self._emit(lambda p: p.setdefault("user_confirmations", {}).__setitem__(key, value))

    def __delitem__(self, key):
        super().__delitem__(key)
        self._emit(lambda p: p.setdefault("user_confirmations", {}).pop(key, None))

    def update(self, *args, **kwargs):
        super().update(*args, **kwargs)
        merged = dict(*args, **kwargs)
        self._emit(lambda p: p.setdefault("user_confirmations", {}).update(merged))

    def pop(self, *args):
        result = super().pop(*args)
        key = args[0] if args else None
        self._emit(lambda p: p.setdefault("user_confirmations", {}).pop(key, None))
        return result

    def clear(self):
        super().clear()
        self._emit(lambda p: p.setdefault("user_confirmations", {}).clear())


class _PersistentList(list):
    """变更时把「增量操作」交给 sink 的列表（用于 phase_history.append）。"""

    def __init__(self, *args, _sink=None, _key=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._sink = _sink
        self._key = _key

    def _emit(self, operation):
        if self._sink is not None and self._key is not None:
            self._sink(self._key, operation)

    @staticmethod
    def _history(p):
        items = p.setdefault("phase_history", [])
        return items if isinstance(items, list) else p.__setitem__("phase_history", []) or p["phase_history"]

    def append(self, item):
        super().append(item)
        payload_item = _serialize_phase_result(item)
        self._emit(lambda p: self._history(p).append(payload_item))

    def extend(self, items):
        super().extend(items)
        payload_items = [_serialize_phase_result(i) for i in items]
        self._emit(lambda p: self._history(p).extend(payload_items))

    def insert(self, index, item):
        super().insert(index, item)
        payload_item = _serialize_phase_result(item)
        self._emit(lambda p: self._history(p).insert(index, payload_item))

    def __setitem__(self, key, value):
        super().__setitem__(key, value)
        payload_value = _serialize_phase_result(value)
        self._emit(lambda p: self._history(p).__setitem__(key, payload_value))

    def __delitem__(self, key):
        super().__delitem__(key)
        self._emit(lambda p: self._history(p).__delitem__(key))

    def pop(self, *args):
        result = super().pop(*args)
        self._emit(lambda p: self._history(p).pop(*args))
        return result

    def clear(self):
        super().clear()
        self._emit(lambda p: self._history(p).clear())


def _atomic_write_json(path: str, obj) -> None:
    """标准库原子写，避免 workflow 模块依赖 src.utils（便于独立测试）。"""
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _default_state_root() -> str:
    """状态文件根目录：优先专用环境变量，其次复用项目统一 DATA_DIR。

    不直接 import src.config 是为了让本模块保持纯标准库、便于独立测试；
    这里的回退路径与 config.DATA_DIR 的默认约定保持一致。
    """
    override = os.environ.get("OPENNOVEL_WORKFLOW_STATE_DIR")
    if override:
        return override
    data_dir = os.environ.get("OPENNOVEL_DATA_DIR")
    if not data_dir:
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        data_dir = os.path.join(project_root, "data")
    return os.path.join(data_dir, "workflow_state")


def _json_safe(value: Any, _depth: int = 0) -> Any:
    """把值收敛为可 JSON 序列化的形式，避免落盘因脏数据失败。

    Agent 输出原则上都是 str，但 PhaseResult.content 是 Dict[str, Any]，
    一旦混入自定义对象 / set 等，json.dump 会抛 TypeError 反噬创作主流程。
    这里做有损降级：能存原值就存原值，存不了就存可读的字符串表示。

    深度截断是主动的，不依赖 json.dumps 抛 RecursionError——后者在不同
    Python 版本（3.12/3.13）的 C 加速器上行为不一致，会导致清洗结果漂移。
    """
    if _depth > MAX_JSON_DEPTH:
        return "<unserializable: max depth exceeded>"
    if isinstance(value, dict):
        return {str(k): _json_safe(v, _depth + 1) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v, _depth + 1) for v in value]
    try:
        json.dumps(value)
        return value
    except (TypeError, ValueError):
        try:
            return repr(value)
        except RecursionError:
            return "<unserializable: max depth exceeded>"


def _serialize_phase_result(result: "PhaseResult") -> Any:
    if isinstance(result, dict):
        return {k: _json_safe(v) for k, v in result.items()}
    if hasattr(result, "phase") and hasattr(result, "timestamp"):
        # 只清洗内容字段，保留结构本身：这样反序列化仍能还原 PhaseResult，
        # 脏数据只影响它自己的 content，不污染整条历史记录。
        return {
            "phase": result.phase.value if isinstance(result.phase, Phase) else result.phase,
            "success": getattr(result, "success", True),
            "content": _json_safe(getattr(result, "content", {})),
            "feedback_required": getattr(result, "feedback_required", False),
            "error": _json_safe(getattr(result, "error", None)),
            "timestamp": result.timestamp,
        }
    # 兜底：字符串等原始值原样保留，避免历史数据/测试桩触发 AttributeError
    return _json_safe(result)


def _deserialize_phase_result(data: Dict[str, Any]) -> Any:
    if not isinstance(data, dict):
        return data
    try:
        return PhaseResult(
            phase=Phase(data.get("phase", Phase.INIT.value)),
            success=data.get("success", True),
            content=data.get("content", {}),
            feedback_required=data.get("feedback_required", False),
            error=data.get("error"),
            timestamp=data.get("timestamp", ""),
        )
    except (ValueError, TypeError):
        return data


# 工作流是跨请求状态机：磁盘为准，进程内 LRU 只做热缓存。
# 这样既保留跨请求连续，又能在服务重启 / 超过缓存上限后从磁盘恢复。
MAX_WORKFLOW_STATES = 50
# 单个项目的阶段历史只保留最近 N 条，避免长篇项目状态文件无限增长。
MAX_PHASE_HISTORY = 100
# 状态序列化的最大嵌套深度：超过则降级为占位串，避免深层结构拖垮落盘。
MAX_JSON_DEPTH = 50
_workflow_states: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
_state_lock = threading.RLock()
_state_root: str = _default_state_root()


def _trim_history(history: Any) -> list:
    """只保留最近 MAX_PHASE_HISTORY 条阶段记录。

    非法类型直接返回空列表，与读路径的防御性校验一致。
    """
    if not isinstance(history, list):
        return []
    return history[-MAX_PHASE_HISTORY:]


class Phase(Enum):
    """创作阶段枚举"""
    INIT = "init"
    WORLD_BUILDING = "world_building"
    CHARACTER_DESIGN = "character_design"
    OUTLINE = "outline"
    WRITING = "writing"
    REVIEW = "review"

@dataclass
class PhaseResult:
    """阶段执行结果"""
    phase: Phase
    success: bool
    content: Dict[str, Any]
    feedback_required: bool = False
    error: Optional[str] = None
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())

@dataclass 
class PhaseConfig:
    """阶段配置"""
    name: str
    leader: str
    collaborators: List[str]
    description: str
    outputs: List[str]

class WorkflowEngine:
    """
    工作流引擎 - 协调多Agent完成小说创作
    
    Phase 1: 项目初始化 - 确定书名、主角、模型配置
    Phase 2: 世界观构建 - 世建主导，科渊/史料协作
    Phase 3: 角色设计 - 人设主导，情策/世建协作
    Phase 4: 大纲规划 - 情策主导，世建/人设协作
    Phase 5: 正文撰写 - 笔墨主笔，全员协作
    Phase 6: 审核修订 - 校审主导，全员参与
    """
    
    PHASE_ORDER = [
        Phase.INIT, 
        Phase.WORLD_BUILDING, 
        Phase.CHARACTER_DESIGN, 
        Phase.OUTLINE, 
        Phase.WRITING, 
        Phase.REVIEW
    ]
    
    PHASE_CONFIGS = {
        Phase.INIT: PhaseConfig(
            name="项目初始化",
            leader="世建",
            collaborators=[],
            description="确定书名、主角名字、模型配置",
            outputs=["书名确认", "主角设定", "模型映射"]
        ),
        Phase.WORLD_BUILDING: PhaseConfig(
            name="世界观构建",
            leader="世建",
            collaborators=["科渊", "史料"],
            description="构建世界观体系、力量规则、势力架构",
            outputs=["世界观手册"]
        ),
        Phase.CHARACTER_DESIGN: PhaseConfig(
            name="角色设计",
            leader="人设",
            collaborators=["情策", "世建"],
            description="设计主角、配角、反派及关系网络",
            outputs=["角色档案库"]
        ),
        Phase.OUTLINE: PhaseConfig(
            name="大纲规划",
            leader="情策",
            collaborators=["世建", "人设"],
            description="规划卷结构、章节大纲、伏笔分布",
            outputs=["总大纲", "分卷大纲", "伏笔追踪表"]
        ),
        Phase.WRITING: PhaseConfig(
            name="正文撰写",
            leader="笔墨",
            collaborators=["世建", "情策", "人设", "科渊", "史料"],
            description="撰写各章节正文",
            outputs=["章节正文"]
        ),
        Phase.REVIEW: PhaseConfig(
            name="审核修订",
            leader="校审",
            collaborators=["世建", "情策", "人设"],
            description="质量检查、一致性审核、修改完善",
            outputs=["修订建议", "定稿章节"]
        )
    }
    
    def _state_key(self) -> str:
        """按项目持久化；无项目上下文时退化为按用户，避免不同作者串台。"""
        project_id = None
        if self.project_manager is not None:
            current = getattr(self.project_manager, "current_project", None)
            project_id = getattr(current, "project_id", None)
        if not project_id:
            try:
                from . import usage_scope
                project_id = usage_scope.current_project_id()
            except Exception:
                project_id = None
        if project_id:
            return f"project:{project_id}"

        user_id = None
        try:
            from . import usage_scope
            user_id = usage_scope.current_user_id()
        except Exception:
            user_id = None
        return f"user:{user_id}" if user_id else "global"

    @staticmethod
    def _state_file(key: str) -> str:
        # 可读前缀 + key 全量哈希：不同 key 即使过滤后同名也不会碰撞，
        # 同时仍可从文件名大致看出是哪个项目/用户，便于排查。
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in key)[:40]
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]
        return os.path.join(_state_root, f"workflow_{safe}_{digest}.json")

    @staticmethod
    def _payload_to_state(payload: Any) -> Optional[Dict[str, Any]]:
        """把序列化 payload 转成运行时 state，字段非法返回 None（自愈重建）。

        DB 行与 JSON 文件共用这份校验，避免两条读路径行为漂移。
        """
        if not isinstance(payload, dict):
            return None
        try:
            phase = Phase(payload.get("current_phase", Phase.INIT.value))
        except (ValueError, TypeError):
            phase = Phase.INIT
        raw_history = payload.get("phase_history", [])
        if not isinstance(raw_history, list):
            return None
        raw_confirmations = payload.get("user_confirmations", {})
        if not isinstance(raw_confirmations, dict):
            return None
        return {
            "current_phase": phase,
            "phase_history": _trim_history(
                [_deserialize_phase_result(r) for r in raw_history]
            ),
            "phase_locked": bool(payload.get("phase_locked", False)),
            "user_confirmations": dict(raw_confirmations),
        }

    @staticmethod
    def _state_to_payload(target: Dict[str, Any]) -> Dict[str, Any]:
        """运行时 state → 可序列化 payload，复用统一清洗/裁剪。"""
        phase = target["current_phase"]
        return {
            "current_phase": phase.value if isinstance(phase, Phase) else phase,
            "phase_history": [
                _serialize_phase_result(r) for r in _trim_history(target["phase_history"])
            ],
            "phase_locked": target["phase_locked"],
            "user_confirmations": dict(target["user_confirmations"]),
        }

    def _load_state_from_disk(self, key: str) -> Optional[Dict[str, Any]]:
        """读取权威状态：DB 优先，miss 回退 JSON 文件。

        JSON→DB 阶段一：DB 是权威读源，文件保留为回滚快照/迁移引导源。
        损坏或 DB 不可用时统一返回 None，让调用方用 INIT 干净重建。
        """
        if _state_store.is_enabled():
            loaded = _state_store.load(key)
            if loaded is not None:
                payload, _version = loaded
                return self._payload_to_state(payload)
        path = self._state_file(key)
        if not os.path.exists(path):
            return None
        try:
            with cross_process_lock.exclusive_file_lock(path):
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            return self._payload_to_state(data)
        except (OSError, ValueError, TypeError, AttributeError, KeyError, TimeoutError):
            return None

    def _bootstrap_db_from_file(self, key: str) -> None:
        """DB 启用但尚无该 key 时，把历史 JSON 文件灌入 DB（迁移不丢历史）。"""
        path = self._state_file(key)
        if not os.path.exists(path):
            return
        try:
            with cross_process_lock.exclusive_file_lock(path):
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            if not isinstance(data, dict):
                return
            payload = self._payload_to_state(data)
            if payload is None:
                return
            # version=0 → INSERT OR IGNORE：并发下只有一个 worker 引导成功
            _state_store.save_full(key, self._state_to_payload(payload), 0)
        except (OSError, ValueError, TypeError, AttributeError, KeyError,
                TimeoutError, RecursionError):
            logger.debug("工作流状态 DB 引导跳过（key=%s）", key, exc_info=True)

    def _write_file_snapshot(self, key: str, payload: Dict[str, Any]) -> None:
        """双写：把新 payload 原子写回 JSON 文件（回滚快照），失败只告警。"""
        try:
            with cross_process_lock.exclusive_file_lock(self._state_file(key)):
                _atomic_write_json(self._state_file(key), payload)
        except (OSError, TypeError, ValueError, RecursionError, TimeoutError):
            logger.debug("工作流状态文件快照跳过（key=%s）", key, exc_info=True)

    def _sync_cache(self, key: str, payload: Dict[str, Any]) -> None:
        """用最新 payload 刷新进程内热缓存，保证后续读取立刻看到合并结果。"""
        state = self._payload_to_state(payload)
        if state is None:
            return
        with _state_lock:
            self._wrap_containers(key, state)
            _workflow_states[key] = state
            _workflow_states.move_to_end(key)
            while len(_workflow_states) > MAX_WORKFLOW_STATES:
                evicted_key, _ = _workflow_states.popitem(last=False)
                self._persist_state(evicted_key)

    def _wrap_containers(self, key: str, state: Dict[str, Any]) -> Dict[str, Any]:
        """装上自保存容器：原地 append / [key]= 自动走增量操作。"""
        state["phase_history"] = _PersistentList(
            _trim_history(state["phase_history"]),
            _sink=self._apply_operation, _key=key,
        )
        state["user_confirmations"] = _PersistentDict(
            state["user_confirmations"],
            _sink=self._apply_operation, _key=key,
        )
        return state

    def _apply_operation(self, key: str, operation) -> None:
        """把一次增量变更原子应用到权威状态（DB 乐观锁 / 文件整段锁）。

        两个 worker 并发 append 时，各自都在「读到的最新版本」上重放自己的
        操作，因此历史条数 == 请求数——这正是阶段一要消除的 L3 丢失更新。
        """
        if _state_store.is_enabled():
            if _state_store.load(key) is None:
                self._bootstrap_db_from_file(key)
            result = _state_store.mutate(key, operation)
            if result is not None:
                payload, _ = result
                self._write_file_snapshot(key, payload)
                self._sync_cache(key, payload)
                return
        # DB 关闭 / 不可用：文件降级路径也要把「读-改-写」整段包进跨进程锁
        self._apply_operation_file(key, operation)

    def _apply_operation_file(self, key: str, operation) -> None:
        """纯文件模式的整段原子读-改-写（跨进程锁覆盖整段，不丢更新）。"""
        path = self._state_file(key)
        try:
            with cross_process_lock.exclusive_file_lock(path):
                payload = None
                if os.path.exists(path):
                    with open(path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    # 与读路径同款校验：损坏结构直接丢弃，用 INIT 重建
                    state = self._payload_to_state(data)
                    if state is not None:
                        payload = self._state_to_payload(state)
                if payload is None:
                    payload = _state_store.empty_payload()
                operation(payload)
                payload["phase_history"] = _trim_history(
                    payload.get("phase_history", [])
                )
                _atomic_write_json(path, payload)
            self._sync_cache(key, payload)
        except (OSError, ValueError, TypeError, AttributeError, KeyError,
                RecursionError, TimeoutError):
            logger.debug("工作流状态文件增量落盘跳过（key=%s）", key, exc_info=True)

    def _persist_state(self, key: str, state: Optional[Dict[str, Any]] = None) -> None:
        """整段覆盖写（兼容入口）：LRU 淘汰前的兜底落盘。

        业务写入已全部改走 _apply_operation 的增量路径；这里只做 best-effort
        快照，DB 与文件都写，任何失败静默降级，不反噬主流程。
        """
        with _state_lock:
            try:
                target = state if state is not None else _workflow_states.get(key)
                if target is None:
                    return
                # 保留旧契约：就地裁剪并维持自保存容器，避免裁剪后 append 不再落盘
                trimmed = _trim_history(target["phase_history"])
                if len(trimmed) != len(target["phase_history"]):
                    target["phase_history"] = _PersistentList(
                        trimmed, _sink=self._apply_operation, _key=key
                    )
                payload = self._state_to_payload(target)
                self._write_file_snapshot(key, payload)
                if _state_store.is_enabled():
                    loaded = _state_store.load(key)
                    version = loaded[1] if loaded is not None else 0
                    if version == 0:
                        self._bootstrap_db_from_file(key)
                        loaded = _state_store.load(key)
                        version = loaded[1] if loaded is not None else 0
                    _state_store.save_full(key, payload, version)
            except (OSError, TypeError, ValueError, AttributeError, KeyError,
                    RecursionError, TimeoutError):
                logger.debug("工作流状态整段落盘跳过（key=%s）", key, exc_info=True)

    def _state(self) -> Dict[str, Any]:
        key = self._state_key()
        with _state_lock:
            if key not in _workflow_states:
                loaded = self._load_state_from_disk(key)
                if loaded is None:
                    loaded = {
                        "current_phase": Phase.INIT,
                        "phase_history": [],
                        "phase_locked": False,
                        "user_confirmations": {},
                    }
                _workflow_states[key] = self._wrap_containers(key, loaded)
            _workflow_states.move_to_end(key)
            while len(_workflow_states) > MAX_WORKFLOW_STATES:
                evicted_key, _ = _workflow_states.popitem(last=False)
                # 淘汰前先落盘，避免热缓存挤出后状态丢失
                self._persist_state(evicted_key)
            return _workflow_states[key]

    @property
    def current_phase(self) -> Phase:
        return self._state()["current_phase"]

    @current_phase.setter
    def current_phase(self, value: Phase) -> None:
        key = self._state_key()
        self._state()  # 确保缓存已初始化
        raw = value.value if isinstance(value, Phase) else value
        self._apply_operation(key, lambda p: p.__setitem__("current_phase", raw))

    @property
    def phase_history(self) -> List[PhaseResult]:
        return self._state()["phase_history"]

    @property
    def phase_locked(self) -> bool:
        return self._state()["phase_locked"]

    @phase_locked.setter
    def phase_locked(self, value: bool) -> None:
        key = self._state_key()
        self._state()
        self._apply_operation(key, lambda p: p.__setitem__("phase_locked", bool(value)))

    @property
    def user_confirmations(self) -> Dict[str, bool]:
        return self._state()["user_confirmations"]

    def __init__(self, agents: Dict[str, Any], project_manager: Any):
        self.agents = agents
        self.project_manager = project_manager
        
    def get_current_phase(self) -> Phase:
        """获取当前阶段"""
        return self.current_phase
    
    def get_phase_config(self, phase: Phase = None) -> PhaseConfig:
        """获取阶段配置"""
        if phase is None:
            phase = self.current_phase
        return self.PHASE_CONFIGS.get(phase)
    
    def get_phase_leader(self) -> str:
        """获取当前阶段主导Agent"""
        config = self.get_phase_config()
        return config.leader if config else "世建"
    
    def get_collaborators(self) -> List[str]:
        """获取当前阶段协作Agent列表"""
        config = self.get_phase_config()
        return config.collaborators if config else []
    
    def advance_phase(self) -> bool:
        """推进到下一阶段"""
        if self.phase_locked:
            return False
        
        idx = self.PHASE_ORDER.index(self.current_phase)
        if idx < len(self.PHASE_ORDER) - 1:
            self.current_phase = self.PHASE_ORDER[idx + 1]
            self.phase_locked = False
            return True
        return False
    
    def lock_phase(self) -> None:
        """锁定当前阶段（用户确认后）"""
        self.phase_locked = True
        
    def unlock_phase(self) -> None:
        """解锁阶段"""
        self.phase_locked = False
    
    async def execute_phase(self, input_data: Dict[str, Any]) -> PhaseResult:
        """
        执行当前阶段
        
        Args:
            input_data: 阶段输入数据
            
        Returns:
            PhaseResult: 阶段执行结果
        """
        config = self.get_phase_config()
        leader_agent = self.agents.get(config.leader)
        
        if not leader_agent:
            return PhaseResult(
                phase=self.current_phase,
                success=False,
                content={},
                error=f"主导Agent {config.leader} 未找到"
            )
        
        try:
            # 主导Agent处理
            result = await leader_agent.process(input_data)
            
            if not result.success:
                return PhaseResult(
                    phase=self.current_phase,
                    success=False,
                    content={},
                    error=result.error
                )
            
            # 记录阶段结果
            phase_result = PhaseResult(
                phase=self.current_phase,
                success=True,
                content={"leader_output": result.content},
                feedback_required=True  # 需要用户确认
            )
            
            self.phase_history.append(phase_result)
            return phase_result
            
        except Exception as e:
            return PhaseResult(
                phase=self.current_phase,
                success=False,
                content={},
                error=str(e)
            )
    
    async def collaborative_discussion(
        self, 
        topic: str, 
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        协作讨论 - 主导Agent发起，协作Agent参与
        
        Args:
            topic: 讨论主题
            context: 讨论上下文
            
        Returns:
            各Agent的讨论结果
        """
        config = self.get_phase_config()
        results = {}
        
        # 主导Agent先发言
        leader = self.agents.get(config.leader)
        leader_opinion = ""
        if leader:
            leader_result = await leader.process({
                "task": "discuss",
                "topic": topic,
                "role": "leader",
                **context
            })
            leader_opinion = leader_result.content if leader_result.success else ""
            results[config.leader] = leader_opinion

        # 协作Agent并行参与（互不依赖，只需看到主导Agent的意见）
        collab_names = [
            name for name in config.collaborators if self.agents.get(name)
        ]
        if collab_names:
            async def _collab(name: str) -> Any:
                agent = self.agents[name]
                res = await agent.process({
                    "task": "discuss",
                    "topic": topic,
                    "role": "collaborator",
                    "leader_opinion": leader_opinion,
                    **context
                })
                return name, res

            collab_results = await asyncio.gather(
                *(_collab(name) for name in collab_names),
                return_exceptions=True
            )
            for item in collab_results:
                if isinstance(item, Exception):
                    continue
                name, res = item
                results[name] = res.content if res.success else str(res.error)

        return results
    
    def record_confirmation(self, phase: Phase, confirmed: bool) -> None:
        """记录用户确认"""
        key = f"{phase.value}_{datetime.now().isoformat()}"
        self.user_confirmations[key] = confirmed
        
    def get_progress(self) -> Dict[str, Any]:
        """获取工作流进度"""
        config = self.get_phase_config()
        total_phases = len(self.PHASE_ORDER)
        current_idx = self.PHASE_ORDER.index(self.current_phase)
        
        return {
            "current_phase": self.current_phase.value,
            "phase_name": config.name if config else "",
            "phase_leader": config.leader if config else "",
            "phase_locked": self.phase_locked,
            "progress_percent": round((current_idx / total_phases) * 100, 1),
            "completed_phases": current_idx,
            "total_phases": total_phases,
            "history_count": len(self.phase_history)
        }
    
    def get_phase_history(self) -> List[Dict[str, Any]]:
        """获取阶段历史记录"""
        return [
            {
                "phase": r.phase.value,
                "success": r.success,
                "timestamp": r.timestamp,
                "error": r.error
            }
            for r in self.phase_history
        ]
    
    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典"""
        return {
            "current_phase": self.current_phase.value,
            "phase_locked": self.phase_locked,
            "progress": self.get_progress(),
            "history": self.get_phase_history()
        }


def purge_project_state(project_id: str) -> None:
    """项目永久删除时清理其工作流状态文件与热缓存。

    软删（回收站）不得调用：项目可恢复，状态也必须保留。
    清理失败只告警，不阻断删除主流程。
    """
    key = f"project:{project_id}"
    path = WorkflowEngine._state_file(key)
    with _state_lock:
        try:
            with cross_process_lock.exclusive_file_lock(path):
                if os.path.exists(path):
                    os.remove(path)
        except (OSError, TimeoutError):
            logger.warning("清理工作流状态文件失败：%s", path, exc_info=True)
        _state_store.delete(key)
        _workflow_states.pop(key, None)