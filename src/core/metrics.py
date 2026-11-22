# -*- coding: utf-8 -*-
"""Prometheus 文本指标（/metrics）。

不引入额外依赖，直接把进程内 HTTP 统计、数据库里的任务/模型账本、
备份状态渲染成 Prometheus exposition format。所有标签值都做转义，
避免模型名里的引号破坏抓取格式。
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict

from src.core import db


def _escape(value: Any) -> str:
    return str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def _line(name: str, value: Any, labels: Dict[str, Any] | None = None) -> str:
    if labels:
        body = ",".join(f'{k}="{_escape(v)}"' for k, v in labels.items())
        return f"{name}{{{body}}} {float(value)}"
    return f"{name} {float(value)}"


def _backup_status() -> Dict[str, Any]:
    explicit = (os.getenv("BACKUP_STATUS_FILE") or "").strip()
    if explicit:
        path = Path(explicit)
    else:
        backup_dir = (os.getenv("BACKUP_DIR") or "").strip() or os.path.join(
            os.path.expanduser("~"), ".opennovel", "backups"
        )
        path = Path(backup_dir) / "backup_status.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def render(http_stats: Dict[str, Any], uptime_seconds: int) -> str:
    lines = [
        "# HELP opennovel_up 进程是否存活",
        "# TYPE opennovel_up gauge",
        "opennovel_up 1",
        _line("opennovel_uptime_seconds", uptime_seconds),
        _line("opennovel_rate_limit_enabled", 1 if os.getenv("OPENNOVEL_RATE_LIMIT_ENABLED", "0").lower() in ("1", "true", "yes", "on") else 0),
    ]

    total = int(http_stats.get("total_requests") or 0)
    duration = float(http_stats.get("total_duration_ms") or 0.0)
    lines += [
        "# HELP opennovel_http_requests_total HTTP 请求总数",
        "# TYPE opennovel_http_requests_total counter",
        _line("opennovel_http_requests_total", total),
        _line("opennovel_http_request_duration_seconds_sum", duration / 1000.0),
        _line("opennovel_http_request_duration_seconds_count", total),
        _line("opennovel_http_errors_total", int(http_stats.get("total_errors") or 0)),
        _line("opennovel_http_slow_requests_total", int(http_stats.get("slow_requests") or 0)),
        _line("opennovel_rate_limited_total", int(http_stats.get("rate_limited") or 0)),
    ]
    for method, count in sorted((http_stats.get("by_method") or {}).items()):
        lines.append(_line("opennovel_http_requests_by_method_total", count, {"method": method}))
    for status, count in sorted((http_stats.get("by_status") or {}).items()):
        lines.append(_line("opennovel_http_responses_total", count, {"status": status}))

    # 数据库与任务队列
    try:
        db.fetchone("SELECT 1")
        lines.append(_line("opennovel_db_up", 1))
    except Exception:
        lines.append(_line("opennovel_db_up", 0))
    try:
        for status, count in db.fetchall("SELECT status, COUNT(*) FROM job_queue GROUP BY status"):
            lines.append(_line("opennovel_jobs", count, {"status": status}))
        failures = db.fetchone(
            "SELECT COUNT(*) FROM job_queue WHERE status='failed' AND finished_at>=?",
            ((datetime.now(timezone.utc).replace(microsecond=0) - timedelta(hours=24)).isoformat(),),
        )
        lines.append(_line("opennovel_job_failures_24h", int(failures[0] if failures else 0)))
        oldest = db.fetchone(
            "SELECT MIN(created_at) FROM job_queue WHERE status IN ('queued','running')"
        )
        if oldest and oldest[0]:
            try:
                dt = datetime.fromisoformat(str(oldest[0]).replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                age = max(0.0, (datetime.now(timezone.utc) - dt).total_seconds())
                lines.append(_line("opennovel_oldest_active_job_age_seconds", age))
            except Exception:
                pass
    except Exception:
        pass

    # 模型账本
    try:
        row = db.fetchone(
            "SELECT COALESCE(SUM(cost_usd),0), COALESCE(SUM(total_tokens),0), COUNT(*) "
            "FROM model_usage_ledger"
        )
        if row:
            lines.append(_line("opennovel_model_cost_usd_total", row[0]))
            lines.append(_line("opennovel_model_tokens_total", row[1]))
            lines.append(_line("opennovel_model_calls_total", row[2]))
        for status, count in db.fetchall(
            "SELECT status, COUNT(*) FROM model_usage_ledger GROUP BY status"
        ):
            lines.append(_line("opennovel_model_calls_by_status_total", count, {"status": status}))
        for model, cost in db.fetchall(
            "SELECT COALESCE(model,'unknown'), COALESCE(SUM(cost_usd),0) "
            "FROM model_usage_ledger GROUP BY model ORDER BY SUM(cost_usd) DESC"
        ):
            lines.append(_line("opennovel_model_cost_usd_by_model", cost, {"model": model}))
    except Exception:
        pass

    # 备份状态
    status = _backup_status()
    if status:
        lines.append(_line("opennovel_backup_ok", 1 if status.get("ok") else 0))
        ts = status.get("finished_at_epoch")
        if ts:
            lines.append(_line("opennovel_backup_last_success_timestamp_seconds", ts))
            lines.append(_line("opennovel_backup_age_seconds", max(0, int(time.time() - int(ts)))))
        if status.get("size_bytes") is not None:
            lines.append(_line("opennovel_backup_size_bytes", status.get("size_bytes") or 0))
        if status.get("files") is not None:
            lines.append(_line("opennovel_backup_files", status.get("files") or 0))
        if status.get("retained") is not None:
            lines.append(_line("opennovel_backup_retained", status.get("retained") or 0))
    return "\n".join(lines) + "\n"
