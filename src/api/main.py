# -*- coding: utf-8 -*-
"""
OpenNovel API - AI小说家后端服务

提供完整的小说创作工作流API
"""
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
import sys
import os
import json
import re
from datetime import datetime
import asyncio
import logging
from collections import OrderedDict

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 加载 .env（API Key、代理等环境变量），需在任何配置读取之前执行
# 优先加载用户目录 ~/.opennovel/.env（避免密钥随同步盘/仓库扩散），再回退项目根 .env
try:
    from dotenv import load_dotenv
    _project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    _external_env = os.path.join(os.path.expanduser("~"), ".opennovel", ".env")
    if os.path.exists(_external_env):
        load_dotenv(_external_env)
    load_dotenv(os.path.join(_project_root, ".env"))
except ImportError:
    pass

from src.core import (
    ProjectManager, ModelManager, WorkflowEngine, 
    Phase, PhaseResult, CreationMode, ProjectStatus, MemoryManager,
    MediaGenerator, MediaError
)
from src.api.deps import (
    project_manager, model_manager, media_generator,
    workflow_engine, agents, memory_managers,
    get_memory_manager, _validate_project_id, require_auth,
)

from src.core.auth import (
    UserRegister, UserLogin, User,
    register_user, login_user, get_user_by_token, add_project_to_user
)
from src.agents import (
    ShijianAgent, QingceAgent, RensheAgent, BimoAgent,
    JiaoshenAgent, KeyuanAgent, ShiliaoAgent
)
from fastapi import Header, Depends, Request
from starlette.middleware.base import BaseHTTPMiddleware
import re
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from src.core.rate_limiter import limiter, rate_limit_exceeded_handler

# ============== 安全中间件 ==============

# 不需要认证的路径
PUBLIC_PATHS = {
    "/", "/health",
    "/auth/register", "/auth/login", "/auth/me",
    "/docs", "/openapi.json", "/redoc",
}

async def _is_public_path(path: str) -> bool:
    """检查路径是否为公开路径"""
    if path in PUBLIC_PATHS:
        return True
    # 匹配静态资源
    if path.startswith("/static/") or path.startswith("/favicon"):
        return True
    return False

class AuthMiddleware(BaseHTTPMiddleware):
    """认证中间件 — 自动保护所有非公开端点"""
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        
        # 公开路径跳过认证
        if await _is_public_path(path):
            return await call_next(request)
        
        # 验证 token
        authorization = request.headers.get("authorization")
        if not authorization:
            from fastapi.responses import JSONResponse
            return JSONResponse(status_code=401, content={"detail": "未提供认证信息"})
        
        token = authorization.replace("Bearer ", "") if authorization.startswith("Bearer ") else authorization
        user = get_user_by_token(token)
        
        if not user:
            from fastapi.responses import JSONResponse
            return JSONResponse(status_code=401, content={"detail": "无效的认证信息"})
        
        # 将用户信息注入 request state
        request.state.user = user
        return await call_next(request)


app = FastAPI(
    title="OpenNovel API",
    description="AI小说家 - 多Agent协同创作系统",
    version="1.0.0"
)

# 添加限流器状态
app.state.limiter = limiter

# 添加限流异常处理器
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

# 添加认证中间件（在 CORS 之前）
app.add_middleware(AuthMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:3001", "http://127.0.0.1:3001"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)
# ============== 路由挂载（按域拆分） ==============

from src.api.routers.basic import router as basic_router
from src.api.routers.auth import router as auth_router
from src.api.routers.projects import router as projects_router
from src.api.routers.generation import router as generation_router
from src.api.routers.writing import router as writing_router
from src.api.routers.review import router as review_router
from src.api.routers.tracking import router as tracking_router
from src.api.routers.truth import router as truth_router
from src.api.routers.config import router as config_router
from src.api.routers.extras import router as extras_router

app.include_router(basic_router)
app.include_router(auth_router)
app.include_router(projects_router)
app.include_router(generation_router)
app.include_router(writing_router)
app.include_router(review_router)
app.include_router(tracking_router)
app.include_router(truth_router)
app.include_router(config_router)
app.include_router(extras_router)

# ============== 启动配置 ==============

if __name__ == "__main__":
    import uvicorn
    from src.config import API_HOST, API_PORT
    uvicorn.run(app, host=API_HOST, port=API_PORT)
