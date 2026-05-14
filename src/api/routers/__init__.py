# -*- coding: utf-8 -*-
"""
API Routers - 模块化路由
"""
from fastapi import APIRouter

# 导入所有router
from .auth import router as auth_router
from .projects import router as projects_router

__all__ = ["auth_router", "projects_router"]