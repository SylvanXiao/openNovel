# -*- coding: utf-8 -*-
"""
OpenNovel 平台模块存储层（v1.12）

为 任务中心 / 能力注册 / 发布与市场 / 对话控制 / 定时任务 提供统一持久化：
- 通用 KV 表 platform_kv(namespace, key, value_json, updated_at)，主键 (namespace, key)
- 走 src.core.db（SQLite 默认 / PostgreSQL 通过 OPENNOVEL_DB_URL 切换），方言差异由 db 层处理
- 序列化统一走 json；值类型任意 JSON 可序列化对象
- 不感知业务结构：各 router 自行负责对象 ↔ JSON 映射（当前直接存 pydantic model_dump / dict）
"""
import json
from typing import Any, Dict

from src.core import db

_SCHEMA = """
CREATE TABLE IF NOT EXISTS platform_kv (
    namespace TEXT NOT NULL,
    key TEXT NOT NULL,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (namespace, key)
);
"""

_schema_ready = False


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
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()


def get(namespace: str, key: str, default: Any = None) -> Any:
    _ensure()
    row = db.fetchone(
        "SELECT value FROM platform_kv WHERE namespace=? AND key=?",
        (namespace, key))
    if not row:
        return default
    try:
        return json.loads(row[0])
    except (json.JSONDecodeError, TypeError):
        return default


def put(namespace: str, key: str, value: Any) -> None:
    _ensure()
    db.upsert(
        "platform_kv",
        ["namespace", "key", "value", "updated_at"],
        (namespace, key, json.dumps(value, ensure_ascii=False), _now()),
        conflict_columns=["namespace", "key"],
        update_columns=["value", "updated_at"],
    )


def delete(namespace: str, key: str) -> None:
    _ensure()
    db.execute("DELETE FROM platform_kv WHERE namespace=? AND key=?", (namespace, key))


def replace_value(namespace: str, key: str, value: Any) -> None:
    """只改 value，不动 updated_at。

    维护性写入（清理孤儿回指、修正脏字段）不该刷新时间戳：否则按 updated_at
    排序的列表会把被维护的记录顶到最前面，看起来像"刚被改过"的业务变更。
    """
    _ensure()
    db.execute(
        "UPDATE platform_kv SET value=? WHERE namespace=? AND key=?",
        (json.dumps(value, ensure_ascii=False), namespace, key))


def list_all(namespace: str) -> Dict[str, Any]:
    _ensure()
    rows = db.fetchall(
        "SELECT key, value FROM platform_kv WHERE namespace=? ORDER BY updated_at DESC",
        (namespace,))
    out: Dict[str, Any] = {}
    for k, v in rows:
        try:
            out[k] = json.loads(v)
        except (json.JSONDecodeError, TypeError):
            continue
    return out


def clear(namespace: str) -> None:
    _ensure()
    db.execute("DELETE FROM platform_kv WHERE namespace=?", (namespace,))
