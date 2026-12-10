# -*- coding: utf-8 -*-
"""
API 共享依赖模块

集中管理 FastAPI 应用的全局实例与公共辅助函数，
供 main.py 及各 routers/* 模块复用，避免循环导入。

说明：这是 main.py 按域拆分的第一步——全局状态收敛到这里后，
后续端点可逐个迁移到 routers/ 下的独立模块。
"""
import os
import re
from collections import OrderedDict
from typing import Dict, Any, Optional

from fastapi import Depends, HTTPException, Request

from src.core import (
    ProjectManager, ModelManager, WorkflowEngine,
    MemoryManager, MediaGenerator,
)
from src.core.auth import get_user_by_token
from src.agents import (
    ShijianAgent, QingceAgent, RensheAgent, BimoAgent,
    JiaoshenAgent, KeyuanAgent, ShiliaoAgent,
)
from src.agents.base_agent import set_request_memory_manager

# 项目根目录（基于本文件位置推导，不依赖当前工作目录）
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 创作项目目录：默认 <根>/projects，可用 OPENNOVEL_PROJECTS_DIR 迁移到同步盘之外
from src.config import PROJECTS_DIR as _PROJECTS_DIR

# 全局实例
project_manager = ProjectManager(projects_root=str(_PROJECTS_DIR))
model_manager = ModelManager(config_path=os.path.join(PROJECT_ROOT, "config", "agent-config.json"))
# Agnes 媒体生成（图像 / 视频），从 AGNES_API_KEY 读取凭证
media_generator = MediaGenerator()
workflow_engine: Optional[WorkflowEngine] = None
agents: Dict[str, Any] = {}

MAX_MEMORY_MANAGERS = 50  # 最多缓存50个项目
memory_managers: OrderedDict[str, MemoryManager] = OrderedDict()  # LRU缓存


def init_agents():
    """初始化所有Agent"""
    global agents, workflow_engine
    agents = {
        "世建": ShijianAgent(model_manager=model_manager),
        "情策": QingceAgent(model_manager=model_manager),
        "人设": RensheAgent(model_manager=model_manager),
        "笔墨": BimoAgent(model_manager=model_manager),
        "校审": JiaoshenAgent(model_manager=model_manager),
        "科渊": KeyuanAgent(model_manager=model_manager),
        "史料": ShiliaoAgent(model_manager=model_manager),
    }
    workflow_engine = WorkflowEngine(agents, project_manager)


def get_memory_manager(project_id: str) -> MemoryManager:
    """获取或创建项目的记忆管理器（LRU 淘汰 + 请求级绑定）"""
    if project_id in memory_managers:
        memory_managers.move_to_end(project_id)
    else:
        project_dir = os.path.join(project_manager.projects_root, project_id)
        memory_managers[project_id] = MemoryManager(project_dir)
        # LRU 淘汰 - 超过上限时移除最旧的
        while len(memory_managers) > MAX_MEMORY_MANAGERS:
            memory_managers.popitem(last=False)

    # 只绑定到当前请求上下文，不再改写全局 Agent 状态
    set_request_memory_manager(memory_managers[project_id])
    return memory_managers[project_id]


def _validate_project_id(project_id: str) -> str:
    """
    验证并清理项目ID，防止路径遍历攻击

    只允许字母、数字、连字符和下划线，长度1-64
    """
    if not project_id:
        raise HTTPException(status_code=400, detail="项目ID不能为空")
    if not re.match(r'^[a-zA-Z0-9_-]{1,64}$', project_id):
        raise HTTPException(status_code=400, detail="项目ID格式无效：只允许字母、数字、连字符和下划线，长度1-64")
    return project_id


async def require_auth(request: Request) -> dict:
    """验证用户认证token，返回用户信息字典（FastAPI 依赖）"""
    user = getattr(request.state, 'user', None)
    if not user:
        raise HTTPException(status_code=401, detail="无效的认证信息")
    if hasattr(user, 'model_dump'):
        d = user.model_dump()
        _attach_policy(d)
        return d
    if isinstance(user, dict):
        _attach_policy(user)
        return user
    return {"id": getattr(user, 'id', ''), "username": getattr(user, 'username', '')}


async def require_admin(user: dict = Depends(require_auth)) -> dict:
    """仅允许 role=admin 的已登录用户访问管理端点。"""
    role = (user.get("role") if isinstance(user, dict) else "user") or "user"
    if role != "admin":
        raise HTTPException(status_code=403, detail="需要管理员权限")
    return user


def user_can_access_project(user, project_id: str) -> bool:
    """判断用户是否有权访问指定项目。

    规则：admin 放行；其余按 user_projects 归属表判定。
    归属关系是创建项目时写入的（auth.add_project_to_user）。
    """
    if not user or not project_id:
        return False
    uid = user.get("id") if isinstance(user, dict) else getattr(user, "id", None)
    role = (user.get("role") if isinstance(user, dict) else getattr(user, "role", "user")) or "user"
    if not uid:
        return False
    if role == "admin":
        return True
    try:
        from src.core import user_store
        return project_id in set(user_store.get_user_projects(uid))
    except Exception:  # noqa: BLE001
        # 归属表不可用时按拒绝处理，避免越权读取
        return False


def assert_project_access(user, project_id: str) -> None:
    """无权访问时抛出 403（供依赖或中间件复用）"""
    if not user_can_access_project(user, project_id):
        raise HTTPException(status_code=403, detail="无权访问该项目")


def _attach_policy(d: dict) -> None:
    """附加用户「对话自动调用」档位（默认 balanced），供意图执行三档链路使用。"""
    try:
        from src.core import user_store
        u = user_store.load_users().get(d.get("id"))
        pol = (u or {}).get("agent_policy", "balanced")
        d["agent_policy"] = pol if pol in ("auto", "balanced", "confirm") else "balanced"
    except Exception:  # noqa: BLE001
        d["agent_policy"] = "balanced"


# 进度跟踪 / 设定一致性管理器缓存（从 main.py 收敛）
_tracking_managers: OrderedDict[str, Any] = OrderedDict()
_truth_managers: OrderedDict[str, Any] = OrderedDict()


def get_tracking_manager(project_id: str):
    """获取项目进度跟踪管理器（LRU 单例）"""
    from src.core.tracking_manager import TrackingManager

    if project_id in _tracking_managers:
        _tracking_managers.move_to_end(project_id)
    else:
        project_dir = os.path.join(project_manager.projects_root, project_id)
        _tracking_managers[project_id] = TrackingManager(project_dir)
        while len(_tracking_managers) > MAX_MEMORY_MANAGERS:
            _tracking_managers.popitem(last=False)
    return _tracking_managers[project_id]


def get_truth_manager(project_id: str):
    """获取真相文件管理器（LRU 单例）"""
    from src.core.tracking_manager import TruthFileManager

    if project_id in _truth_managers:
        _truth_managers.move_to_end(project_id)
    else:
        project_dir = os.path.join(project_manager.projects_root, project_id)
        _truth_managers[project_id] = TruthFileManager(project_dir)
        while len(_truth_managers) > MAX_MEMORY_MANAGERS:
            _truth_managers.popitem(last=False)
    return _truth_managers[project_id]


init_agents()
