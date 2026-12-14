# -*- coding: utf-8 -*-
"""
统一数据库访问层（SQLite / PostgreSQL 双后端）

设计目标：
- 默认行为完全不变：不设 OPENNOVEL_DB_URL 时仍走 data/opennovel.db（SQLite + WAL + 每线程连接）
- 设置 OPENNOVEL_DB_URL（postgresql://...）后切换到 PostgreSQL，供容器化/单机自托管部署
- 业务代码只写一套 SQL（占位符统一用 ?），方言差异由本层处理：
  * 占位符 ? → %s
  * INSERT OR IGNORE → INSERT ... ON CONFLICT DO NOTHING
  * INSERT OR REPLACE → INSERT ... ON CONFLICT (...) DO UPDATE SET ...
  * PRAGMA table_info → information_schema.columns
- PostgreSQL 驱动为可选依赖（requirements 已列 psycopg[binary]）；未安装且未配置 URL 时不影响 SQLite 运行

环境变量：
- OPENNOVEL_DB_URL     例如 postgresql://opennovel:secret@db:5432/opennovel
- OPENNOVEL_DB_HOST    未设 URL 时按分项拼 URL（容器部署推荐，避免整条 URL 进 environment）
- OPENNOVEL_DB_PORT    默认 5432
- OPENNOVEL_DB_NAME    默认 opennovel
- OPENNOVEL_DB_USER    默认 opennovel
- OPENNOVEL_DB_PASSWORD_FILE  Docker secret 文件；也可用 OPENNOVEL_DB_PASSWORD
- OPENNOVEL_DB         可写 sqlite / postgres（仅用于显式声明，缺省按 URL 推断）
- OPENNOVEL_SQLITE_PATH 覆盖 SQLite 文件路径（默认 <DATA_DIR>/opennovel.db）
"""
from __future__ import annotations

import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, List, Optional, Sequence
from urllib.parse import quote

from src.config import DATA_DIR as _CONFIG_DATA_DIR

_DATA_DIR = str(_CONFIG_DATA_DIR)
_DEFAULT_SQLITE_PATH = os.path.join(_DATA_DIR, "opennovel.db")

_local = threading.local()
_lock = threading.RLock()


class DatabaseError(RuntimeError):
    """数据库不可用（连接失败、驱动缺失、方言不支持等）"""


def _read_secret(path: str) -> str:
    p = Path(path)
    if not p.is_file():
        raise DatabaseError(f"数据库密码文件不存在：{path}")
    return p.read_text(encoding="utf-8-sig").strip()


def db_url() -> str:
    """优先用完整 URL；否则用分项配置拼 PostgreSQL URL。

    分项模式让 Docker secrets 只提供密码文件，容器 environment 里不再出现
    带密码的 OPENNOVEL_DB_URL。
    """
    url = (os.getenv("OPENNOVEL_DB_URL") or "").strip()
    if url:
        return url

    host = (os.getenv("OPENNOVEL_DB_HOST") or "").strip()
    if not host:
        return ""

    user = (os.getenv("OPENNOVEL_DB_USER") or "opennovel").strip()
    password = (os.getenv("OPENNOVEL_DB_PASSWORD") or "").strip()
    password_file = (os.getenv("OPENNOVEL_DB_PASSWORD_FILE") or "").strip()
    if not password and password_file:
        password = _read_secret(password_file)
    if not password:
        raise DatabaseError("OPENNOVEL_DB_HOST 已设置，但缺少 OPENNOVEL_DB_PASSWORD 或 OPENNOVEL_DB_PASSWORD_FILE")

    port = (os.getenv("OPENNOVEL_DB_PORT") or "5432").strip()
    name = (os.getenv("OPENNOVEL_DB_NAME") or "opennovel").strip()
    return (
        f"postgresql://{quote(user, safe='')}:{quote(password, safe='')}"
        f"@{host}:{port}/{quote(name, safe='')}"
    )


def dialect() -> str:
    """当前方言：postgres / sqlite"""
    url = db_url()
    if url:
        if not url.startswith(("postgres://", "postgresql://")):
            raise DatabaseError(f"不支持的 OPENNOVEL_DB_URL：{url.split('@')[-1]}")
        return "postgres"
    forced = (os.getenv("OPENNOVEL_DB") or "").strip().lower()
    if forced in ("postgres", "postgresql"):
        raise DatabaseError("OPENNOVEL_DB=postgres 但未设置 OPENNOVEL_DB_URL 或 OPENNOVEL_DB_HOST")
    return "sqlite"


def sqlite_path() -> str:
    return os.getenv("OPENNOVEL_SQLITE_PATH") or _DEFAULT_SQLITE_PATH


# 兼容旧引用：user_store.DB_PATH / platform_store 从 user_store 导入 DB_PATH
def current_db_path() -> str:
    return sqlite_path()


