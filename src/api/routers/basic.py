# -*- coding: utf-8 -*-
"""
基础路由（从 main.py 按域拆分生成，勿手改头部）
"""
import sys
import os
import json
import re
import time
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
)
from src.agents import (
    ShijianAgent, QingceAgent, RensheAgent, BimoAgent,
    JiaoshenAgent, KeyuanAgent, ShiliaoAgent,
)

router = APIRouter(tags=["基础"])

# F15：进程身份（供重启脚本与运维核对，避免"重启了但加载的是旧代码"）
_PROCESS_STARTED_TS = time.time()

def _app_version() -> str:
    try:
        from src import __version__
        return __version__
    except Exception:
        return "unknown"

@router.get("/")
async def root():
    """API根路径"""
    return {
        "message": "OpenNovel API v1.0", 
        "status": "running",
        "agents": list(agents.keys())
    }

@router.get("/health")
async def health_check():
    """健康检查：含进程身份，可用于确认代码是否已加载"""
    return {
        "status": "healthy",
        "agents_loaded": len(agents),
        "pid": os.getpid(),
        "started_at": datetime.fromtimestamp(_PROCESS_STARTED_TS).isoformat(timespec="seconds"),
        "uptime_seconds": int(time.time() - _PROCESS_STARTED_TS),
        "version": _app_version(),
    }
