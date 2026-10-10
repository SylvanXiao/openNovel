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
from collections import OrderedDict
from datetime import datetime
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
    get_memory_manager, _validate_project_id, require_auth,
    get_tracking_manager, get_truth_manager,
)
from src.core.auth import (
    UserRegister, UserLogin, User,
    register_user, login_user, get_user_by_token, add_project_to_user,
    refresh_token,
)
from src.agents import (
    ShijianAgent, QingceAgent, RensheAgent, BimoAgent,
    JiaoshenAgent, KeyuanAgent, ShiliaoAgent,
)

router = APIRouter(tags=["认证"])

@router.post("/auth/register")
async def register(request: UserRegister):
    """用户注册"""
    result = register_user(request.username, request.password, request.email)
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["error"])
    return result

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