def _pg_driver():
    try:
        import psycopg  # type: ignore
        return psycopg
    except ImportError as exc:  # pragma: no cover - 仅在 PG 部署且未装驱动时触发
        raise DatabaseError(
            "已配置 PostgreSQL，但缺少驱动：pip install 'psycopg[binary]>=3.1'"
        ) from exc


def connect() -> Any:
    """获取当前线程连接（SQLite: sqlite3.Connection / PG: psycopg.Connection）"""
    conn = getattr(_local, "conn", None)
    if conn is not None and not _is_alive(conn):
        _close_quietly(conn)
        conn = None
    if conn is None:
        conn = _connect_sqlite() if dialect() == "sqlite" else _connect_postgres()
        _local.conn = conn
    return conn


def _is_alive(conn: Any) -> bool:
    try:
        if dialect() == "postgres":
            return not conn.closed and not getattr(conn, "broken", False)
        return True
    except Exception:
        return False


def _drop_after_failure() -> None:
    """连接出错后丢弃本线程连接：下次调用重新建连。

    PG 重启/网络闪断后，旧 socket 可能既不 closed 也不 broken，只有真正执行 SQL
    才报错。这里主动丢弃，保证「依赖恢复后下一次请求可用」，而不是要重启整个进程。
    """
    if dialect() == "postgres":
        close()


def _close_quietly(conn: Any) -> None:
    try:
        conn.close()
    except Exception:
        pass


def close() -> None:
    """关闭当前线程连接（脚本退出、切换库时使用）"""
    conn = getattr(_local, "conn", None)
    if conn is not None:
        _close_quietly(conn)
        _local.conn = None


def _connect_sqlite() -> sqlite3.Connection:
    path = sqlite_path()
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    conn = sqlite3.connect(path, timeout=15)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=15000")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _connect_postgres() -> Any:
    psycopg = _pg_driver()
    try:
        return psycopg.connect(db_url(), connect_timeout=10)
    except Exception as exc:
        raise DatabaseError(f"PostgreSQL 连接失败：{exc}") from exc


def _q(sql: str) -> str:
    """占位符转换：本层对外统一使用 ?，PG 驱动要求 %s"""
    if dialect() == "postgres":
        return sql.replace("?", "%s")
    return sql


def execute(sql: str, params: Sequence[Any] = (), commit: bool = True) -> Any:
    """执行写语句，返回游标（rowcount 可用）"""
    with _lock:
        try:
            conn = connect()
            cur = conn.execute(_q(sql), tuple(params))
            if commit:
                conn.commit()
            return cur
        except Exception:
            _drop_after_failure()
            raise


def execute_returning(sql: str, params: Sequence[Any] = ()) -> Optional[Any]:
    """执行带 RETURNING 的写语句，先取回结果再提交。

    SQLite 在 RETURNING 游标未取完时 commit 会报
    "cannot commit transaction - SQL statements in progress"。
    """
    with _lock:
        try:
            conn = connect()
            cur = conn.execute(_q(sql), tuple(params))
            row = cur.fetchone()
            conn.commit()
            return row
        except Exception:
            _drop_after_failure()
            raise


def fetchone(sql: str, params: Sequence[Any] = ()) -> Optional[Any]:
    with _lock:
        try:
            return connect().execute(_q(sql), tuple(params)).fetchone()
        except Exception:
            _drop_after_failure()
            raise


def fetchall(sql: str, params: Sequence[Any] = ()) -> List[Any]:
    with _lock:
        try:
            return connect().execute(_q(sql), tuple(params)).fetchall()
        except Exception:
            _drop_after_failure()
            raise


def script(sql: str) -> None:
    """执行多语句建表脚本（SQLite 原生 executescript；PG 逐条执行）"""
    with _lock:
        conn = connect()
        if dialect() == "sqlite":
            conn.executescript(sql)
            conn.commit()
            return
        for stmt in _split_statements(sql):
            conn.execute(stmt)
        conn.commit()


def _split_statements(sql: str) -> List[str]:
    out: List[str] = []
    buf: List[str] = []
    for line in sql.splitlines():
        stripped = line.strip()
        if stripped.startswith("--"):
            continue
        buf.append(line)
        if stripped.endswith(";"):
            stmt = "\n".join(buf).strip()
            if stmt:
                out.append(stmt)
            buf = []
    tail = "\n".join(buf).strip()
    if tail:
        out.append(tail)
    return out


def table_columns(table: str) -> List[str]:
    if dialect() == "sqlite":
        rows = fetchall(f"PRAGMA table_info({table})")
        return [r[1] for r in rows]
    rows = fetchall(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = current_schema() AND table_name = ?",
        (table,),
    )
    return [r[0] for r in rows]


