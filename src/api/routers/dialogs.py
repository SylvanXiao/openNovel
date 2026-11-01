# -*- coding: utf-8 -*-
"""
对话控制路由（v1.10 研发骨架）
对照 PRD 21.2「对话中心」：SSE 流式生成（chapter-chat/stream）的 停止 / 重新生成 / 状态。
与 extras.py 的 /projects/{id}/chapter-chat/stream 集成方式：
  - stop：向该会话登记 cancel 标记（内存），流式循环每 tick 检查并退出，前端收到 SSE 结束事件；
  - regen：基于会话最后一条用户消息 + 相同上下文重开一条流（保留引用卡）。
内存态骨架：待接 SQLite 会话存储 + 真实流任务句柄（asyncio.Task）。
"""
from typing import Optional, Dict, Any, List
from datetime import datetime

from fastapi import APIRouter, HTTPException, Depends, Body, Query
from pydantic import BaseModel, Field

from src.api.deps import require_auth
from src.core import platform_store

router = APIRouter(tags=["对话控制"])
NS = "dialogs"


class RegenInput(BaseModel):
    context_ids: List[str] = []      # 上下文引用卡（角色卡 / 设定 / 大纲 / 章节片段 id）
    model: Optional[str] = "自动调度"


class DialogState(BaseModel):
    id: str
    project_id: str
    title: Optional[str] = None
    partner: Optional[str] = None         # 对话伙伴（原型：自由对话 / 主笔·青鸾 等，可选）
    chapter_ref: Optional[str] = None
    streaming: bool = False
    last_user_msg: Optional[str] = None
    last_short: Optional[str] = None     # 上一条助手消息摘要
    model: str = "自动调度"
    stop_requested: bool = False
    owner_id: Optional[str] = None       # v1.63 多租户：会话归属用户（隔离校验用）
    updated_at: datetime


# ── 会话存储：platform_store（namespace=dialogs） ──


def _ensure_owner(data: dict, user: dict) -> None:
    """v1.63 多租户隔离：资源归属校验（对齐 publish._ensure_owner）。
    - 有 owner_id 且非当前用户且非 admin → 403
    - 无 owner_id（迁移前旧数据）→ 非 admin 一律 403（视为无主数据，仅管理员可操作）"""
    owner = data.get("owner_id")
    if owner and user.get("id") != owner and user.get("role") != "admin":
        raise HTTPException(403, "无权操作他人会话")
    if not owner and user.get("role") != "admin":
        raise HTTPException(403, "无权操作他人会话")


def _get_or_create(dialog_id: str, project_id: str, user_id: Optional[str] = None) -> DialogState:
    data = platform_store.get(NS, dialog_id)
    if not data:
        d = DialogState(id=dialog_id, project_id=project_id, updated_at=datetime.utcnow(),
                        owner_id=user_id)
        platform_store.put(NS, dialog_id, d.model_dump(mode="json"))
        return d
    return DialogState(**data)


def _put(d: DialogState) -> None:
    platform_store.put(NS, d.id, d.model_dump(mode="json"))


@router.post("/dialogs/{dialog_id}/stop")
async def stop_stream(dialog_id: str, project_id: str = Query(...),
                      user: dict = Depends(require_auth)):
    """停止生成：置取消标记，流式循环将尽快退出；前端渲染「已停止生成」。"""
    d = _get_or_create(dialog_id, project_id, user_id=user.get("id"))
    _ensure_owner(d.model_dump(mode="json"), user)
    d.stop_requested = True
    d.streaming = False
    d.updated_at = datetime.utcnow()
    _put(d)
    return {"ok": True, "dialog_id": dialog_id, "message": "已停止生成"}


