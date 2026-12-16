# -*- coding: utf-8 -*-
"""跨副本共享的接口限流。

计数落在数据库的 rate_limit_buckets 表，用一条原子 upsert 完成
「窗口切换 + 计数 + 返回当前值」。两个 backend 副本连同一数据库时，
同一用户/同一 IP 的额度不会被各自放大。

默认关闭；Compose 生产环境通过 OPENNOVEL_RATE_LIMIT_ENABLED=1 打开。
"""
from __future__ import annotations

import os
import time
from typing import Any, Dict

from src.core import db

_SCHEMA = """
CREATE TABLE IF NOT EXISTS rate_limit_buckets (
    bucket_key TEXT PRIMARY KEY,
    window_start BIGINT NOT NULL,
    count INTEGER NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_rate_limit_window ON rate_limit_buckets (window_start);
"""

_schema_ready = False


def init_db() -> None:
    global _schema_ready
    if _schema_ready:
        return
    db.script(_SCHEMA)
    _schema_ready = True


def enabled() -> bool:
    return (os.getenv("OPENNOVEL_RATE_LIMIT_ENABLED", "0") or "").strip().lower() in (
        "1", "true", "yes", "on"
    )


def limit_per_minute() -> int:
    try:
        return max(1, int((os.getenv("OPENNOVEL_RATE_LIMIT_PER_MINUTE") or "120").strip()))
    except ValueError:
        return 120


def auth_limit_per_minute() -> int:
    """登录/注册/令牌刷新专用额度，默认 10/min，远低于全局 120/min。

    防暴力破解：全局额度按「已认证用户」或匿名 IP 共享，登录接口在认证之前，
    若沿用全局额度，攻击者可用 120 次/分钟反复试密码。这里用独立命名空间 +
    更严额度，且强制按 IP 计数（登录时还没有用户身份）。
    """
    try:
        return max(1, int((os.getenv("OPENNOVEL_AUTH_RATE_LIMIT_PER_MINUTE") or "10").strip()))
    except ValueError:
        return 10


def check(identity: str, *, limit: int, window_seconds: int = 60,
          now: int | None = None, namespace: str = "global") -> Dict[str, Any]:
    """消费一次额度；返回 allowed、remaining、retry_after。

    namespace 用于隔离不同用途的计数桶：全局接口用 ``global``，
    登录/注册用 ``auth``，避免一类请求挤占另一类的额度。
    """
    if not _schema_ready:
        init_db()
    now = int(now if now is not None else time.time())
    window_start = now - (now % max(1, window_seconds))
    key = f"ns:{namespace}:{identity}:{window_seconds}"
    updated_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now))
    cur = db.execute_returning(
        "INSERT INTO rate_limit_buckets (bucket_key, window_start, count, updated_at) "
        "VALUES (?, ?, 1, ?) "
        "ON CONFLICT (bucket_key) DO UPDATE SET "
        "count = CASE WHEN rate_limit_buckets.window_start = excluded.window_start "
        "THEN rate_limit_buckets.count + 1 ELSE 1 END, "
        "window_start = excluded.window_start, updated_at = excluded.updated_at "
        "RETURNING count, window_start",
        (key, window_start, updated_at),
    )
    count = int(cur[0]) if cur else 1
    remaining = max(0, int(limit) - count)
    retry_after = max(1, window_start + window_seconds - now)
    return {
        "allowed": count <= int(limit),
        "count": count,
        "limit": int(limit),
        "remaining": remaining,
        "retry_after": retry_after,
    }


def prune(older_than_seconds: int = 3600, now: int | None = None) -> int:
    """清理过期窗口，避免单表无限增长；返回删除行数。"""
    if not _schema_ready:
        init_db()
    now = int(now if now is not None else time.time())
    cur = db.execute(
        "DELETE FROM rate_limit_buckets WHERE window_start < ?",
        (now - max(60, older_than_seconds),),
    )
    return int(getattr(cur, "rowcount", 0) or 0)


def identity_from_request(request) -> str:
    """优先用户维度；匿名请求按代理头或直连 IP。

    代理头仅在 OPENNOVEL_TRUST_PROXY=1 时采信，避免客户端伪造 X-Forwarded-For
    绕过匿名限流。默认只认真实 TCP 对端。
    """
    user = getattr(request.state, "user", None)
    if user:
        uid = user.get("id") if isinstance(user, dict) else getattr(user, "id", None)
        if uid:
            return f"user:{uid}"
    if (os.getenv("OPENNOVEL_TRUST_PROXY", "0") or "").strip().lower() in ("1", "true", "yes"):
        forwarded = (request.headers.get("x-forwarded-for") or "").strip()
        if forwarded:
            return f"ip:{forwarded.split(',')[0].strip()}"
    client = getattr(request, "client", None)
    return f"ip:{client.host if client else 'unknown'}"
