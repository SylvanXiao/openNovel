# -*- coding: utf-8 -*-
"""工作流状态 DB 存储层（JSON → DB 阶段一：消除 L3 丢失更新）。

核心保证：
    每个「读最新状态 → 应用变更 → 写回」由 version 乐观锁包裹成一次原子操作。
    两个 worker 同时修改同一 state_key 时，后写者会因 version 不匹配而重试，
    在最新状态上重放自己的变更，因此 phase_history 等增量不会丢失。

方言兼容：
    SQLite / PostgreSQL 都只依赖 `UPDATE ... WHERE version = ?` 的单语句原子性，
    不需要显式长事务，也不引入新的连接管理。SQL 全部经 src.core.db 统一层。

降级：
    DB 不可用时 mutate() 返回 None，由调用方降级到「整段跨进程文件锁」路径，
    保证创作主流程不被存储故障阻断（见 docs/STORAGE_MIGRATION.md 迁移红线）。

回滚开关：
    OPENNOVEL_WORKFLOW_STATE_DB=0 关闭 DB 读源，退回纯文件模式。
"""
from __future__ import annotations

import copy
import json
import logging
import os
import random
import threading
import time
from datetime import datetime
from typing import Any, Callable, Dict, Optional, Tuple

from . import db

logger = logging.getLogger(__name__)

