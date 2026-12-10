# -*- coding: utf-8 -*-
"""
工作流引擎 - 管理小说创作的各阶段流程
"""
from typing import Dict, Any, Optional, List, Callable
from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime
from collections import OrderedDict
import asyncio
import json
import threading

# 工作流是跨请求状态机：状态按 project_id（无项目时按 user_id）持久化在进程内，
# 不能只放在 ContextVar 里——请求结束上下文销毁，阶段会回退到 INIT。
MAX_WORKFLOW_STATES = 50
_workflow_states: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
_state_lock = threading.RLock()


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

    def _state(self) -> Dict[str, Any]:
        key = self._state_key()
        with _state_lock:
            if key not in _workflow_states:
                _workflow_states[key] = {
                    "current_phase": Phase.INIT,
                    "phase_history": [],
                    "phase_locked": False,
                    "user_confirmations": {},
                }
            _workflow_states.move_to_end(key)
            while len(_workflow_states) > MAX_WORKFLOW_STATES:
                _workflow_states.popitem(last=False)
            return _workflow_states[key]

    @property
    def current_phase(self) -> Phase:
        return self._state()["current_phase"]

    @current_phase.setter
    def current_phase(self, value: Phase) -> None:
        self._state()["current_phase"] = value

    @property
    def phase_history(self) -> List[PhaseResult]:
        return self._state()["phase_history"]

    @property
    def phase_locked(self) -> bool:
        return self._state()["phase_locked"]

    @phase_locked.setter
    def phase_locked(self, value: bool) -> None:
        self._state()["phase_locked"] = value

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