# -*- coding: utf-8 -*-
"""
模型网关（P0-6）：调用记账、按用户/项目限额、成本查询。

- 每次模型调用（含失败与降级尝试）落 model_usage_ledger
- 限额配置落 model_limits（scope=user/project/global）
- 默认不设限额（0=不限），避免改变现有行为；通过环境变量或管理接口开启
- 成本为估算：优先用凭证里的 pricing（每百万 token 美元），否则按 cost_tier 档位估算
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from src.core import db, usage_scope

_SCHEMA = """
CREATE TABLE IF NOT EXISTS model_usage_ledger (
    id TEXT PRIMARY KEY,
    user_id TEXT,
    project_id TEXT,
    provider TEXT,
    model TEXT,
    task_type TEXT,
    status TEXT NOT NULL,
    error TEXT,
    prompt_tokens BIGINT NOT NULL DEFAULT 0,
    completion_tokens BIGINT NOT NULL DEFAULT 0,
    total_tokens BIGINT NOT NULL DEFAULT 0,
    cost_usd DOUBLE PRECISION NOT NULL DEFAULT 0,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    fallback INTEGER NOT NULL DEFAULT 0,
    attempt INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_model_usage_user ON model_usage_ledger (user_id, created_at);
CREATE INDEX IF NOT EXISTS ix_model_usage_project ON model_usage_ledger (project_id, created_at);
CREATE TABLE IF NOT EXISTS model_limits (
    scope TEXT NOT NULL,
    scope_id TEXT NOT NULL,
    monthly_budget_usd DOUBLE PRECISION NOT NULL DEFAULT 0,
    daily_calls BIGINT NOT NULL DEFAULT 0,
    monthly_calls BIGINT NOT NULL DEFAULT 0,
    enabled INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (scope, scope_id)
);
"""

_schema_ready = False

# 每百万 token 的估算价（美元），按成本档位；仅用于记账，不替代供应商账单
_TIER_PRICING = {
    1: (0.10, 0.20),
    2: (0.30, 0.60),
    3: (0.80, 1.60),
    4: (1.50, 3.00),
    5: (2.50, 5.00),
    6: (4.00, 8.00),
    7: (6.00, 12.00),
    8: (10.00, 20.00),
    9: (15.00, 30.00),
    10: (20.00, 40.00),
}


class QuotaExceeded(RuntimeError):
    """模型额度不足（明确错误，不静默失败）"""

    code = "quota_exceeded"


def init_db() -> None:
    global _schema_ready
    if _schema_ready:
        return
    db.script(_SCHEMA)
    _schema_ready = True


def _ensure() -> None:
    if not _schema_ready:
        init_db()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _month_start() -> str:
    now = datetime.now(timezone.utc)
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat()


def _day_start() -> str:
    now = datetime.now(timezone.utc)
    return now.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()


def _env_limit(name: str, default: float = 0) -> float:
    try:
        return float(os.getenv(name, str(default)) or default)
    except ValueError:
        return default


def call_timeout_sec() -> float:
    """非流式单次调用超时（默认 120s）"""
    return max(1.0, _env_limit("OPENNOVEL_MODEL_TIMEOUT_SEC", 120))


def stream_timeout_sec() -> float:
    """流式总超时（默认 300s）"""
    return max(1.0, _env_limit("OPENNOVEL_MODEL_STREAM_TIMEOUT_SEC", 300))


def stream_read_timeout_sec() -> float:
    """流式读超时（默认 60s）"""
    return max(1.0, _env_limit("OPENNOVEL_MODEL_STREAM_READ_SEC", 60))


def max_same_model_retries() -> int:
    """同一模型瞬时错误重试次数（默认 3 次总尝试）"""
    return max(1, int(_env_limit("OPENNOVEL_MODEL_RETRIES", 3)))


def estimate_cost(prompt_tokens: int, completion_tokens: int, *,
                  input_per_1m: float = 0, output_per_1m: float = 0,
                  cost_tier: int = 5) -> float:
    if input_per_1m <= 0 and output_per_1m <= 0:
        input_per_1m, output_per_1m = _TIER_PRICING.get(int(cost_tier or 5), _TIER_PRICING[5])
    cost = (max(0, prompt_tokens) / 1_000_000.0) * input_per_1m
    cost += (max(0, completion_tokens) / 1_000_000.0) * output_per_1m
    return round(cost, 6)


def classify_error(error: str) -> str:
    low = (error or "").lower()
    if "429" in low or "rate limit" in low or "too many requests" in low or "限流" in low:
        return "rate_limited"
    if "timeout" in low or "超时" in low or "timed out" in low:
        return "timeout"
    return "failed"


def record_call(*, provider: str, model: str, task_type: str, status: str,
                error: str = "", prompt_tokens: int = 0, completion_tokens: int = 0,
                latency_ms: int = 0, fallback: bool = False, attempt: int = 1,
                cost_tier: int = 5, input_per_1m: float = 0, output_per_1m: float = 0,
                user_id: Optional[str] = None, project_id: Optional[str] = None,
                cost_usd: Optional[float] = None) -> Dict[str, Any]:
    _ensure()
    user_id = user_id if user_id is not None else usage_scope.current_user_id()
    project_id = project_id if project_id is not None else usage_scope.current_project_id()
    total = max(0, prompt_tokens) + max(0, completion_tokens)
    if cost_usd is None:
        cost_usd = estimate_cost(prompt_tokens, completion_tokens,
                                 input_per_1m=input_per_1m, output_per_1m=output_per_1m,
                                 cost_tier=cost_tier)
    row = (
        f"U{uuid.uuid4().hex[:12]}", user_id, project_id, provider, model, task_type,
        status, (error or "")[:500], max(0, prompt_tokens), max(0, completion_tokens),
        total, float(cost_usd or 0), int(latency_ms or 0), 1 if fallback else 0,
        int(attempt or 1), _now(),
    )
    db.execute(
        "INSERT INTO model_usage_ledger (id,user_id,project_id,provider,model,task_type,"
        "status,error,prompt_tokens,completion_tokens,total_tokens,cost_usd,latency_ms,"
        "fallback,attempt,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", row)
    return {
        "id": row[0], "cost_usd": row[11], "total_tokens": total,
        "user_id": user_id, "project_id": project_id,
    }


def get_limits(scope: str, scope_id: str) -> Optional[Dict[str, Any]]:
    _ensure()
    row = db.fetchone(
        "SELECT scope,scope_id,monthly_budget_usd,daily_calls,monthly_calls,enabled,updated_at "
        "FROM model_limits WHERE scope=? AND scope_id=?", (scope, scope_id))
    if not row:
        return None
    return {"scope": row[0], "scope_id": row[1], "monthly_budget_usd": float(row[2]),
            "daily_calls": int(row[3]), "monthly_calls": int(row[4]),
            "enabled": bool(row[5]), "updated_at": row[6]}


def set_limits(scope: str, scope_id: str, *, monthly_budget_usd: float = 0,
               daily_calls: int = 0, monthly_calls: int = 0, enabled: bool = True) -> Dict[str, Any]:
    _ensure()
    if scope not in ("user", "project", "global"):
        raise ValueError("scope 必须是 user / project / global")
    db.upsert(
        "model_limits",
        ["scope", "scope_id", "monthly_budget_usd", "daily_calls", "monthly_calls",
         "enabled", "updated_at"],
        (scope, str(scope_id), float(monthly_budget_usd or 0), int(daily_calls or 0),
         int(monthly_calls or 0), 1 if enabled else 0, _now()),
        conflict_columns=["scope", "scope_id"],
        update_columns=["monthly_budget_usd", "daily_calls", "monthly_calls",
                        "enabled", "updated_at"],
    )
    return get_limits(scope, str(scope_id))  # type: ignore[return-value]


def _usage_since(since: str, user_id: Optional[str], project_id: Optional[str],
                 only_success_cost: bool = False) -> Tuple[float, int]:
    _ensure()
    cond = ["created_at>=?"]
    params: List[Any] = [since]
    if user_id:
        cond.append("user_id=?")
        params.append(user_id)
    if project_id:
        cond.append("project_id=?")
        params.append(project_id)
    if only_success_cost:
        cond.append("status='success'")
    row = db.fetchone(
        "SELECT COALESCE(SUM(cost_usd),0), COUNT(*) FROM model_usage_ledger WHERE "
        + " AND ".join(cond), params)
    return float(row[0] or 0), int(row[1] or 0)


def _effective_limit(scope: str, scope_id: str) -> Optional[Dict[str, Any]]:
    row = get_limits(scope, scope_id)
    if row:
        return row if row.get("enabled") else None
    if scope == "user":
        budget = _env_limit("OPENNOVEL_DEFAULT_MONTHLY_BUDGET_USD", 0)
        daily = int(_env_limit("OPENNOVEL_DEFAULT_DAILY_CALLS", 0))
        monthly = int(_env_limit("OPENNOVEL_DEFAULT_MONTHLY_CALLS", 0))
    elif scope == "project":
        budget = _env_limit("OPENNOVEL_DEFAULT_PROJECT_MONTHLY_BUDGET_USD", 0)
        daily = int(_env_limit("OPENNOVEL_DEFAULT_PROJECT_DAILY_CALLS", 0))
        monthly = int(_env_limit("OPENNOVEL_DEFAULT_PROJECT_MONTHLY_CALLS", 0))
    else:
        budget = _env_limit("OPENNOVEL_GLOBAL_MONTHLY_BUDGET_USD", 0)
        daily = int(_env_limit("OPENNOVEL_GLOBAL_DAILY_CALLS", 0))
        monthly = int(_env_limit("OPENNOVEL_GLOBAL_MONTHLY_CALLS", 0))
    if budget <= 0 and daily <= 0 and monthly <= 0:
        return None
    return {"scope": scope, "scope_id": scope_id, "monthly_budget_usd": budget,
            "daily_calls": daily, "monthly_calls": monthly, "enabled": True}


def check_quota(user_id: Optional[str] = None, project_id: Optional[str] = None) -> None:
    """调用前检查额度；超限抛 QuotaExceeded（message 直接给用户看）。"""
    _ensure()
    user_id = user_id if user_id is not None else usage_scope.current_user_id()
    project_id = project_id if project_id is not None else usage_scope.current_project_id()
    checks = [("user", user_id), ("project", project_id), ("global", "global")]
    for scope, sid in checks:
        if scope == "user" and not sid:
            continue
        if scope == "project" and not sid:
            continue
        limit = _effective_limit(scope, str(sid))
        if not limit:
            continue
        target_user = user_id if scope in ("user", "global") else None
        target_project = project_id if scope == "project" else None
        month_cost, _ = _usage_since(_month_start(), target_user, target_project,
                                     only_success_cost=True)
        _, day_calls = _usage_since(_day_start(), target_user, target_project)
        _, month_calls = _usage_since(_month_start(), target_user, target_project)
        if limit["monthly_budget_usd"] > 0 and month_cost >= limit["monthly_budget_usd"]:
            raise QuotaExceeded(
                f"模型月度预算已用尽（{scope}:{sid}，已用 ${month_cost:.4f} / 上限 ${limit['monthly_budget_usd']:.4f}），"
                "请联系管理员调整额度")
        if limit["daily_calls"] > 0 and day_calls >= limit["daily_calls"]:
            raise QuotaExceeded(
                f"模型每日调用次数已用尽（{scope}:{sid}，{day_calls}/{limit['daily_calls']}），请明日再试或联系管理员")
        if limit["monthly_calls"] > 0 and month_calls >= limit["monthly_calls"]:
            raise QuotaExceeded(
                f"模型月度调用次数已用尽（{scope}:{sid}，{month_calls}/{limit['monthly_calls']}），请联系管理员")


def usage_summary(*, user_id: Optional[str] = None, project_id: Optional[str] = None,
                 since: Optional[str] = None, until: Optional[str] = None,
                 limit: int = 20) -> Dict[str, Any]:
    _ensure()
    since = since or _month_start()
    cond = ["created_at>=?"]
    params: List[Any] = [since]
    if until:
        cond.append("created_at<=?")
        params.append(until)
    if user_id:
        cond.append("user_id=?")
        params.append(user_id)
    if project_id:
        cond.append("project_id=?")
        params.append(project_id)
    where = " AND ".join(cond)

    row = db.fetchone(
        "SELECT COALESCE(SUM(cost_usd),0), COALESCE(SUM(total_tokens),0), COUNT(*), "
        "COALESCE(SUM(CASE WHEN status='success' THEN 1 ELSE 0 END),0) "
        "FROM model_usage_ledger WHERE " + where, params)
    by_model = db.fetchall(
        "SELECT model, provider, COUNT(*), COALESCE(SUM(total_tokens),0), "
        "COALESCE(SUM(cost_usd),0), "
        "COALESCE(SUM(CASE WHEN status='success' THEN 1 ELSE 0 END),0) "
        "FROM model_usage_ledger WHERE " + where +
        " GROUP BY model, provider ORDER BY SUM(cost_usd) DESC", params)
    recent = db.fetchall(
        "SELECT id,model,provider,task_type,status,total_tokens,cost_usd,latency_ms,"
        "fallback,created_at,error,user_id,project_id FROM model_usage_ledger WHERE " + where +
        " ORDER BY created_at DESC LIMIT ?", params + [max(1, min(100, int(limit)))])
    return {
        "since": since, "until": until,
        "total_cost_usd": round(float(row[0] or 0), 6),
        "total_tokens": int(row[1] or 0),
        "calls": int(row[2] or 0),
        "success_calls": int(row[3] or 0),
        "by_model": [
            {"model": r[0], "provider": r[1], "calls": int(r[2]),
             "tokens": int(r[3]), "cost_usd": round(float(r[4] or 0), 6),
             "success_calls": int(r[5])}
            for r in by_model
        ],
        "recent": [
            {"id": r[0], "model": r[1], "provider": r[2], "task_type": r[3],
             "status": r[4], "tokens": int(r[5]), "cost_usd": round(float(r[6] or 0), 6),
             "latency_ms": int(r[7]), "fallback": bool(r[8]), "created_at": r[9],
             "error": r[10], "user_id": r[11], "project_id": r[12]}
            for r in recent
        ],
    }
