# -*- coding: utf-8 -*-
"""
任务中心路由（v1.9 研发骨架）
对照 PRD 21.3「任务小队」：任务 CRUD + 指派方式（伙伴·单点 / 小队·整队）+ 定时任务归属。
当前为内存态骨架：存储层待接 SQLite（src/core/user_store.py 同款模式），
执行引擎待接 workflow_engine / agents 分派。端点签名与 PRD 21 章保持一致。
"""
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
from enum import Enum

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from src.api.deps import require_auth

router = APIRouter(tags=["任务中心"])


class TaskPhase(str, Enum):
    """任务阶段：对齐创作流程（设定/世界观/大纲/人物/章节/审校/连载/复盘）"""
    SETTING = "设定"
    WORLD = "世界观"
    OUTLINE = "大纲"
    CHARACTER = "人物"
    CHAPTER = "章节"
    REVIEW = "审校"
    SERIAL = "连载"
    RETRO = "复盘"


class TaskStatus(str, Enum):
    QUEUED = "排队"
    RUNNING = "进行中"
    REVIEWING = "待验收"
    PAUSED = "暂停"
    BLOCKED = "阻塞"
    DONE = "已完成"


class AssignType(str, Enum):
    PARTNER = "伙伴"   # 伙伴·单点指派
    SQUAD = "小队"     # 小队·整队协作


class TaskCreate(BaseModel):
    project_id: str
    title: str = Field(..., min_length=1, max_length=80)
    phase: TaskPhase
    brief: str = ""                       # 任务说明
    assign_type: AssignType = AssignType.PARTNER
    assign_to: Optional[str] = None       # 伙伴名 或 小队名
    model: Optional[str] = "自动调度"      # 任务创建时固化模型快照
    tier: Optional[str] = "均衡"
    due_at: Optional[datetime] = None
    schedule_id: Optional[str] = None     # 关联定时任务（项目内上下文）


class TaskUpdate(BaseModel):
    status: Optional[TaskStatus] = None
    assign_to: Optional[str] = None
    assign_type: Optional[AssignType] = None
    brief: Optional[str] = None
    due_at: Optional[datetime] = None


class TaskOut(BaseModel):
    id: str
    project_id: str
    title: str
    phase: TaskPhase
    status: TaskStatus
    brief: str
    assign_type: AssignType
    assign_to: Optional[str]
    assign_to_display: Optional[str]    # 小队整队 → "创作小队 · 全体成员"
    model: str
    tier: str
    created_at: datetime
    updated_at: datetime
    due_at: Optional[datetime]
    schedule_id: Optional[str]
    outputs: List[str] = []             # 产物引用（章节/设定/灵感卡 id）


# ── 内存态存储（研发骨架：待迁移 SQLite） ──
_TASKS: Dict[str, TaskOut] = {}
_SEQ = 0
# 平台级伙伴库（PRD 22：partner 归属平台级）
PARTNERS = {
    "青鸾": {"role": "主笔", "model": "DeepSeek-R1", "tier": "极致"},
    "墨渊": {"role": "设定", "model": "自动调度", "tier": "均衡"},
    "拾光": {"role": "审校", "model": "DeepSeek-V3", "tier": "快速"},
    "流萤": {"role": "文风", "model": "自动调度", "tier": "快速"},
    "夜枭": {"role": "伏笔", "model": "自动调度", "tier": "快速"},
    "白泽": {"role": "查重", "model": "GPT-4o", "tier": "均衡"},
    "星尘": {"role": "灵感", "model": "Gemini-2.5 Flash", "tier": "快速"},
}
# 小队（成员从伙伴库选择；组织架构配置后续补 PATCH 端点）
SQUADS = {
    "创作小队": {"captain": "青鸾", "members": list(PARTNERS.keys()), "org": ["策划·星尘", "设定·墨渊", "大纲·墨渊", "正文·青鸾", "审校·拾光", "发布"]},
}


def _now():
    return datetime.utcnow()


@router.post("/tasks", response_model=TaskOut)
async def create_task(payload: TaskCreate, user: dict = Depends(require_auth)):
    """创建任务：指定阶段 + 指派方式（伙伴·单点 / 小队·整队）。"""
    global _SEQ
    _SEQ += 1
    tid = f"T{_SEQ:04d}"
    display = None
    if payload.assign_type == AssignType.PARTNER:
        if payload.assign_to and payload.assign_to not in PARTNERS:
            raise HTTPException(404, f"伙伴不存在：{payload.assign_to}")
        display = payload.assign_to
    elif payload.assign_type == AssignType.SQUAD:
        name = payload.assign_to or "创作小队"
        if name not in SQUADS:
            raise HTTPException(404, f"小队不存在：{name}")
        display = f"{name} · 全体成员"
    t = TaskOut(
        id=tid, project_id=payload.project_id, title=payload.title,
        phase=payload.phase, status=TaskStatus.QUEUED, brief=payload.brief,
        assign_type=payload.assign_type, assign_to=payload.assign_to,
        assign_to_display=display, model=payload.model, tier=payload.tier,
        created_at=_now(), updated_at=_now(), due_at=payload.due_at,
        schedule_id=payload.schedule_id,
    )
    _TASKS[tid] = t
    return t


