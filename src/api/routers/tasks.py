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
from src.core import platform_store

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
    title: Optional[str] = None
    phase: Optional[TaskPhase] = None
    status: Optional[TaskStatus] = None
    assign_to: Optional[str] = None
    assign_type: Optional[AssignType] = None
    brief: Optional[str] = None
    model: Optional[str] = None
    tier: Optional[str] = None
    due_at: Optional[datetime] = None


class TaskOut(BaseModel):
    # 说明：输出模型的 phase/status/assign_type 放宽为 str，以兼容历史/意图任务
    # 已持久化的枚举外字符串（如 "世界观构建"、"灵感"），避免列表接口整体 500（BUG-3）。
    # 输入模型 TaskCreate/TaskUpdate 仍使用严格枚举，保证新数据归一化。
    id: str
    project_id: str
    title: str
    phase: str
    status: str
    brief: str
    assign_type: str
    assign_to: Optional[str] = None
    assign_to_display: Optional[str] = None    # 小队整队 → "创作小队 · 全体成员"
    model: str
    tier: str
    created_at: datetime
    updated_at: datetime
    due_at: Optional[datetime] = None
    schedule_id: Optional[str] = None
    outputs: List[str] = []             # 产物引用（章节/设定/灵感卡 id）


# ── 存储：platform_store（namespace=tasks） ──
NS_TASKS = "tasks"
NS_PARTNERS = "partners"   # 平台级伙伴库（PRD 22：伙伴归属平台级，项目按需调用产生数据）
NS_SQUADS = "squads"       # 平台级小队（成员从伙伴库选择）

# 默认伙伴库（7 位，可新增；新增后并入持久化 store）
DEFAULT_PARTNERS = {
    "青鸾": {"role": "主笔", "model": "DeepSeek-R1", "tier": "极致"},
    "墨渊": {"role": "设定", "model": "自动调度", "tier": "均衡"},
    "拾光": {"role": "审校", "model": "DeepSeek-V3", "tier": "快速"},
    "流萤": {"role": "文风", "model": "自动调度", "tier": "快速"},
    "夜枭": {"role": "伏笔", "model": "自动调度", "tier": "快速"},
    "白泽": {"role": "查重", "model": "GPT-4o", "tier": "均衡"},
    "星尘": {"role": "灵感", "model": "Gemini-2.5 Flash", "tier": "快速"},
}
# ── 主智能体（唯一且不可修改）：平台编排中枢，负责调配各伙伴响应；对话默认绑定 ──
MAIN_AGENT_NAME = "青鸾"
# 默认小队（成员从伙伴库选择；组织架构 org 可 PATCH 配置）
DEFAULT_SQUADS = {
    "创作小队": {"captain": "青鸾", "members": list(DEFAULT_PARTNERS.keys()), "org": ["策划·星尘", "设定·墨渊", "大纲·墨渊", "正文·青鸾", "审校·拾光", "发布"]},
}


def _partners() -> dict:
    p = platform_store.get(NS_PARTNERS, "library", None)
    merged = dict(DEFAULT_PARTNERS)
    merged.update(p or {})
    # 主智能体唯一且不可修改：任何持久化覆盖后都强制回写主智能体标记
    if MAIN_AGENT_NAME in merged:
        merged[MAIN_AGENT_NAME]["is_main"] = True
    return merged


def _squads() -> dict:
    s = platform_store.get(NS_SQUADS, "library", None)
    merged = dict(DEFAULT_SQUADS)
    merged.update(s or {})
    return merged


def _save_partners(p: dict) -> None:
    platform_store.put(NS_PARTNERS, "library", p)


def _save_squads(s: dict) -> None:
    platform_store.put(NS_SQUADS, "library", s)


def _now():
    return datetime.utcnow()