@router.post("/dialogs/{dialog_id}/regen")
async def regen(dialog_id: str, project_id: str = Query(...), payload: RegenInput = Body(...),
                user: dict = Depends(require_auth)):
    """重新生成上一条：以最后一条用户消息 + 上下文引用卡重开流（模型可换）。"""
    d = _get_or_create(dialog_id, project_id, user_id=user.get("id"))
    _ensure_owner(d.model_dump(mode="json"), user)
    if not d.last_user_msg:
        raise HTTPException(409, "无可重生成消息")
    d.stop_requested = False
    d.streaming = True
    d.model = payload.model or d.model
    d.updated_at = datetime.utcnow()
    _put(d)
    return {"ok": True, "dialog_id": dialog_id,
            "stream": f"/projects/{project_id}/chapter-chat/stream",
            "context_ids": payload.context_ids,
            "model": d.model, "message": "重新生成中（接 chapter-chat/stream）"}


@router.get("/dialogs/{dialog_id}/status")
async def dialog_status(dialog_id: str, user: dict = Depends(require_auth)):
    """会话状态（流式中 / 停止标记 / 最近消息）。"""
    data = platform_store.get(NS, dialog_id)
    if not data:
        raise HTTPException(404, "会话不存在")
    _ensure_owner(data, user)
    return data


class DialogMessageItem(BaseModel):
    """单条对话消息（自动保存 / 可回看）。"""
    role: str = Field(..., pattern="^(user|assistant)$")
    content: str = Field(..., max_length=40000)
    ts: Optional[str] = None


NS_MSGS = "dialog_messages"


@router.post("/dialogs/{dialog_id}/messages")
async def save_dialog_message(dialog_id: str, msg: DialogMessageItem,
                              user: dict = Depends(require_auth)):
    """保存一条对话消息（按 dialog 归档，platform_kv namespace=dialog_messages）。
    对话页发送后自动保存用户消息与 AI 回复，刷新 / 重开后经 GET 接口回显。
    v1.63：消息随会话归属——会话不存在时自动创建（带当前用户 owner），存在时校验归属。"""
    existing = platform_store.get(NS, dialog_id)
    if existing:
        _ensure_owner(existing, user)
    else:
        d = DialogState(id=dialog_id, project_id="standalone", updated_at=datetime.utcnow(),
                        owner_id=user.get("id"))
        platform_store.put(NS, dialog_id, d.model_dump(mode="json"))
    msgs = platform_store.get(NS_MSGS, dialog_id, []) or []
    item = {"role": msg.role, "content": msg.content, "ts": msg.ts or datetime.now().isoformat()}
    msgs.append(item)
    if len(msgs) > 1000:
        msgs = msgs[-1000:]
    platform_store.put(NS_MSGS, dialog_id, msgs)
    return {"success": True, "count": len(msgs)}


@router.get("/dialogs/{dialog_id}/messages")
async def get_dialog_messages(dialog_id: str, user: dict = Depends(require_auth)):
    """读取对话消息历史（刷新 / 重开后回显）。v1.63：会话存在时校验归属，防跨用户读取。"""
    existing = platform_store.get(NS, dialog_id)
    if existing:
        _ensure_owner(existing, user)
    msgs = platform_store.get(NS_MSGS, dialog_id, []) or []
    return {"success": True, "messages": msgs, "total": len(msgs)}


@router.post("/dialogs")
async def open_dialog(project_id: Optional[str] = Body(None),
                      chapter_ref: Optional[str] = Body(None),
                      title: Optional[str] = Body(None),
                      partner: Optional[str] = Body(None),
                      user: dict = Depends(require_auth)):
    """新建会话（可关联项目，也可为独立对话；后续消息走 chapter-chat/stream）。v1.63：记录归属用户。"""
    import uuid
    dialog_id = f"d-{uuid.uuid4().hex[:8]}"
    d = DialogState(id=dialog_id, project_id=project_id or "standalone", chapter_ref=chapter_ref,
                    title=title, partner=partner,
                    owner_id=user.get("id"),
                    updated_at=datetime.utcnow())
    platform_store.put(NS, dialog_id, d.model_dump(mode="json"))
    return d


