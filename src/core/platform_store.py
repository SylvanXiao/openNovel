# -*- coding: utf-8 -*-
"""
OpenNovel 平台模块 SQLite 存储层（v1.11）

为 任务中心 / 能力注册 / 发布与市场 / 对话控制 / 定时任务 提供统一持久化：
- 通用 KV 表 platform_kv(namespace, key, value_json, updated_at)，主键 (namespace, key)
- WAL + busy_timeout + threading.local 每线程连接，模式对齐 src/core/user_store.py
- 序列化统一走 json；值类型任意 JSON 可序列化对象
- 不感知业务结构：各 router 自行负责对象 ↔ JSON 映射（当前直接存 pydantic model_dump / dict）
"""
import json
import os
import sqlite3
import threading
from typing import Any, Dict, List, Optional

from src.core.user_store import _DATA_DIR, DB_PATH

_SCHEMA = """
CREATE TABLE IF NOT EXISTS platform_kv (
    namespace TEXT NOT NULL,
    key TEXT NOT NULL,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (namespace, key)
);
"""

_local = threading.local()
_lock = threading.RLock()


def _connect() -> sqlite3.Connection:
    conn = getattr(_local, "conn", None)
    if conn is None:
        os.makedirs(_DATA_DIR, exist_ok=True)
        conn = sqlite3.connect(DB_PATH, timeout=15)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=15000")
        conn.execute(_SCHEMA)
        _local.conn = conn
    return conn


def _now() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()


def get(namespace: str, key: str, default: Any = None) -> Any:
    with _lock:
        row = _connect().execute(
            "SELECT value FROM platform_kv WHERE namespace=? AND key=?",
            (namespace, key)).fetchone()
    if not row:
        return default
    try:
        return json.loads(row[0])
    except (json.JSONDecodeError, TypeError):
        return default


def put(namespace: str, key: str, value: Any) -> None:
    with _lock:
        conn = _connect()
        conn.execute(
            "INSERT INTO platform_kv (namespace, key, value, updated_at) VALUES (?,?,?,?) "
            "ON CONFLICT(namespace, key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
            (namespace, key, json.dumps(value, ensure_ascii=False), _now()))
        conn.commit()


def delete(namespace: str, key: str) -> None:
    with _lock:
        conn = _connect()
        conn.execute("DELETE FROM platform_kv WHERE namespace=? AND key=?", (namespace, key))
        conn.commit()


def replace_value(namespace: str, key: str, value: Any) -> None:
    """只改 value，不动 updated_at。

    维护性写入（清理孤儿回指、修正脏字段）不该刷新时间戳：否则按 updated_at
    排序的列表会把被维护的记录顶到最前面，看起来像"刚被改过"的业务变更。
    """
    with _lock:
        conn = _connect()
        conn.execute(
            "UPDATE platform_kv SET value=? WHERE namespace=? AND key=?",
            (json.dumps(value, ensure_ascii=False), namespace, key))
        conn.commit()


def list_all(namespace: str) -> Dict[str, Any]:
    with _lock:
        rows = _connect().execute(
            "SELECT key, value FROM platform_kv WHERE namespace=? ORDER BY updated_at DESC",
            (namespace,)).fetchall()
    out: Dict[str, Any] = {}
    for k, v in rows:
        try:
            out[k] = json.loads(v)
        except (json.JSONDecodeError, TypeError):
            continue
    return out


def clear(namespace: str) -> None:
    with _lock:
        conn = _connect()
        conn.execute("DELETE FROM platform_kv WHERE namespace=?", (namespace,))
        conn.commit()
