# -*- coding: utf-8 -*-
"""
持久化任务队列（P0-3 任务队列 / P0-4 调度独立）

设计要点：
- 队列表落在同一个数据库（SQLite / PostgreSQL 均可），Web 进程只入队，worker 进程消费
- 状态机：queued → running → succeeded / failed / cancelled；失败按 attempts 上限重试
- 幂等：
  * idempotency_key 全局唯一，用于「同一调度同一时间槽只入队一次」（多副本安全）
  * active_key 全局唯一，仅在任务未收敛时存在；完成/失败后清空，用于「连点两次只执行一次」
- 租约：worker 认领时写 lease_until 并周期性续租；进程被强杀后，租约过期由 recover_stale()
  重新入队（未超过重试上限）或标记失败并写明原因
- 进度：progress 0-100 + progress_message，供前端轮询
"""
from __future__ import annotations

import json
import os
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

from src.core import db

NS = "job_queue"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS job_queue (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    status TEXT NOT NULL,
    payload TEXT NOT NULL,
    result TEXT,
    error TEXT,
    progress INTEGER NOT NULL DEFAULT 0,
    progress_message TEXT,
    attempts INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 3,
    timeout_sec INTEGER NOT NULL DEFAULT 900,
    priority INTEGER NOT NULL DEFAULT 0,
    owner_id TEXT,
    project_id TEXT,
    schedule_id TEXT,
    idempotency_key TEXT,
    active_key TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    available_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    lease_until TEXT,
    worker_id TEXT,
    recover_count INTEGER NOT NULL DEFAULT 0
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_job_queue_idem ON job_queue (idempotency_key);
CREATE UNIQUE INDEX IF NOT EXISTS ux_job_queue_active ON job_queue (active_key);
CREATE INDEX IF NOT EXISTS ix_job_queue_pick ON job_queue (status, available_at);
CREATE INDEX IF NOT EXISTS ix_job_queue_owner ON job_queue (owner_id, created_at);
"""

_schema_ready = False

STATUS_QUEUED = "queued"
STATUS_RUNNING = "running"
STATUS_SUCCEEDED = "succeeded"
STATUS_FAILED = "failed"
STATUS_CANCELLED = "cancelled"
TERMINAL = (STATUS_SUCCEEDED, STATUS_FAILED, STATUS_CANCELLED)


def init_db() -> None:
    global _schema_ready
    if _schema_ready:
        return
    db.script(_SCHEMA)
    _schema_ready = True


def _ensure() -> None:
    if not _schema_ready:
        init_db()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_ts(value: Any) -> Optional[datetime]:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _job_from_row(row: Sequence[Any]) -> Dict[str, Any]:
    job = {
        "id": row[0], "kind": row[1], "status": row[2],
        "payload": json.loads(row[3] or "{}"),
        "result": json.loads(row[4]) if row[4] else None,
        "error": row[5], "progress": int(row[6] or 0),
        "progress_message": row[7],
        "attempts": int(row[8] or 0), "max_attempts": int(row[9] or 0),
        "timeout_sec": int(row[10] or 0), "priority": int(row[11] or 0),
        "owner_id": row[12], "project_id": row[13], "schedule_id": row[14],
        "idempotency_key": row[15], "active_key": row[16],
        "created_at": row[17], "updated_at": row[18], "available_at": row[19],
        "started_at": row[20], "finished_at": row[21], "lease_until": row[22],
        "worker_id": row[23], "recover_count": int(row[24] or 0),
    }
    return job


_COLS = (
    "id", "kind", "status", "payload", "result", "error", "progress", "progress_message",
    "attempts", "max_attempts", "timeout_sec", "priority", "owner_id", "project_id",
    "schedule_id", "idempotency_key", "active_key", "created_at", "updated_at",
    "available_at", "started_at", "finished_at", "lease_until", "worker_id", "recover_count",
)
_SELECT = "SELECT " + ", ".join(_COLS) + " FROM job_queue"


def get(job_id: str) -> Optional[Dict[str, Any]]:
    _ensure()
    row = db.fetchone(_SELECT + " WHERE id=?", (job_id,))
    return _job_from_row(row) if row else None


def find_by_key(field: str, value: str) -> Optional[Dict[str, Any]]:
    if field not in ("idempotency_key", "active_key"):
        raise ValueError("unsupported key field")
    _ensure()
    row = db.fetchone(_SELECT + f" WHERE {field}=?", (value,))
    return _job_from_row(row) if row else None


def enqueue(kind: str, payload: Dict[str, Any], *,
            owner_id: Optional[str] = None,
            project_id: Optional[str] = None,
            schedule_id: Optional[str] = None,
            idempotency_key: Optional[str] = None,
            active_key: Optional[str] = None,
            max_attempts: int = 3,
            timeout_sec: int = 900,
            priority: int = 0,
            available_at: Optional[str] = None) -> Tuple[Dict[str, Any], bool]:
    """入队；返回 (job, created)。

    created=False 表示命中幂等（同 idempotency_key 或同 active_key 的未收敛任务），
    调用方应把已有任务原样返回，不再重复执行。
    """
    _ensure()
    if idempotency_key:
        existing = find_by_key("idempotency_key", idempotency_key)
        if existing:
            return existing, False
    if active_key:
        existing = find_by_key("active_key", active_key)
        if existing:
            return existing, False

    jid = f"J{uuid.uuid4().hex[:10]}"
    ts = now_iso()
    values = (
        jid, kind, STATUS_QUEUED, json.dumps(payload, ensure_ascii=False), None, None,
        0, None, 0, max(1, int(max_attempts)), max(1, int(timeout_sec)), int(priority),
        owner_id, project_id, schedule_id, idempotency_key, active_key,
        ts, ts, available_at or ts, None, None, None, None, 0,
    )
    try:
        db.execute(
            "INSERT INTO job_queue (" + ", ".join(_COLS) + ") VALUES ("
            + ", ".join("?" for _ in _COLS) + ")", values)
    except Exception:
        # 并发下唯一索引冲突：回读幂等键对应的任务
        if idempotency_key:
            existing = find_by_key("idempotency_key", idempotency_key)
            if existing:
                return existing, False
        if active_key:
            existing = find_by_key("active_key", active_key)
            if existing:
                return existing, False
        raise
    return get(jid), True  # type: ignore[return-value]


def claim(worker_id: str) -> Optional[Dict[str, Any]]:
    """原子认领一个到期任务；多个 worker 同时抢，只有一个 rowcount=1。"""
    _ensure()
    ts = now_iso()
    for _ in range(5):
        row = db.fetchone(
            "SELECT id FROM job_queue WHERE status=? AND available_at<=? "
            "ORDER BY priority DESC, available_at ASC, created_at ASC LIMIT 1",
            (STATUS_QUEUED, ts))
        if not row:
            return None
        jid = row[0]
        cur = db.execute(
            "UPDATE job_queue SET status=?, worker_id=?, attempts=attempts+1, "
            "started_at=COALESCE(started_at, ?), lease_until=?, updated_at=?, "
            "progress=CASE WHEN progress=0 THEN 5 ELSE progress END "
            "WHERE id=? AND status=?",
            (STATUS_RUNNING, worker_id, ts, lease_until(ts, 900), ts, jid, STATUS_QUEUED))
        if getattr(cur, "rowcount", 0) == 1:
            job = get(jid)
            if job:
                # 用任务自带的 timeout 重写租约（claim 时还不知道 timeout）
                new_lease = lease_until(ts, job["timeout_sec"] + 60)
                db.execute("UPDATE job_queue SET lease_until=? WHERE id=?",
                           (new_lease, jid))
                job["lease_until"] = new_lease
                return job
    return None


def lease_until(from_iso: str, seconds: int) -> str:
    base = _parse_ts(from_iso) or datetime.now(timezone.utc)
    return (base + timedelta(seconds=seconds)).isoformat()


def heartbeat(job_id: str, worker_id: str, seconds: int = 900) -> bool:
    _ensure()
    ts = now_iso()
    cur = db.execute(
        "UPDATE job_queue SET lease_until=?, updated_at=? "
        "WHERE id=? AND worker_id=? AND status=?",
        (lease_until(ts, seconds), ts, job_id, worker_id, STATUS_RUNNING))
    return getattr(cur, "rowcount", 0) == 1


def set_progress(job_id: str, progress: int, message: Optional[str] = None) -> None:
    _ensure()
    db.execute(
        "UPDATE job_queue SET progress=?, progress_message=?, updated_at=? WHERE id=?",
        (max(0, min(100, int(progress))), message, now_iso(), job_id))


def complete(job_id: str, result: Any) -> None:
    _ensure()
    ts = now_iso()
    db.execute(
        "UPDATE job_queue SET status=?, progress=100, progress_message=?, result=?, "
        "finished_at=?, active_key=NULL, lease_until=NULL, updated_at=? WHERE id=?",
        (STATUS_SUCCEEDED, "已完成", json.dumps(result, ensure_ascii=False, default=str),
         ts, ts, job_id))


def fail(job_id: str, error: str, *, retryable: bool = True) -> Dict[str, Any] | None:
    """失败：未到重试上限则回到 queued（指数退避），否则终态 failed 并清空 active_key。"""
    _ensure()
    job = get(job_id)
    if not job:
        return None
    ts = now_iso()
    attempts = int(job["attempts"])
    max_attempts = int(job["max_attempts"])
    if retryable and attempts < max_attempts:
        delay = min(600, 30 * (2 ** max(0, attempts - 1)))
        available = (datetime.now(timezone.utc) + timedelta(seconds=delay)).isoformat()
        db.execute(
            "UPDATE job_queue SET status=?, error=?, available_at=?, lease_until=NULL, "
            "worker_id=NULL, updated_at=? WHERE id=?",
            (STATUS_QUEUED, error, available, ts, job_id))
    else:
        db.execute(
            "UPDATE job_queue SET status=?, error=?, finished_at=?, active_key=NULL, "
            "lease_until=NULL, updated_at=? WHERE id=?",
            (STATUS_FAILED, error, ts, ts, job_id))
    return get(job_id)


def cancel(job_id: str) -> Dict[str, Any]:
    _ensure()
    job = get(job_id)
    if not job:
        raise KeyError("任务不存在")
    if job["status"] == STATUS_QUEUED:
        ts = now_iso()
        db.execute(
            "UPDATE job_queue SET status=?, error=?, finished_at=?, active_key=NULL, "
            "updated_at=? WHERE id=?",
            (STATUS_CANCELLED, "已取消", ts, ts, job_id))
        return get(job_id)  # type: ignore[return-value]
    raise RuntimeError(f"当前状态「{job['status']}」不能取消")


def recover_stale(limit: int = 20) -> List[str]:
    """回收租约过期的 running 任务（worker 被强杀 / 机器断电）。

    未超过重试上限 → 重新入队（保留 active_key，避免期间被重复触发）；
    超过 → failed，error 写明「worker 租约超时」，供任务中心展示。
    """
    _ensure()
    ts = now_iso()
    rows = db.fetchall(
        _SELECT + " WHERE status=? AND lease_until IS NOT NULL AND lease_until<=? "
        "ORDER BY lease_until ASC LIMIT ?",
        (STATUS_RUNNING, ts, int(limit)))
    recovered: List[str] = []
    for row in rows:
        job = _job_from_row(row)
        jid = job["id"]
        reason = (
            f"worker 租约超时（{job.get('worker_id') or 'unknown'}，"
            f"第 {job['attempts']}/{job['max_attempts']} 次尝试）"
        )
        if int(job["attempts"]) < int(job["max_attempts"]):
            db.execute(
                "UPDATE job_queue SET status=?, error=?, available_at=?, lease_until=NULL, "
                "worker_id=NULL, recover_count=recover_count+1, updated_at=? "
                "WHERE id=? AND status=?",
                (STATUS_QUEUED, reason, now_iso(), ts, jid, STATUS_RUNNING))
        else:
            db.execute(
                "UPDATE job_queue SET status=?, error=?, finished_at=?, active_key=NULL, "
                "lease_until=NULL, recover_count=recover_count+1, updated_at=? "
                "WHERE id=? AND status=?",
                (STATUS_FAILED, reason + "；已达重试上限，标记失败", ts, ts, jid, STATUS_RUNNING))
        recovered.append(jid)
    return recovered


def list_jobs(status: Optional[str] = None, kind: Optional[str] = None,
              owner_id: Optional[str] = None, is_admin: bool = False,
              limit: int = 50) -> List[Dict[str, Any]]:
    _ensure()
    sql = _SELECT
    cond: List[str] = []
    params: List[Any] = []
    if status:
        cond.append("status=?")
        params.append(status)
    if kind:
        cond.append("kind=?")
        params.append(kind)
    if not is_admin:
        cond.append("owner_id=?")
        params.append(owner_id)
    if cond:
        sql += " WHERE " + " AND ".join(cond)
    sql += " ORDER BY created_at DESC LIMIT ?"
    params.append(max(1, min(200, int(limit))))
    return [_job_from_row(r) for r in db.fetchall(sql, params)]


def stats(owner_id: Optional[str] = None, is_admin: bool = False) -> Dict[str, int]:
    _ensure()
    if is_admin:
        rows = db.fetchall("SELECT status, COUNT(*) FROM job_queue GROUP BY status")
    else:
        rows = db.fetchall(
            "SELECT status, COUNT(*) FROM job_queue WHERE owner_id=? GROUP BY status",
            (owner_id,))
    out = {s: 0 for s in (STATUS_QUEUED, STATUS_RUNNING, STATUS_SUCCEEDED,
                          STATUS_FAILED, STATUS_CANCELLED)}
    for status, count in rows:
        out[str(status)] = int(count)
    return out
