# -*- coding: utf-8 -*-
"""
认证路由（从 main.py 按域拆分生成，勿手改头部）
"""
import sys
import os
import json
import re
import asyncio
import logging
import secrets
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any, List

from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends, Request, Header
from fastapi.responses import StreamingResponse, JSONResponse
from pydantic import BaseModel

from src.core import (
    ProjectManager, ModelManager, WorkflowEngine,
    Phase, PhaseResult, CreationMode, ProjectStatus, MemoryManager,
    MediaGenerator, MediaError,
)
from src.api.deps import (
    project_manager, model_manager, media_generator,
    workflow_engine, agents, memory_managers,
    get_memory_manager, _validate_project_id, require_auth, require_admin,
    get_tracking_manager, get_truth_manager,
)
from src.core.auth import (
    UserRegister, UserLogin, User,
    register_user, login_user, get_user_by_token, add_project_to_user,
    refresh_token, registration_mode,
)
from src.core import user_store
from src.agents import (
    ShijianAgent, QingceAgent, RensheAgent, BimoAgent,
    JiaoshenAgent, KeyuanAgent, ShiliaoAgent,
)

router = APIRouter(tags=["认证"])


class InviteCreateRequest(BaseModel):
    expires_in_days: int = 7
    note: Optional[str] = None


def _generate_invite_code() -> str:
    """生成易抄写的邀请码：INV-XXXX-XXXX-XXXX（去除 0/O/1/I）。"""
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    groups = ["".join(secrets.choice(alphabet) for _ in range(4)) for _ in range(3)]
    return "INV-" + "-".join(groups)


def _invite_view(inv: dict) -> dict:
    return {
        "code": inv.get("code"),
        "created_by": inv.get("created_by"),
        "created_at": inv.get("created_at"),
        "expires_at": inv.get("expires_at"),
        "used_by": inv.get("used_by"),
        "used_at": inv.get("used_at"),
        "revoked_at": inv.get("revoked_at"),
        "note": inv.get("note"),
        "state": user_store.invitation_state(inv),
    }


@router.get("/auth/registration-mode")
async def get_registration_mode():
    """公开注册模式，供登录页决定是否展示邀请码/注册入口。

    bootstrap=True 表示库里还没有任何用户（全新部署），此时注册不受邀请制
    限制且首个账号会成为管理员，登录页应据此隐藏邀请码输入框。
    """
    mode = registration_mode()
    users_exist = bool(user_store.load_users())
    bootstrap = not users_exist
    return {
        "success": True,
        "mode": mode,
        "invite_required": mode == "invite" and users_exist,
        "bootstrap": bootstrap,
        "registration_open": mode != "closed" or bootstrap,
    }


@router.post("/auth/register")
async def register(request: UserRegister):
    """用户注册（邀请制下必须携带 invite_code）"""
    result = register_user(request.username, request.password, request.email, request.invite_code)
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.post("/admin/invitations")
async def create_invitation(request: InviteCreateRequest, user: dict = Depends(require_admin)):
    """管理员生成邀请码（一码一用）。"""
    days = int(request.expires_in_days or 7)
    if days < 1 or days > 90:
        raise HTTPException(status_code=400, detail="有效期需在 1-90 天之间")
    expires_at = (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()
    for _ in range(10):
        code = _generate_invite_code()
        if not user_store.get_invitation(code):
            inv = user_store.create_invitation(
                code, created_by=user.get("id") or user.get("username") or "admin",
                expires_at=expires_at, note=request.note,
            )
            return {"success": True, "invitation": _invite_view(inv)}
    raise HTTPException(status_code=500, detail="邀请码生成失败，请重试")


@router.get("/admin/invitations")
async def list_invitations(limit: int = 50, user: dict = Depends(require_admin)):
    """管理员查看最近生成的邀请码及状态。"""
    items = [_invite_view(inv) for inv in user_store.list_invitations(limit=limit)]
    return {"success": True, "items": items, "count": len(items)}


@router.post("/admin/invitations/{code}/revoke")
async def revoke_invitation(code: str, user: dict = Depends(require_admin)):
    """管理员作废未使用的邀请码。"""
    if not user_store.revoke_invitation(code):
        raise HTTPException(status_code=400, detail="邀请码不存在、已使用或已作废")
    return {"success": True, "code": code, "state": "revoked"}

@router.post("/auth/login")
async def login(request: UserLogin):
    """用户登录"""
    result = login_user(request.username, request.password)
    if not result["success"]:
        raise HTTPException(status_code=401, detail=result["error"])
    return result

@router.get("/auth/me")
async def get_current_user(authorization: Optional[str] = Header(None)):
    """获取当前登录用户"""
    if not authorization:
        raise HTTPException(status_code=401, detail="未提供认证信息")
    
    token = authorization.replace("Bearer ", "") if authorization.startswith("Bearer ") else authorization
    user = get_user_by_token(token)
    
    if not user:
        raise HTTPException(status_code=401, detail="无效的认证信息")
    
    return {"success": True, "user": user.model_dump()}


@router.post("/auth/refresh")
async def refresh(authorization: Optional[str] = Header(None)):
    """令牌续期（滚动）：旧 token 有效则签发新 token，旧 token 立即失效。"""
    if not authorization:
        raise HTTPException(status_code=401, detail="未提供认证信息")
    token = authorization.replace("Bearer ", "") if authorization.startswith("Bearer ") else authorization
    new_token = refresh_token(token)
    if not new_token:
        raise HTTPException(status_code=401, detail="无效或已过期的认证信息")
    user = get_user_by_token(new_token)
    return {"success": True, "token": new_token, "user": user.model_dump() if user else None}


# ── v1.62 对话自动调用三档策略（A 完全自动 / B 敏感才确认（默认）/ C 全部确认）──
class PolicyUpdate(BaseModel):
    policy: str  # auto | balanced | confirm

_VALID_POLICY = {"auto", "balanced", "confirm"}


@router.get("/agent/policy")
async def get_agent_policy(user: dict = Depends(require_auth)):
    """读取当前用户「对话自动调用」档位。"""
    uid = user.get("id")
    from src.core import user_store
    users = user_store.load_users()
    u = users.get(uid, {})
    pol = u.get("agent_policy", "balanced")
    if pol not in _VALID_POLICY:
        pol = "balanced"
    return {"success": True, "policy": pol,
            "label": {"auto": "A · 完全自动", "balanced": "B · 敏感才确认（默认）", "confirm": "C · 全部确认"}[pol]}


@router.put("/agent/policy")
async def set_agent_policy(payload: PolicyUpdate, user: dict = Depends(require_auth)):
    """保存用户「对话自动调用」档位（A/B/C）。"""
    if payload.policy not in _VALID_POLICY:
        raise HTTPException(400, "档位必须是 auto / balanced / confirm")
    from src.core import user_store
    users = user_store.load_users()
    uid = user.get("id")
    if uid not in users:
        raise HTTPException(404, "用户不存在")
    users[uid]["agent_policy"] = payload.policy
    user_store.save_users(users)
    return {"success": True, "policy": payload.policy}
