# -*- coding: utf-8 -*-
"""
OpenNovel API - AI小说家后端服务

提供完整的小说创作工作流API
"""
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, PlainTextResponse, JSONResponse
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
import sys
import os
import json
import re
import time
from datetime import datetime
import asyncio
import logging
from collections import OrderedDict

_PROCESS_START = time.monotonic()

# 配置日志（结构化格式：时间 / 级别 / logger / 消息；容器内统一输出到 stdout）
logging.basicConfig(
    level=getattr(logging, os.getenv("LOG_LEVEL", "INFO").upper(), logging.INFO),
    # trace_id 由 trace_context.TraceIdFilter 注入；请求外显示为 '-'
    format="%(asctime)s | %(levelname)-7s | %(trace_id)s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)],
    force=True,
)
logger = logging.getLogger(__name__)

# 让每条日志都带上当前请求的 trace_id（最外层 TraceContextMiddleware 负责绑定）
from src.core import trace_context
trace_context.install_log_filter()

# 进程内请求统计（/metrics 端点数据源）
_stats = {
    "total_requests": 0,
    "total_errors": 0,
    "slow_requests": 0,
    "started_at": "",
    "by_method": {},
    "by_status": {},
    "total_duration_ms": 0.0,
    "rate_limited": 0,
}

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 加载 .env（API Key、代理等环境变量），需在任何配置读取之前执行
# 优先加载用户目录 ~/.opennovel/.env（避免密钥随同步盘/仓库扩散），再回退项目根 .env
try:
    from dotenv import load_dotenv
    _project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    _external_env = os.path.join(os.path.expanduser("~"), ".opennovel", ".env")
    if os.path.exists(_external_env):
        load_dotenv(_external_env)
    load_dotenv(os.path.join(_project_root, ".env"), override=True)  # 项目 .env 权威，覆盖沙箱注入的错误 key
except ImportError:
    pass

# Docker secrets：Compose 只传 <NAME>_FILE 路径，这里在读配置前载入真实值。
# 缺失文件直接退出，避免服务带着空密钥启动。
from src.core.secret_files import load_secret_files
try:
    load_secret_files()
except RuntimeError as exc:
    logger.critical("密钥文件加载失败：%s", exc)
    raise SystemExit(1)

# 启动自检放在所有组件实例化之前：数据库/目录/配置不可用时给出明确原因并退出，
# 而不是在 import deps 时抛一段 FileNotFoundError 栈（P0-7）
from src.core import deploy_check
deploy_check.enforce()

from src.core import (
    ProjectManager, ModelManager, WorkflowEngine, 
    Phase, PhaseResult, CreationMode, ProjectStatus, MemoryManager,
    MediaGenerator, MediaError
)
from src.api.deps import (
    project_manager, model_manager, media_generator,
    workflow_engine, agents, memory_managers,
    get_memory_manager, _validate_project_id, require_auth,
    user_can_access_project,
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
    "/", "/health", "/ready",
    "/metrics",
    "/auth/register", "/auth/login", "/auth/me", "/auth/registration-mode",
    "/docs", "/openapi.json", "/redoc",
}

async def _is_public_path(path: str, method: str = "GET") -> bool:
    """检查路径是否为公开路径"""
    if path in PUBLIC_PATHS:
        return True
    # 匹配静态资源
    if path.startswith("/static/") or path.startswith("/favicon"):
        return True
    # 封面图片读取（<img> 直连 / 市场展示）：仅 GET 公开；写操作仍走鉴权
    if method == "GET" and path.startswith("/projects/") and path.endswith("/cover"):
        return True
    return False


# 从路径中提取项目 ID：/projects/<id>/...（兼容带 /api 前缀的调用）
_PROJECT_PATH_RE = re.compile(r"^/(?:api/)?projects/([A-Za-z0-9_-]{1,64})(?:/|$)")

# /projects 下的静态子路径，不是 project_id：不参与归属校验，否则会被误判 403
_RESERVED_PROJECT_SEGMENTS = {"import", "recycle", "demo"}


def _project_id_from_path(path: str) -> str | None:
    m = _PROJECT_PATH_RE.match(path)
    if not m:
        return None
    candidate = m.group(1)
    if candidate in _RESERVED_PROJECT_SEGMENTS:
        return None
    return candidate