@router.post("/tasks", response_model=TaskOut)
async def create_task(payload: TaskCreate, user: dict = Depends(require_auth)):
    """创建任务：指定阶段 + 指派方式（伙伴·单点 / 小队·整队）。"""
    import uuid
    tid = f"T{uuid.uuid4().hex[:4].upper()}"
    display = None
    if payload.assign_type == AssignType.PARTNER:
        if payload.assign_to and payload.assign_to not in _partners():
            raise HTTPException(404, f"伙伴不存在：{payload.assign_to}")
        display = payload.assign_to
    elif payload.assign_type == AssignType.SQUAD:
        name = payload.assign_to or "创作小队"
        if name not in _squads():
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
    platform_store.put(NS_TASKS, tid, t.model_dump(mode="json"))
    return t


@router.get("/projects/{project_id}/tasks", response_model=List[TaskOut])
async def list_tasks(project_id: str, user: dict = Depends(require_auth)):
    """项目内任务列表（项目内上下文感知，不含其他项目）。"""
    items = [v for v in platform_store.list_all(NS_TASKS).values()
             if v.get("project_id") == project_id]
    # 同一个定时调度的多次触发会各留一条历史记录；列表只呈现该调度最新一条，
    # 否则「待验收 10 / 阻塞 4」其实是同一个每日任务刷了几次，真实待办被淹没。
    latest: Dict[str, Any] = {}
    plain: List[dict] = []
    for v in items:
        sid = v.get("schedule_id")
        if not sid:
            plain.append(v)
            continue
        cur = latest.get(sid)
        if cur is None or str(v.get("updated_at") or "") > str(cur.get("updated_at") or ""):
            latest[sid] = v
    out = plain + list(latest.values())
    out.sort(key=lambda x: str(x.get("updated_at") or ""), reverse=True)
    return [TaskOut(**v) for v in out]


# ── 定时任务归属（项目级：只显示本项目相关；平台级：跨项目生效） ──
# 必须定义在 /tasks/{task_id} 之前，否则会被动态路由当作 task_id 匹配走
@router.get("/tasks/schedules")
async def list_schedules(project_id: Optional[str] = None, user: dict = Depends(require_auth)):
    """定时任务列表：传 project_id 时仅返回该项目相关（上下文感知，不跳平台页）。"""
    items = list(platform_store.list_all("schedules").values())
    if project_id:
        items = [s for s in items if s.get("project_id") == project_id or s.get("scope") == "platform"]
    return {"scope": "project" if project_id else "platform", "items": items}


@router.get("/tasks/{task_id}", response_model=TaskOut)
async def get_task(task_id: str, user: dict = Depends(require_auth)):
    data = platform_store.get(NS_TASKS, task_id)
    if not data:
        raise HTTPException(404, "任务不存在")
    return TaskOut(**data)


@router.patch("/tasks/{task_id}", response_model=TaskOut)
async def update_task(task_id: str, patch: TaskUpdate, user: dict = Depends(require_auth)):
    data = platform_store.get(NS_TASKS, task_id)
    if not data:
        raise HTTPException(404, "任务不存在")
    p = patch.model_dump(exclude_unset=True)
    if "assign_type" in p or "assign_to" in p:
        at = p.get("assign_type", data["assign_type"])
        to = p.get("assign_to", data["assign_to"])
        if at == AssignType.SQUAD:
            nm = to or "创作小队"
            if nm not in _squads():
                raise HTTPException(404, f"小队不存在：{nm}")
            data["assign_to_display"] = f"{nm} · 全体成员"
        else:
            if to and to not in _partners():
                raise HTTPException(404, f"伙伴不存在：{to}")
            data["assign_to_display"] = to
    data.update(p)
    data["updated_at"] = datetime.utcnow().isoformat()
    platform_store.put(NS_TASKS, task_id, data)
    return TaskOut(**data)


@router.post("/tasks/{task_id}/assign")
async def reassign(task_id: str, assign_type: AssignType, assign_to: Optional[str] = None,
                   user: dict = Depends(require_auth)):
    """重新指派（任务执行中切换伙伴/小队：不重建任务，保留产物链）。"""
    data = platform_store.get(NS_TASKS, task_id)
    if not data:
        raise HTTPException(404, "任务不存在")
    if assign_type == AssignType.SQUAD:
        nm = assign_to or "创作小队"
        if nm not in _squads():
            raise HTTPException(404, f"小队不存在：{nm}")
        data["assign_to_display"] = f"{nm} · 全体成员"
    else:
        if assign_to and assign_to not in _partners():
            raise HTTPException(404, f"伙伴不存在：{assign_to}")
        data["assign_to_display"] = assign_to
    data["assign_type"] = assign_type.value
    data["assign_to"] = assign_to
    data["updated_at"] = datetime.utcnow().isoformat()
    platform_store.put(NS_TASKS, task_id, data)
    return TaskOut(**data)