def column_type(table: str, column: str) -> str:
    """返回列类型（大写）；表/列不存在返回空串"""
    if dialect() == "sqlite":
        for r in fetchall(f"PRAGMA table_info({table})"):
            if r[1] == column:
                return str(r[2] or "").upper()
        return ""
    row = fetchone(
        "SELECT data_type FROM information_schema.columns "
        "WHERE table_schema = current_schema() AND table_name = ? AND column_name = ?",
        (table, column),
    )
    return str(row[0]).upper() if row else ""


def insert_ignore(table: str, columns: Sequence[str], values: Sequence[Any],
                  conflict_columns: Optional[Sequence[str]] = None,
                  commit: bool = True) -> Any:
    """插入，主键冲突时跳过（不用 INSERT OR IGNORE，两种方言通用）"""
    cols = ", ".join(columns)
    marks = ", ".join("?" for _ in columns)
    target = f" ({', '.join(conflict_columns)})" if conflict_columns else ""
    sql = f"INSERT INTO {table} ({cols}) VALUES ({marks}) ON CONFLICT{target} DO NOTHING"
    return execute(sql, values, commit=commit)


def upsert(table: str, columns: Sequence[str], values: Sequence[Any],
           conflict_columns: Sequence[str],
           update_columns: Optional[Sequence[str]] = None,
           commit: bool = True) -> Any:
    """插入或更新指定列（两种方言通用）"""
    cols = ", ".join(columns)
    marks = ", ".join("?" for _ in columns)
    updates = [c for c in (update_columns or columns) if c not in conflict_columns]
    set_clause = ", ".join(f"{c}=excluded.{c}" for c in updates)
    do_update = f"DO UPDATE SET {set_clause}" if set_clause else "DO NOTHING"
    sql = (
        f"INSERT INTO {table} ({cols}) VALUES ({marks}) "
        f"ON CONFLICT ({', '.join(conflict_columns)}) {do_update}"
    )
    return execute(sql, values, commit=commit)


class transaction:
    """写事务（上下文管理器），用于「读-改-写」整段原子化。

    SQLite 用 BEGIN IMMEDIATE 在事务开始就拿到 RESERVED 写锁，多个 worker
    的写事务在此串行排队，从根上杜绝「两连接读同一版本 → 后写覆盖」；
    PostgreSQL 用普通 BEGIN，配合调用方 SELECT ... FOR UPDATE 锁目标行。

    仅供 workflow_state_store 等整段隔离场景使用，同一线程内不可嵌套；
    普通 execute()/fetchone() 不受影响。
    """

    def __init__(self):
        self.conn = None
        self.started = False

    def __enter__(self):
        self.conn = connect()
        try:
            if dialect() == "sqlite":
                self.conn.execute("BEGIN IMMEDIATE")
            else:
                self.conn.execute("BEGIN")
        except Exception:
            # BEGIN 失败（如锁竞争）时连接可能处于不确定状态，丢弃以便重试重建
            _close_quietly(self.conn)
            if getattr(_local, "conn", None) is self.conn:
                _local.conn = None
            self.conn = None
            raise
        self.started = True
        return self.conn

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.conn is None:
            return False
        try:
            if self.started:
                if exc_type is None:
                    self.conn.commit()
                else:
                    self.conn.rollback()
        finally:
            if exc_type is not None and self.started:
                _drop_after_failure()
        return False


def healthcheck() -> dict:
    """就绪检查用：真实读写一次，返回结构化结果（异常抛出由调用方处理）

    写入后立即清空探测表，避免每次探活都堆积行（/ready 可能被每 30 秒调用一次）。
    失败时丢弃连接，依赖恢复后的下一次探活即可重新连上。
    """
    start = time.perf_counter()
    try:
        conn = connect()
        ts = str(time.time())
        if dialect() == "sqlite":
            conn.execute("SELECT 1").fetchone()
            conn.execute(
                "CREATE TABLE IF NOT EXISTS _health_probe (id INTEGER PRIMARY KEY, ts TEXT)"
            )
            conn.execute("INSERT INTO _health_probe (ts) VALUES (?)", (ts,))
            conn.execute("DELETE FROM _health_probe")
            conn.commit()
        else:
            conn.execute("SELECT 1").fetchone()
            conn.execute(
                "CREATE TABLE IF NOT EXISTS _health_probe (id BIGSERIAL PRIMARY KEY, ts TEXT)"
            )
            conn.execute("INSERT INTO _health_probe (ts) VALUES (%s)", (ts,))
            conn.execute("DELETE FROM _health_probe")
            conn.commit()
    except Exception:
        _drop_after_failure()
        raise
    return {
        "dialect": dialect(),
        "latency_ms": round((time.perf_counter() - start) * 1000, 1),
    }


def describe() -> dict:
    """不暴露口令的连接描述（日志、/ready 展示用）"""
    if dialect() == "sqlite":
        return {"dialect": "sqlite", "path": sqlite_path()}
    url = db_url()
    safe = url.split("@", 1)[-1] if "@" in url else url
    return {"dialect": "postgres", "target": safe}