class AuthMiddleware(BaseHTTPMiddleware):
    """认证中间件 — 自动保护所有非公开端点"""
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        
        # 公开路径跳过认证
        if await _is_public_path(path, request.method):
            return await call_next(request)
        
        # 验证 token
        authorization = request.headers.get("authorization")
        if not authorization:
            from fastapi.responses import JSONResponse
            return JSONResponse(status_code=401, content={"detail": "未提供认证信息"})
        
        # 仅接受标准 Bearer 令牌格式；裸 token / 其他前缀一律视为无效
        if not authorization.startswith("Bearer "):
            from fastapi.responses import JSONResponse
            return JSONResponse(status_code=401, content={"detail": "无效的认证信息"})
        token = authorization[len("Bearer "):].strip()
        if not token:
            from fastapi.responses import JSONResponse
            return JSONResponse(status_code=401, content={"detail": "无效的认证信息"})
        user = get_user_by_token(token)
        
        if not user:
            from fastapi.responses import JSONResponse
            return JSONResponse(status_code=401, content={"detail": "无效的认证信息"})
        
        # 将用户信息注入 request state
        request.state.user = user

        # 项目级归属校验：路径里带 project_id 的接口，非本人项目一律 403。
        # 公开路径（如封面 GET）在上面已跳过，不会走到这里。
        project_id = _project_id_from_path(path)
        if project_id:
            if not user_can_access_project(user, project_id):
                from fastapi.responses import JSONResponse
                return JSONResponse(status_code=403, content={"detail": "无权访问该项目"})
            # 把「当前项目」绑定到本次请求上下文：并发请求各持一份，不再互相覆盖
            project_manager.set_current_project(project_id)

        # 请求级上下文统一在入口建立、在 finally 成对清理：
        # 不依赖"单 worker + Starlette 每请求新 context"的隐式保证，
        # 这样 BackgroundTasks / create_task 复制 context 时也不会读到上一个请求的资源。
        from src.core import usage_scope, request_cache
        from src.agents.base_agent import (
            set_request_memory_manager, reset_request_memory_manager,
        )
        uid = user.get("id") if isinstance(user, dict) else getattr(user, "id", None)
        usage_tokens = usage_scope.bind(uid, project_id)
        cache_token = request_cache.set_request_cache({})
        memory_token = set_request_memory_manager(None)
        try:
            return await call_next(request)
        finally:
            # 逆序清理：记忆 → 资源缓存 → 用量归属
            reset_request_memory_manager(memory_token)
            request_cache.reset_request_cache(cache_token)
            usage_scope.reset(usage_tokens)
            if project_id:
                project_manager.clear_current_project()


class RequestLogMiddleware(BaseHTTPMiddleware):
    """请求日志中间件 — 记录方法、路径、状态码、耗时，慢请求告警"""
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if not _stats["started_at"]:
            from datetime import datetime as _dt
            _stats["started_at"] = _dt.now().isoformat()
        # 跳过健康检查、指标抓取与静态资源，避免噪音与自限流
        if path in ("/", "/health", "/ready", "/metrics") or path.startswith(
            ("/docs", "/redoc", "/openapi.json", "/static/")
        ):
            return await call_next(request)

        # 跨副本限流：计数写共享数据库，两个 backend 看到同一份额度
        from src.core import distributed_rate_limit
        decision = None
        if distributed_rate_limit.enabled():
            # 登录/注册/令牌刷新属于认证前的高风险端点：用独立命名空间 + 更严额度，
            # 防止爆破密码占用全局 120/min 的宽松额度。此时 AuthMiddleware 尚未注入
            # request.state.user，identity_from_request 会按真实 IP 计数。
            auth_sensitive = path in (
                "/auth/login", "/auth/register", "/auth/refresh"
            )
            try:
                decision = distributed_rate_limit.check(
                    distributed_rate_limit.identity_from_request(request),
                    limit=(distributed_rate_limit.auth_limit_per_minute()
                           if auth_sensitive else distributed_rate_limit.limit_per_minute()),
                    namespace="auth" if auth_sensitive else "global",
                )
            except Exception:
                # 限流存储故障时放行并告警，避免整站不可用；监控看 rate_limit_enabled 与错误日志
                logger.exception("限流检查失败，本请求放行")
                decision = None
            if decision is not None and not decision["allowed"]:
                _stats["rate_limited"] += 1
                logger.warning("限流命中 %s %s (%s/%s)",
                               request.method, path, decision["count"], decision["limit"])
                return JSONResponse(
                    status_code=429,
                    content={"detail": "请求过于频繁，请稍后再试",
                             "retry_after_seconds": decision["retry_after"]},
                    headers={
                        "Retry-After": str(decision["retry_after"]),
                        "X-RateLimit-Limit": str(decision["limit"]),
                        "X-RateLimit-Remaining": "0",
                    },
                )

        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("请求异常 %s %s", request.method, path)
            raise
        duration_ms = (time.perf_counter() - start) * 1000
        status = response.status_code
        if decision is not None:
            response.headers["X-RateLimit-Limit"] = str(decision["limit"])
            response.headers["X-RateLimit-Remaining"] = str(decision["remaining"])
        # 更新统计
        _stats["total_requests"] += 1
        _stats["total_duration_ms"] += duration_ms
        _stats["by_method"][request.method] = _stats["by_method"].get(request.method, 0) + 1
        _stats["by_status"][str(status)] = _stats["by_status"].get(str(status), 0) + 1
        if status >= 400:
            _stats["total_errors"] += 1
        if duration_ms > 2000:
            _stats["slow_requests"] += 1
        log_fn = logger.warning if duration_ms > 2000 else logger.info
        log_fn(
            "%s %s -> %s (%.0fms)",
            request.method, path, status, duration_ms,
        )
        return response