@router.delete("/dialogs/{dialog_id}")
async def delete_dialog(dialog_id: str, user: dict = Depends(require_auth)):
    """删除会话及其全部消息（F6 修复：此前后端无删除接口，前端仅删本地 localStorage，
    导致换设备 / 重新登录后旧会话仍从后端拉回，测试数据也无法彻底清理）。v1.63：归属校验。"""
    data = platform_store.get(NS, dialog_id)
    if not data:
        raise HTTPException(404, "会话不存在")
    _ensure_owner(data, user)
    platform_store.delete(NS, dialog_id)
    if platform_store.get(NS_MSGS, dialog_id) is not None:
        platform_store.delete(NS_MSGS, dialog_id)
    return {"ok": True, "dialog_id": dialog_id, "message": "会话及其消息已删除"}


class DialogUpdate(BaseModel):
    """F7：会话元信息更新（智能体切换持久化等）。"""
    partner: Optional[str] = None
    title: Optional[str] = None
    model: Optional[str] = None


@router.patch("/dialogs/{dialog_id}")
async def update_dialog(dialog_id: str, payload: DialogUpdate, user: dict = Depends(require_auth)):
    """更新会话元信息（F7：切换智能体后持久化 partner，重开 / 换设备保持）。v1.63：归属校验。"""
    data = platform_store.get(NS, dialog_id)
    if not data:
        raise HTTPException(404, "会话不存在")
    _ensure_owner(data, user)
    if payload.partner is not None:
        data["partner"] = payload.partner
    if payload.title is not None:
        data["title"] = payload.title
    if payload.model is not None:
        data["model"] = payload.model
    data["updated_at"] = datetime.utcnow().isoformat()
    platform_store.put(NS, dialog_id, data)
    return data


@router.get("/dialogs")
async def list_dialogs(project_id: Optional[str] = Query(None),
                       user: dict = Depends(require_auth)):
    """对话历史列表（按项目过滤可选；未指定返回全部，standalone 为独立对话）。
    供左侧菜单「对话」展示全部历史，按最近更新排序。
    v1.63：仅返回当前用户自己的会话（旧数据无 owner_id → 不可见，视为无主数据）。"""
    items = platform_store.list_all(NS)
    uid = user.get("id")
    is_admin = user.get("role") == "admin"
    dialogs = []
    for d in items.values():
        try:
            state = DialogState(**d)
        except Exception:  # noqa: BLE001
            continue
        if not is_admin and state.owner_id != uid:
            continue
        if project_id and state.project_id != project_id:
            continue
        dialogs.append({
            "id": state.id,
            "project_id": state.project_id,
            "title": state.title,
            "partner": state.partner,
            "chapter_ref": state.chapter_ref,
            "last_short": state.last_short,
            "model": state.model,
            "updated_at": state.updated_at.isoformat() if state.updated_at else None,
        })
    dialogs.sort(key=lambda x: x["updated_at"] or "", reverse=True)
    return {"dialogs": dialogs}


# ── 场景模板 ──

@router.get("/scene-templates")
async def list_scene_templates(category: Optional[str] = Query(None),
                                 user: dict = Depends(require_auth)):
    """获取场景模板列表"""
    from src.core.scene_templates import get_categories, get_templates
    return {
        "categories": get_categories(),
        "templates": get_templates(category),
    }


@router.get("/scene-templates/{template_id}")
async def get_scene_template(template_id: str,
                               user: dict = Depends(require_auth)):
    """获取单个场景模板"""
    from src.core.scene_templates import get_template, render_prompt
    template = get_template(template_id)
    if not template:
        raise HTTPException(404, "场景模板不存在")
    return template


@router.post("/scene-templates/{template_id}/render")
async def render_scene_template(template_id: str,
                                 params: dict = Body({}),
                                 user: dict = Depends(require_auth)):
    """渲染场景模板提示词"""
    from src.core.scene_templates import render_prompt
    prompt = render_prompt(template_id, params)
    if not prompt:
        raise HTTPException(404, "场景模板不存在")
    return {"prompt": prompt}


# ── 产品模式 ──

@router.get("/product-modes")
async def list_product_modes(user: dict = Depends(require_auth)):
    """获取产品三模式列表"""
    from src.core.product_modes import get_modes
    return {"modes": get_modes()}
