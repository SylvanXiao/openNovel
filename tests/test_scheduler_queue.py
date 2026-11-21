# -*- coding: utf-8 -*-
"""P0-4 调度入队语义：错过跳过、到期入队、同一时间槽去重。"""
import asyncio
from datetime import datetime, timedelta

import pytest


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENNOVEL_SQLITE_PATH", str(tmp_path / "sched.db"))
    monkeypatch.delenv("OPENNOVEL_DB_URL", raising=False)
    monkeypatch.setenv("OPENNOVEL_SCHEDULE_CATCHUP", "none")
    from src.core import db, jobs, platform_store
    db.close()
    jobs._schema_ready = False
    platform_store._schema_ready = False
    jobs.init_db()
    platform_store.init_db()
    yield platform_store, jobs
    db.close()
    jobs._schema_ready = False
    platform_store._schema_ready = False


def _put_schedule(ps, sid, next_run, dry_run=False, action="发布检查"):
    ps.put("schedules", sid, {
        "id": sid, "project_id": None, "scope": "platform", "title": f"测试{sid}",
        "freq": "每日", "cron": None, "partner": "自动调度", "action": action,
        "phase": "章节", "dry_run": dry_run, "enabled": True, "owner_id": "u1",
        "next_run": next_run.isoformat(), "created_at": next_run.isoformat(),
        "updated_at": next_run.isoformat(),
    })


def test_overdue_is_skipped_not_run(env):
    ps, jobs = env
    old = datetime.now() - timedelta(minutes=30)
    _put_schedule(ps, "S_old", old)

    from src.api.routers.schedules import tick_once
    asyncio.run(tick_once())

    assert jobs.list_jobs(kind="schedule.run", is_admin=True) == []
    runs = ps.list_all("schedule_runs")
    assert any(r.get("skipped") for r in runs.values())
    s = ps.get("schedules", "S_old")
    assert datetime.fromisoformat(s["next_run"]) > datetime.now()


def test_due_enqueues_dry_run_and_slot_is_unique(env):
    ps, jobs = env
    # 刚到期（未超过 grace），应入队；章节阶段默认强制 dry_run
    due = datetime.now() - timedelta(seconds=5)
    _put_schedule(ps, "S_due", due, dry_run=False, action="执行任务")

    from src.api.routers.schedules import tick_once
    asyncio.run(tick_once())
    first = jobs.list_jobs(kind="schedule.run", is_admin=True)
    assert len(first) == 1
    assert first[0]["payload"]["dry_run"] is True

    # 模拟另一个副本在同一时间槽也扫到（回拨 next_run），不应产生第二个 job
    s = ps.get("schedules", "S_due")
    s["next_run"] = due.isoformat()
    ps.put("schedules", "S_due", s)
    asyncio.run(tick_once())
    assert len(jobs.list_jobs(kind="schedule.run", is_admin=True)) == 1