TABLE = "workflow_states"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS workflow_states (
  state_key     TEXT PRIMARY KEY,
  current_phase TEXT NOT NULL,
  phase_locked  INTEGER NOT NULL DEFAULT 0,
  phase_history TEXT NOT NULL,
  user_confirmations TEXT NOT NULL,
  version       INTEGER NOT NULL DEFAULT 1,
  updated_at    TEXT NOT NULL
)
"""

_schema_lock = threading.Lock()
_schema_ready = False

# 乐观锁重试上限：多 worker 高并发下冲突概率随 worker 数上升，
# 配合随机抖动退避，50 次足以覆盖常规并发（2~8 worker × 数十次写）。
MAX_RETRIES = 80


def _is_retryable_db_error(exc: Exception) -> bool:
    """区分「锁竞争/事务冲突」（可重试）与「结构性故障」（放弃降级）。"""
    name = type(exc).__name__
    if name in ("OperationalError", "IntegrityError", "InternalError"):
        msg = str(exc).lower()
        return any(token in msg for token in (
            "locked", "busy", "conflict", "deadlock", "serializ",
            "database is locked", "could not serialize",
            "readonly", "read-only", "database schema is locked",
        ))
    return False


def is_enabled() -> bool:
    """DB 读源开关；默认开启，设为 0/false 可回滚到纯文件模式。"""
    return os.getenv("OPENNOVEL_WORKFLOW_STATE_DB", "1").strip().lower() not in (
        "0", "false", "no", "off",
    )


def empty_payload() -> Dict[str, Any]:
    """与文件版 INIT 状态对齐的序列化形态。"""
    return {
        "current_phase": "init",
        "phase_history": [],
        "phase_locked": False,
        "user_confirmations": {},
    }


def ensure_schema() -> None:
    global _schema_ready
    if _schema_ready:
        return
    with _schema_lock:
        if _schema_ready:
            return
        db.script(_SCHEMA)
        _schema_ready = True


def _now() -> str:
    return datetime.now().isoformat()


def _row_to_payload(row: Any) -> Dict[str, Any]:
    """(row 列序：state_key, current_phase, phase_locked, phase_history, ...)"""
    try:
        history = json.loads(row[3]) if row[3] else []
        confirms = json.loads(row[4]) if row[4] else {}
    except (TypeError, ValueError):
        # DB 里历史数据损坏：按空状态降级，交由上层重建
        return empty_payload()
    if not isinstance(history, list) or not isinstance(confirms, dict):
        return empty_payload()
    return {
        "current_phase": row[1],
        "phase_locked": bool(row[2]),
        "phase_history": history,
        "user_confirmations": confirms,
    }


def load(key: str) -> Optional[Tuple[Dict[str, Any], int]]:
    """读取 DB 状态，返回 (payload, version)；不存在或禁用时返回 None。"""
    if not is_enabled():
        return None
    try:
        ensure_schema()
        row = db.fetchone(
            f"SELECT state_key, current_phase, phase_locked, phase_history, "
            f"user_confirmations, version, updated_at FROM {TABLE} WHERE state_key = ?",
            (key,),
        )
        if row is None:
            return None
        return _row_to_payload(row), int(row[5])
    except Exception:
        logger.debug("工作流状态 DB 读取失败（key=%s）", key, exc_info=True)
        return None


def save_full(key: str, payload: Dict[str, Any], expected_version: int) -> bool:
    """乐观写。expected_version=0 表示行不存在（INSERT），否则按版本 UPDATE。

    返回 True 表示写入成功；False 表示版本冲突（别的 worker 抢先写入）。
    """
    if not is_enabled():
        return False
    try:
        ensure_schema()
        phase = str(payload.get("current_phase", "init"))
        locked = 1 if payload.get("phase_locked") else 0
        history = json.dumps(payload.get("phase_history", []), ensure_ascii=False)
        confirms = json.dumps(payload.get("user_confirmations", {}), ensure_ascii=False)
        ts = _now()

        if expected_version <= 0:
            cur = db.execute(
                f"INSERT INTO {TABLE} "
                f"(state_key, current_phase, phase_locked, phase_history, "
                f"user_confirmations, version, updated_at) "
                f"VALUES (?, ?, ?, ?, ?, 1, ?) "
                f"ON CONFLICT (state_key) DO NOTHING",
                (key, phase, locked, history, confirms, ts),
            )
        else:
            cur = db.execute(
                f"UPDATE {TABLE} SET current_phase = ?, phase_locked = ?, "
                f"phase_history = ?, user_confirmations = ?, "
                f"version = version + 1, updated_at = ? "
                f"WHERE state_key = ? AND version = ?",
                (phase, locked, history, confirms, ts, key, expected_version),
            )
        return getattr(cur, "rowcount", 0) == 1
    except Exception:
        logger.debug("工作流状态 DB 写入失败（key=%s）", key, exc_info=True)
        return False


def mutate(
    key: str,
    mutator: Callable[[Dict[str, Any]], Any],
    max_retries: int = MAX_RETRIES,
) -> Optional[Tuple[Dict[str, Any], int]]:
    """整段「读最新 → 改 → 写回」原子化，杜绝跨 worker 丢失更新。

    并发策略（优先级从高到低）：
      1. 写事务锁：SQLite 的 BEGIN IMMEDIATE / PG 的 SELECT ... FOR UPDATE
         让同一 key 的读-改-写在数据库层串行，冲突概率直接归零；
      2. version 列作为防御性二次校验（兼容只读事务/外部写入）；
      3. 万一仍冲突（如 PG 快照隔离下的序列化失败），带随机抖动重试。

    mutator 接收 payload 深拷贝并原地修改；若显式返回 dict，则以返回值作为新
    payload。重试时会重新读取最新状态再调用同一个 mutator，因此 mutator 只能
    捕获「本次要写入的值」，绝不能捕获上一次读到的旧状态。

    返回 (new_payload, new_version)；DB 不可用 / 重试耗尽返回 None（调用方降级）。
    """
    if not is_enabled():
        return None
    for attempt in range(max_retries):
        try:
            ensure_schema()
            with db.transaction() as conn:
                if db.dialect() == "postgres":
                    # 先锁目标行（不存在则无锁，靠 INSERT 版本初值保证）
                    conn.execute(
                        db._q(
                            f"SELECT version FROM {TABLE} WHERE state_key = ? FOR UPDATE"
                        ),
                        (key,),
                    ).fetchone()
                row = conn.execute(
                    db._q(
                        f"SELECT state_key, current_phase, phase_locked, phase_history, "
                        f"user_confirmations, version, updated_at FROM {TABLE} WHERE state_key = ?"
                    ),
                    (key,),
                ).fetchone()
                if row is None:
                    payload, version = empty_payload(), 0
                else:
                    payload, version = _row_to_payload(row), int(row[5])

                candidate = copy.deepcopy(payload)
                result = mutator(candidate)
                if result is not None and isinstance(result, dict):
                    candidate = result

                phase = str(candidate.get("current_phase", "init"))
                locked = 1 if candidate.get("phase_locked") else 0
                history = json.dumps(candidate.get("phase_history", []), ensure_ascii=False)
                confirms = json.dumps(candidate.get("user_confirmations", {}), ensure_ascii=False)
                ts = _now()

                if version == 0:
                    cur = conn.execute(
                        db._q(
                            f"INSERT INTO {TABLE} "
                            f"(state_key, current_phase, phase_locked, phase_history, "
                            f"user_confirmations, version, updated_at) VALUES (?, ?, ?, ?, ?, 1, ?) "
                            f"ON CONFLICT (state_key) DO NOTHING"
                        ),
                        (key, phase, locked, history, confirms, ts),
                    )
                else:
                    cur = conn.execute(
                        db._q(
                            f"UPDATE {TABLE} SET current_phase = ?, phase_locked = ?, "
                            f"phase_history = ?, user_confirmations = ?, "
                            f"version = version + 1, updated_at = ? "
                            f"WHERE state_key = ? AND version = ?"
                        ),
                        (phase, locked, history, confirms, ts, key, version),
                    )
                if getattr(cur, "rowcount", 0) == 1:
                    return candidate, version + 1
                # rowcount=0：极端竞态（如外部连接在锁外改了行），退避重试
        except Exception as exc:
            # 锁竞争 / 事务冲突属于可重试的暂时性失败；其他异常（如 schema
            # 损坏、驱动缺失）才降级放弃，避免把局部故障放大成业务阻断。
            retryable = _is_retryable_db_error(exc)
            logger.debug(
                "工作流状态读改写失败（key=%s, attempt=%d, retryable=%s）",
                key, attempt, retryable, exc_info=True,
            )
            if not retryable:
                logger.warning(
                    "工作流状态读改写不可重试退出（key=%s）：%s: %s",
                    key, type(exc).__name__, exc,
                )
                return None
        time.sleep(min(0.002 * (attempt + 1), 0.03) * (0.5 + random.random()))
    logger.warning("工作流状态乐观锁重试耗尽（key=%s）", key)
    return None


def delete(key: str) -> None:
    """项目永久删除时清理 DB 状态行；失败只告警，不阻断删除。"""
    if not is_enabled():
        return
    try:
        ensure_schema()
        db.execute(f"DELETE FROM {TABLE} WHERE state_key = ?", (key,))
    except Exception:
        logger.debug("删除工作流状态 DB 行失败（key=%s）", key, exc_info=True)
