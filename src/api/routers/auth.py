# -*- coding: utf-8 -*-
"""
认证路由 - /auth/* 端点
"""
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.core.auth import (
    UserRegister, UserLogin, User,
    register_user, login_user, get_user_by_token
)

router = APIRouter(prefix="/auth", tags=["认证"])


class RegisterRequest(BaseModel):
    username: str
    password: str
    email: Optional[str] = None


class LoginRequest(BaseModel):
    username: str
    password: str


class AuthResponse(BaseModel):
    success: bool
    token: Optional[str] = None
    user: Optional[dict] = None
    detail: Optional[str] = None


@router.post("/register", response_model=AuthResponse)
async def register(request: RegisterRequest):
    """用户注册"""
    try:
        user = register_user(
            username=request.username,
            password=request.password,
            email=request.email
        )
        token = login_user(request.username, request.password)
        return AuthResponse(
            success=True,
            token=token,
            user={"id": user.id, "username": user.username, "email": user.email}
        )
    except Exception as e:
        return AuthResponse(success=False, detail=str(e))


@router.post("/login", response_model=AuthResponse)
async def login(request: LoginRequest):
    """用户登录"""
    try:
        token = login_user(request.username, request.password)
        user = get_user_by_token(token)
        if not user:
            return AuthResponse(success=False, detail="登录失败")

        return AuthResponse(
            success=True,
            token=token,
            user={"id": user.id, "username": user.username, "email": getattr(user, 'email', None)}
        )
    except Exception as e:
        return AuthResponse(success=False, detail=str(e))


@router.get("/me")
async def get_me(authorization: str = Depends(lambda x: x)):
    """获取当前用户信息"""
    token = authorization.replace("Bearer ", "") if authorization.startswith("Bearer ") else authorization
    user = get_user_by_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="无效的认证信息")

    return {
        "success": True,
        "user": {"id": user.id, "username": user.username, "email": getattr(user, 'email', None)}
    }