# -*- coding: utf-8 -*-
"""
任务队列 worker（P0-3）

- 独立进程入口：`python scripts/run_worker.py`（compose 里的 worker 服务）
- 单机默认：Web 进程内启动一个 daemon 线程消费（OPENNOVEL_WORKER_IN_WEB=0 可关闭）
- 认领任务后按 timeout_sec 执行；执行期间心跳续租；异常按 jobs.fail 重试/终止
"""
from __future__ import annotations

import asyncio
import logging
import os
import socket
import sys
import threading
import uuid
from datetime import datetime
from typing import Any, Callable, Dict

from src.core import jobs

logger = logging.getLogger(__name__)

ProgressCb = Callable[[int, str], None]

HANDLERS: Dict[str, Callable[[Dict[str, Any], ProgressCb], Any]] = {}


def register(kind: str):
    def deco(fn):
        HANDLERS[kind] = fn
        return fn
    return deco


def _noop(_pct: int, _msg: str) -> None:
    return None


@register("schedule.run")
async def _handle_schedule(payload: Dict[str, Any], progress: ProgressCb) -> Dict[str, Any]:
    from src.api.routers.schedules import execute_action, _next_run, ScheduleFreq
    from src.core import platform_store

    sid = payload["schedule_id"]
    data = payload.get("schedule") or platform_store.get("schedules", sid) or {}
    trigger = payload.get("trigger", "schedule")
    dry_run = payload.get("dry_run")
    if dry_run is not None:
        data = dict(data, dry_run=bool(dry_run))

    progress(15, "准备执行")
    result = await execute_action(sid, data, progress_cb=progress)
    progress(95, "写入执行记录")

    fresh = platform_store.get("schedules", sid)
    if fresh:
        fresh["last_run"] = datetime.now().isoformat()
        if trigger == "manual":
            fresh["next_run"] = _next_run(ScheduleFreq(fresh.get("freq", "每日")), fresh.get("cron"))
        if str(fresh.get("freq")) == ScheduleFreq.ONCE.value:
            fresh["enabled"] = False
        fresh["updated_at"] = datetime.now().isoformat()
        platform_store.put("schedules", sid, fresh)
    return result


@register("task.run")
async def _handle_task(payload: Dict[str, Any], progress: ProgressCb) -> Dict[str, Any]:
    from src.api.routers.schedules import execute_action
    from src.core import platform_store

    task_id = payload["task_id"]
    data = payload.get("data") or {}
    t = platform_store.get("tasks", task_id)
    if not t:
        raise RuntimeError("任务不存在（可能已被删除）")
    running = dict(t)
    running["status"] = "进行中"
    running["updated_at"] = datetime.utcnow().isoformat()
    platform_store.put("tasks", task_id, running)
    progress(15, "准备执行")
    try:
        res = await execute_action(task_id, data, existing_task_id=task_id, notify=False,
                                   progress_cb=progress)
    except Exception as exc:
        failed = dict(platform_store.get("tasks", task_id) or t)
        failed["status"] = "阻塞"
        failed["outputs"] = [f"执行失败：{exc}"]
        failed["updated_at"] = datetime.utcnow().isoformat()
        platform_store.put("tasks", task_id, failed)
        raise
    return res


async def _run_job(job: Dict[str, Any], worker_id: str) -> None:
    jid = job["id"]
    kind = job["kind"]
    handler = HANDLERS.get(kind)
    if not handler:
        jobs.fail(jid, f"未知任务类型：{kind}", retryable=False)
        return

    stop = threading.Event()

    def _beat() -> None:
        while not stop.wait(60):
            try:
                jobs.heartbeat(jid, worker_id, int(job["timeout_sec"]) + 60)
            except Exception as exc:  # noqa: BLE001
                logger.warning("job heartbeat failed %s: %s", jid, exc)

    beat = threading.Thread(target=_beat, name=f"job-beat-{jid}", daemon=True)
    beat.start()

    def _progress(pct: int, msg: str) -> None:
        try:
            jobs.set_progress(jid, pct, msg)
        except Exception:  # noqa: BLE001
            pass

    timeout = int(job.get("timeout_sec") or 900)
    from src.core import usage_scope
    try:
        with usage_scope.scope(job.get("owner_id"), job.get("project_id")):
            result = await asyncio.wait_for(handler(job["payload"], _progress), timeout=timeout)
        jobs.complete(jid, result)
        logger.info("job %s (%s) succeeded", jid, kind)
    except asyncio.TimeoutError:
        jobs.fail(jid, f"执行超时（>{timeout}s），已中断并记录失败")
        logger.warning("job %s timed out after %ss", jid, timeout)
    except Exception as exc:  # noqa: BLE001
        jobs.fail(jid, f"{type(exc).__name__}: {exc}")
        logger.warning("job %s failed: %s", jid, exc)
    finally:
        stop.set()


async def run_forever(poll_seconds: float = 2.0) -> None:
    worker_id = f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:6]}"
    logger.info("worker started: %s", worker_id)
    while True:
        try:
            for jid in jobs.recover_stale():
                logger.warning("recovered stale job: %s", jid)
            job = jobs.claim(worker_id)
            if job:
                await _run_job(job, worker_id)
                continue
        except Exception as exc:  # noqa: BLE001
            logger.warning("worker loop error: %s", exc)
        await asyncio.sleep(max(0.5, float(poll_seconds)))


def start_worker() -> None:
    """Web 进程内嵌 worker（单机默认）；多副本部署时设 OPENNOVEL_WORKER_IN_WEB=0。"""
    if getattr(start_worker, "_started", False):
        return
    start_worker._started = True
    if os.getenv("OPENNOVEL_WORKER_IN_WEB", "1").strip().lower() in ("0", "false", "no"):
        logger.info("embedded worker disabled by OPENNOVEL_WORKER_IN_WEB")
        return
    if "pytest" in sys.modules:
        return
    poll = float(os.getenv("OPENNOVEL_WORKER_POLL", "2"))

    def _run() -> None:
        try:
            asyncio.run(run_forever(poll))
        except Exception as exc:  # noqa: BLE001
            logger.warning("embedded worker exited: %s", exc)

    t = threading.Thread(target=_run, name="job-worker", daemon=True)
    t.start()
