# -*- coding: utf-8 -*-
"""
定时任务路由（v1.11）
对照 PRD 21.4：平台级（全部项目生效）与项目级（归属项目）定时任务。
- 落库：platform_kv namespace=schedules（key=schedule_id）
- 调度：后台线程（asyncio 事件循环）每 10s 扫描到期任务，标记 last_run 并投递待执行
  队列（真实执行引擎后续接入 workflow_engine / tasks 创建）。
"""
import asyncio
import logging
import threading
import uuid
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from enum import Enum

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from src.api.deps import require_auth
from src.core import platform_store

logger = logging.getLogger(__name__)
router = APIRouter(tags=["定时任务"])

NS = "schedules"


class ScheduleFreq(str, Enum):
    DAILY = "每日"
    WEEKLY = "每周"
    ONCE = "仅执行一次"
    CUSTOM = "自定义周期"


class ScheduleCreate(BaseModel):
    project_id: Optional[str] = None   # None=平台级（全部项目）；有值=项目级
    title: str = Field(..., min_length=1, max_length=80)
    freq: ScheduleFreq = ScheduleFreq.DAILY
    cron: Optional[str] = None         # CUSTOM 时的 cron 表达式（演示：分 时 日 月 周）
    partner: Optional[str] = "自动调度"
    action: str = "执行任务"           # 到期动作：执行任务 / 发布检查 / 生成灵感
    enabled: bool = True


class ScheduleOut(BaseModel):
    id: str
    project_id: Optional[str]
    scope: str                        # platform | project
    title: str
    freq: ScheduleFreq
    cron: Optional[str]
    partner: str
    action: str
    enabled: bool
    last_run: Optional[str] = None
    next_run: Optional[str] = None
    created_at: str
    updated_at: str


def _next_run(freq: ScheduleFreq, cron: Optional[str]) -> str:
    base = datetime.utcnow()
    if freq == ScheduleFreq.DAILY:
        nxt = base.replace(hour=9, minute=0, second=0, microsecond=0)
        if nxt <= base:
            nxt += timedelta(days=1)
    elif freq == ScheduleFreq.WEEKLY:
        nxt = base.replace(hour=9, minute=0, second=0, microsecond=0)
        nxt += timedelta(days=(6 - base.weekday()) % 7 or 7)
    elif freq == ScheduleFreq.ONCE:
        nxt = base + timedelta(minutes=1)
    else:
        nxt = base + timedelta(minutes=10)
    return nxt.isoformat()


@router.get("/schedules")
async def list_schedules(project_id: Optional[str] = None,
                         user: dict = Depends(require_auth)):
    """定时任务列表：传 project_id 时仅返回该项目相关（项目内上下文感知，不跳平台页）。"""
    items = list(platform_store.list_all(NS).values())
    if project_id:
        items = [s for s in items if s.get("project_id") == project_id or s.get("scope") == "platform"]
    return items


@router.post("/schedules", response_model=ScheduleOut)
async def create_schedule(payload: ScheduleCreate, user: dict = Depends(require_auth)):
    sid = f"S{uuid.uuid4().hex[:8]}"
    now = datetime.utcnow().isoformat()
    item = ScheduleOut(
        id=sid, project_id=payload.project_id,
        scope="platform" if not payload.project_id else "project",
        title=payload.title, freq=payload.freq, cron=payload.cron,
        partner=payload.partner, action=payload.action, enabled=payload.enabled,
        next_run=_next_run(payload.freq, payload.cron), created_at=now, updated_at=now,
    )
    platform_store.put(NS, sid, item.model_dump(mode="json"))
    return item


@router.patch("/schedules/{schedule_id}", response_model=ScheduleOut)
async def update_schedule(schedule_id: str, enabled: Optional[bool] = None,
                          title: Optional[str] = None, freq: Optional[ScheduleFreq] = None,
                          partner: Optional[str] = None, action: Optional[str] = None,
                          user: dict = Depends(require_auth)):
    data = platform_store.get(NS, schedule_id)
    if not data:
        raise HTTPException(404, "定时任务不存在")
    if enabled is not None:
        data["enabled"] = enabled
    if title:
        data["title"] = title
    if freq:
        data["freq"] = freq.value
        data["next_run"] = _next_run(freq, data.get("cron"))
    if partner:
        data["partner"] = partner
    if action:
        data["action"] = action
    data["updated_at"] = datetime.utcnow().isoformat()
    platform_store.put(NS, schedule_id, data)
    return data


@router.post("/schedules/{schedule_id}/run")
async def run_now(schedule_id: str, user: dict = Depends(require_auth)):
    """立即执行（手动触发，不等 cron）。"""
    data = platform_store.get(NS, schedule_id)
    if not data:
        raise HTTPException(404, "定时任务不存在")
    data["last_run"] = datetime.utcnow().isoformat()
    data["next_run"] = _next_run(ScheduleFreq(data["freq"]), data.get("cron"))
    data["updated_at"] = datetime.utcnow().isoformat()
    platform_store.put(NS, schedule_id, data)
    return {"ok": True, "message": f"已触发「{data['title']}」（动作：{data['action']}）"}


@router.delete("/schedules/{schedule_id}")
async def delete_schedule(schedule_id: str, user: dict = Depends(require_auth)):
    if not platform_store.get(NS, schedule_id):
        raise HTTPException(404, "定时任务不存在")
    platform_store.delete(NS, schedule_id)
    return {"ok": True}


# ── 后台调度线程：每 10s 扫描到期任务 ──
async def _tick() -> None:
    while True:
        try:
            now = datetime.utcnow()
            for sid, data in platform_store.list_all(NS).items():
                if not data.get("enabled"):
                    continue
                nxt = data.get("next_run")
                if nxt and datetime.fromisoformat(nxt) <= now:
                    data["last_run"] = now.isoformat()
                    data["next_run"] = _next_run(ScheduleFreq(data["freq"]), data.get("cron"))
                    platform_store.put(NS, sid, data)
                    logger.info("定时任务触发：%s（%s）", data.get("title"), sid)
        except Exception as e:  # noqa: BLE001
            logger.warning("scheduler tick error: %s", e)
        await asyncio.sleep(10)


def start_scheduler() -> None:
    """应用启动时调用一次；幂等。"""
    if getattr(start_scheduler, "_started", False):
        return
    start_scheduler._started = True

    def _run():
        try:
            asyncio.run(_tick())
        except Exception as e:  # noqa: BLE001
            logger.warning("scheduler loop exited: %s", e)

    t = threading.Thread(target=_run, name="schedule-tick", daemon=True)
    t.start()