class TraceContextMiddleware(BaseHTTPMiddleware):
    """链路追踪中间件（最外层）：绑定 trace_id、注入日志、回写响应头。

    放在 CORS 之外，认证失败/限流/异常也能拿到同一个 trace_id；
    即使下游抛异常也补一个带 trace_id 的 500，便于用户截图报障。
    """

    async def dispatch(self, request: Request, call_next):
        ctx = trace_context.bind(request.headers)
        try:
            try:
                response = await call_next(request)
            except Exception:
                logger.exception("未处理异常 trace_id=%s %s %s", ctx.trace_id,
                                 request.method, request.url.path)
                response = JSONResponse(
                    status_code=500,
                    content={"detail": "内部服务器错误", "trace_id": ctx.trace_id},
                )
            response.headers.update(ctx.response_headers())
            return response
        finally:
            ctx.reset()


app = FastAPI(
    title="OpenNovel API",
    description="AI小说家 - 多Agent协同创作系统",
    version="1.0.0"
)

@app.get("/metrics")
async def metrics():
    """Prometheus 文本指标：HTTP、任务队列、模型账本、备份状态。"""
    from src.core import metrics as _metrics
    return PlainTextResponse(
        _metrics.render(_stats, _uptime_seconds()),
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )


def _maybe_backup_on_start() -> None:
    """BACKUP_ON_START=1 时在启动前执行一次数据备份（失败仅告警，不影响服务启动）"""
    import os as _os
    if _os.getenv("BACKUP_ON_START", "").lower() not in ("1", "true", "yes"):
        return
    try:
        from scripts.backup import backup, default_out_dir
        import sys as _sys
        root = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
        backup(root, default_out_dir(), keep=10)
    except Exception as _e:
        logger.warning("启动自动备份失败: %s", _e)
    else:
        logger.info("启动自动备份完成")


def _uptime_seconds() -> int:
    """进程存活时长（秒）。"""
    return max(0, int(time.monotonic() - _PROCESS_START))


# 添加限流器状态
app.state.limiter = limiter

# 添加限流异常处理器
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

# 添加请求日志中间件（最外层）与认证中间件（在 CORS 之前）
app.add_middleware(RequestLogMiddleware)
app.add_middleware(AuthMiddleware)

# 允许的跨域来源：默认本地开发端口；部署到其他域（含局域网 IP / 反向代理域名）时
# 用 OPENNOVEL_CORS_ORIGINS 覆盖，逗号分隔，如 "http://1.2.3.4:3000,https://novel.example.com"
_cors_origins = [
    o.strip()
    for o in os.getenv(
        "OPENNOVEL_CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001,http://127.0.0.1:3001",
    ).split(",")
    if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)