@router.post("/tasks/{task_id}/run")
async def run_task_now(task_id: str, user: dict = Depends(require_auth)):
    """手工任务立即执行。

    之前只有「定时任务」有执行入口：从「新工作任务」创建的任务永远停在「排队」，
    详情抽屉里只有验收/暂停/编辑/改派/归档，没有任何开始执行的按钮。
    这里复用定时任务的执行体，但就地更新本条任务（不新建、不写定时执行记录/通知）。
    """
    t = platform_store.get(NS_TASKS, task_id)
    if not t:
        raise HTTPException(404, "任务不存在")
    if t.get("status") in ("已完成", "进行中"):
        raise HTTPException(400, f"任务当前状态为「{t.get('status')}」，不能重复触发执行")

    from src.api.routers.schedules import execute_action

    data = {
        "action": "执行任务",
        "phase": t.get("phase") or "章节",
        "project_id": t.get("project_id"),
        "partner": t.get("assign_to") or "自动调度",
        "title": t.get("title") or "",
        "brief": t.get("brief") or "",
        "instruction": t.get("brief") or "",
        "dry_run": False,
    }
    running = dict(t)
    running["status"] = "进行中"
    running["updated_at"] = datetime.utcnow().isoformat()
    platform_store.put(NS_TASKS, task_id, running)
    try:
        res = await execute_action(task_id, data, existing_task_id=task_id, notify=False)
    except Exception as e:  # noqa: BLE001
        failed = dict(platform_store.get(NS_TASKS, task_id) or t)
        failed["status"] = "阻塞"
        failed["outputs"] = [f"执行失败：{e}"]
        failed["updated_at"] = datetime.utcnow().isoformat()
        platform_store.put(NS_TASKS, task_id, failed)
        raise HTTPException(500, f"执行失败：{e}")
    return {"ok": True, "task_id": task_id, "result": res}


@router.delete("/tasks/{task_id}")
async def delete_task(task_id: str, user: dict = Depends(require_auth)):
    if not platform_store.get(NS_TASKS, task_id):
        raise HTTPException(404, "任务不存在")
    platform_store.delete(NS_TASKS, task_id)
    return {"ok": True}


@router.get("/partners")
async def list_partners(user: dict = Depends(require_auth)):
    """平台级伙伴库（归属平台，项目按需调用；支持新增伙伴持久化）。"""
    return _partners()


@router.post("/partners")
async def create_partner(name: str, role: str, model: Optional[str] = None,
                         tier: Optional[str] = None, persona: Optional[str] = None,
                         user: dict = Depends(require_auth)):
    """新增平台级伙伴（入库持久化，之后可被任务指派 / 小队选择 / 对话召唤）。
    persona：人设描述（可选；对话运行时注入 prompt，缺省用 role 生成人设）。"""
    if not name or not role:
        raise HTTPException(400, "伙伴名称与角色必填")
    if name == MAIN_AGENT_NAME:
        raise HTTPException(400, f"「{MAIN_AGENT_NAME}」是主智能体（唯一且不可修改），无法新增同名伙伴")
    p = _partners()
    if name in p:
        raise HTTPException(409, f"伙伴已存在：{name}")
    p[name] = {"role": role, "model": model or "自动调配", "tier": tier or "均衡",
               "persona": (persona or "").strip()}
    _save_partners(p)
    return p[name]


