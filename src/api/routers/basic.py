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
    """存活检查（liveness）：只证明进程在跑，不探测数据库/磁盘等依赖"""
    return {
        "status": "healthy",
        "agents_loaded": len(agents),
        "pid": os.getpid(),
        "started_at": datetime.fromtimestamp(_PROCESS_STARTED_TS).isoformat(timespec="seconds"),
        "uptime_seconds": int(time.time() - _PROCESS_STARTED_TS),
        "version": _app_version(),
    }


def _probe_dir(path: str) -> tuple:
    """目录可写探测：写一个临时文件并删掉"""
    import tempfile
    try:
        os.makedirs(path, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path, prefix=".ready_probe_", delete=True) as f:
            f.write(b"ok")
        return True, ""
    except Exception as exc:
        return False, str(exc)[:160]


@router.get("/ready")
async def readiness_check():
    """就绪检查（readiness）：数据库、数据目录、项目目录、模型配置都会真实探测。

    任一依赖不可用返回 503，避免编排/健康检查把「进程活着但不可服务」当成健康。
    """
    from src.core import db
    from src.config import DATA_DIR, PROJECTS_DIR, CONFIG_PATH

    checks = {}
    ok = True

    try:
        info = db.healthcheck()
        checks["database"] = {"ok": True, **db.describe(), "latency_ms": info["latency_ms"]}
    except Exception as exc:
        ok = False
        checks["database"] = {"ok": False, "error": str(exc)[:200], **db.describe()}

    for name, path in (("data_dir", str(DATA_DIR)), ("projects_dir", str(PROJECTS_DIR))):
        passed, err = _probe_dir(path)
        checks[name] = {"ok": passed, "path": path}
        if not passed:
            checks[name]["error"] = err
            ok = False

    config_ok = True
    config_error = ""
    if CONFIG_PATH.exists():
        try:
            json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
        except Exception as exc:
            config_ok = False
            config_error = str(exc)[:160]
    checks["model_config"] = {"ok": config_ok, "path": str(CONFIG_PATH)}
    if config_error:
        checks["model_config"]["error"] = config_error
        ok = False

    return JSONResponse(
        status_code=200 if ok else 503,
        content={
            "status": "ready" if ok else "not_ready",
            "pid": os.getpid(),
            "version": _app_version(),
            "checks": checks,
        },
    )