# 最后添加 = 最外层：链路上下文要覆盖 CORS 预检、认证失败与限流分支
app.add_middleware(TraceContextMiddleware)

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
from src.api.routers.tasks import router as tasks_router
from src.api.routers.abilities import router as abilities_router
from src.api.routers.publish import router as publish_router
from src.api.routers.dialogs import router as dialogs_router
from src.api.routers.schedules import router as schedules_router
from src.api.routers.jobs import router as jobs_router
from src.api.routers.model_gateway import router as model_gateway_router
from src.api.routers.notifications import router as notifications_router
from src.api.routers.story_tools import router as story_tools_router
from src.api.routers.chapter_editor import router as chapter_editor_router
from src.api.routers.writing_sidebar import router as writing_sidebar_router
from src.api.routers.chapter_polish import router as chapter_polish_router
from src.api.routers.chapter_outline import router as chapter_outline_router
from src.api.routers.battle_scene import router as battle_scene_router
from src.api.routers.environment_scene import router as environment_scene_router
from src.api.routers.chapter_score import router as chapter_score_router
from src.api.routers.character_tracking import router as character_tracking_router
from src.api.routers.foreshadowing import router as foreshadowing_router
from src.api.routers.title_generator import router as title_generator_router
from src.api.routers.sensitive_words import router as sensitive_words_router
from src.api.routers.writing_stats import router as writing_stats_router
from src.api.routers.intro_title import router as intro_title_router
from src.api.routers.novel_design_tools import router as novel_design_tools_router
from src.api.routers.writing_assist_tools import router as writing_assist_tools_router
from src.api.routers.relationship_timeline import router as relationship_timeline_router
from src.api.routers.comments_plans import router as comments_plans_router
from src.api.routers.chapter_card import router as chapter_card_router
from src.api.routers.chapter_health import router as chapter_health_router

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
app.include_router(tasks_router)
app.include_router(jobs_router)
app.include_router(model_gateway_router)
app.include_router(abilities_router)
app.include_router(publish_router)
app.include_router(dialogs_router)
app.include_router(schedules_router)
app.include_router(notifications_router)
app.include_router(story_tools_router)
app.include_router(chapter_editor_router)
app.include_router(writing_sidebar_router)
app.include_router(chapter_polish_router)
app.include_router(chapter_outline_router)
app.include_router(battle_scene_router)
app.include_router(environment_scene_router)
app.include_router(chapter_score_router)
app.include_router(character_tracking_router)
app.include_router(foreshadowing_router)
app.include_router(title_generator_router)
app.include_router(sensitive_words_router)
# writing_stats_router 与 story_tools_router 重复注册 /projects/{id}/writing-stats，
# 生效者恒为上方 story_tools_router（先注册），本实现从未被调用；前端依赖 story_tools 版字段。
# 停用注册以消除"改一个、生效另一个"的隐患，文件保留备查。
# app.include_router(writing_stats_router)
app.include_router(intro_title_router)
app.include_router(novel_design_tools_router)
app.include_router(writing_assist_tools_router)
app.include_router(relationship_timeline_router)
app.include_router(comments_plans_router)
app.include_router(chapter_card_router)
app.include_router(chapter_health_router)

# ============== 启动配置 ==============

from src.api.routers.schedules import start_scheduler
from src.core.job_runner import start_worker
start_scheduler()
start_worker()

try:
    from src.core import distributed_rate_limit
    distributed_rate_limit.init_db()
except Exception as _rate_err:
    logger.warning("限流表初始化失败（请求将跳过限流）：%s", _rate_err)

_maybe_backup_on_start()


def _start_backup_scheduler() -> None:
    """每日定时备份：daemon 线程按 BACKUP_HOUR（默认 03:00）循环调度。

    BACKUP_ENABLED=0 可关闭；失败仅告警，不影响服务。
    """
    import threading
    import time as _time
    from datetime import datetime, timedelta

    if os.getenv("BACKUP_ENABLED", "").lower() in ("0", "false", "no"):
        return
    try:
        hour = int(os.getenv("BACKUP_HOUR", "3"))
    except ValueError:
        hour = 3
    keep = int(os.getenv("BACKUP_KEEP", "10"))

    def _loop() -> None:
        while True:
            now = datetime.now()
            nxt = now.replace(hour=hour, minute=0, second=5, microsecond=0)
            if nxt <= now:
                nxt += timedelta(days=1)
            _time.sleep(max(1, (nxt - now).total_seconds()))
            try:
                from scripts.backup import backup, default_out_dir
                root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
                backup(root, default_out_dir(), keep=keep)
                try:
                    from src.core import distributed_rate_limit
                    distributed_rate_limit.prune(older_than_seconds=3600)
                except Exception:
                    pass
                logger.info("定时备份完成（每日 %02d:00）", hour)
            except Exception as _e:
                logger.warning("定时备份失败: %s", _e)

    threading.Thread(target=_loop, daemon=True, name="backup-scheduler").start()
    logger.info("定时备份已启用：每日 %02d:00，保留 %d 份（BACKUP_ENABLED=0 可关闭）", hour, keep)


_start_backup_scheduler()

if __name__ == "__main__":
    import uvicorn
    from src.config import API_HOST, API_PORT
    uvicorn.run(app, host=API_HOST, port=API_PORT)