@router.get("/projects/{project_id}/tasks", response_model=List[TaskOut])
async def list_tasks(project_id: str, user: dict = Depends(require_auth)):
    """项目内任务列表（项目内上下文感知，不含其他项目）。"""
    return [t for t in _TASKS.values() if t.project_id == project_id]


@router.get("/tasks/{task_id}", response_model=TaskOut)
async def get_task(task_id: str, user: dict = Depends(require_auth)):
    if task_id not in _TASKS:
        raise HTTPException(404, "任务不存在")
    return _TASKS[task_id]


@router.patch("/tasks/{task_id}", response_model=TaskOut)
async def update_task(task_id: str, patch: TaskUpdate, user: dict = Depends(require_auth)):
    t = _TASKS.get(task_id)
    if not t:
        raise HTTPException(404, "任务不存在")
    data = patch.model_dump(exclude_unset=True)
    if "assign_type" in data or "assign_to" in data:
        at = data.get("assign_type", t.assign_type)
        to = data.get("assign_to", t.assign_to)
        if at == AssignType.SQUAD:
            nm = to or "创作小队"
            if nm not in SQUADS:
                raise HTTPException(404, f"小队不存在：{nm}")
            t.assign_to_display = f"{nm} · 全体成员"
        else:
            if to and to not in PARTNERS:
                raise HTTPException(404, f"伙伴不存在：{to}")
            t.assign_to_display = to
    for k, v in data.items():
        setattr(t, k, v)
    t.updated_at = _now()
    return t


@router.post("/tasks/{task_id}/assign")
async def reassign(task_id: str, assign_type: AssignType, assign_to: Optional[str] = None,
                   user: dict = Depends(require_auth)):
    """重新指派（任务执行中切换伙伴/小队：不重建任务，保留产物链）。"""
    t = _TASKS.get(task_id)
    if not t:
        raise HTTPException(404, "任务不存在")
    if assign_type == AssignType.SQUAD:
        nm = assign_to or "创作小队"
        if nm not in SQUADS:
            raise HTTPException(404, f"小队不存在：{nm}")
        t.assign_to_display = f"{nm} · 全体成员"
    else:
        if assign_to and assign_to not in PARTNERS:
            raise HTTPException(404, f"伙伴不存在：{assign_to}")
        t.assign_to_display = assign_to
    t.assign_type, t.assign_to, t.updated_at = assign_type, assign_to, _now()
    return t


@router.delete("/tasks/{task_id}")
async def delete_task(task_id: str, user: dict = Depends(require_auth)):
    if task_id not in _TASKS:
        raise HTTPException(404, "任务不存在")
    del _TASKS[task_id]
    return {"ok": True}


# ── 定时任务归属（项目级：只显示本项目相关；平台级：跨项目生效） ──
@router.get("/tasks/schedules")
async def list_schedules(project_id: Optional[str] = None, user: dict = Depends(require_auth)):
    """定时任务列表：传 project_id 时仅返回该项目相关（上下文感知，不跳平台页）。"""
    return {
        "scope": "project" if project_id else "platform",
        "items": [],  # 待接 schedules 存储（PRD 21.4）
    }


@router.get("/partners")
async def list_partners(user: dict = Depends(require_auth)):
    """平台级伙伴库（归属平台，项目按需调用）。"""
    return PARTNERS


@router.get("/squads")
async def list_squads(user: dict = Depends(require_auth)):
    """平台级小队（成员从伙伴库选择）。"""
    return SQUADS


@router.post("/squads")
async def create_squad(name: str, captain: str, members: List[str],
                       user: dict = Depends(require_auth)):
    if name in SQUADS:
        raise HTTPException(409, "小队已存在")
    if captain not in PARTNERS:
        raise HTTPException(404, f"队长不是有效伙伴：{captain}")
    for m in members:
        if m not in PARTNERS:
            raise HTTPException(404, f"成员不是有效伙伴：{m}")
    SQUADS[name] = {"captain": captain, "members": members, "org": []}
    return SQUADS[name]