@router.patch("/partners/{name}")
async def update_partner(name: str, model: Optional[str] = None, tier: Optional[str] = None,
                         persona: Optional[str] = None, user: dict = Depends(require_auth)):
    """更新伙伴模型 / 档位 / 人设。
    model 留空或「自动调配」= 按 token 费用从低到高 + 角色能力匹配度自动选择。"""
    p = _partners()
    if name not in p:
        raise HTTPException(404, f"伙伴不存在：{name}")
    if name == MAIN_AGENT_NAME:
        raise HTTPException(400, f"「{MAIN_AGENT_NAME}」是主智能体（唯一且不可修改），模型 / 档位 / 人设固定")
    if model is not None:
        p[name]["model"] = model or "自动调配"
    if tier is not None:
        p[name]["tier"] = tier or "均衡"
    if persona is not None:
        p[name]["persona"] = (persona or "").strip()
    _save_partners(p)
    return p[name]


@router.delete("/partners/{name}")
async def delete_partner(name: str, user: dict = Depends(require_auth)):
    """删除平台级伙伴（存在任务 / 小队引用时拒绝，避免孤儿引用）。"""
    p = _partners()
    if name not in p:
        raise HTTPException(404, f"伙伴不存在：{name}")
    if name == MAIN_AGENT_NAME:
        raise HTTPException(400, f"「{MAIN_AGENT_NAME}」是主智能体（唯一且不可修改），无法删除")
    in_use = any(t.get("assign_to") == name for t in platform_store.list_all(NS_TASKS).values())
    if in_use:
        raise HTTPException(409, f"伙伴「{name}」正被任务引用，请先重新指派")
    for sname, squad in _squads().items():
        if name == squad.get("captain") or name in squad.get("members", []):
            raise HTTPException(409, f"伙伴「{name}」在小队「{sname}」中，请先从小队移除")
    del p[name]
    _save_partners(p)
    return {"ok": True}


@router.get("/squads")
async def list_squads(user: dict = Depends(require_auth)):
    """平台级小队（成员从伙伴库选择；组织架构可 PATCH 配置）。"""
    return _squads()


@router.post("/squads")
async def create_squad(name: str, captain: str, members: str = "",
                       user: dict = Depends(require_auth)):
    """新增小队（members 逗号分隔，如 '青鸾,墨渊'，须来自伙伴库）。"""
    s = _squads()
    if name in s:
        raise HTTPException(409, "小队已存在")
    if captain not in _partners():
        raise HTTPException(404, f"队长不是有效伙伴：{captain}")
    member_list = [m.strip() for m in members.split(",") if m.strip()]
    for m in member_list:
        if m not in _partners():
            raise HTTPException(404, f"成员不是有效伙伴：{m}")
    s[name] = {"captain": captain, "members": member_list, "org": []}
    _save_squads(s)
    return s[name]


@router.patch("/squads/{name}")
async def patch_squad(name: str, captain: Optional[str] = None,
                      members: Optional[str] = None,
                      org: Optional[str] = None,
                      user: dict = Depends(require_auth)):
    """配置小队：更新队长 / 成员（逗号分隔，须来自伙伴库）/ 组织架构（org 逗号分隔汇报线）。"""
    s = _squads()
    if name not in s:
        raise HTTPException(404, f"小队不存在：{name}")
    squad = s[name]
    p = _partners()
    if captain is not None:
        if captain not in p:
            raise HTTPException(404, f"队长不是有效伙伴：{captain}")
        squad["captain"] = captain
    if members is not None:
        member_list = [m.strip() for m in members.split(",") if m.strip()]
        for m in member_list:
            if m not in p:
                raise HTTPException(404, f"成员不是有效伙伴：{m}")
        squad["members"] = member_list
    if org is not None:
        squad["org"] = [o.strip() for o in org.split(",") if o.strip()]
    s[name] = squad
    _save_squads(s)
    return squad


@router.delete("/squads/{name}")
async def delete_squad(name: str, user: dict = Depends(require_auth)):
    """删除小队（默认创作小队不可删；不级联删除任务）。"""
    if name == "创作小队":
        raise HTTPException(400, "默认创作小队不可删除")
    s = _squads()
    if name not in s:
        raise HTTPException(404, f"小队不存在：{name}")
    del s[name]
    _save_squads(s)
    return {"ok": True}
