# -*- coding: utf-8 -*-
"""
OpenNovel 用户数据 SQLite 存储层

用户/Token/用户-项目映射 从 JSON 文件迁移到 SQLite（data/opennovel.db）：
- WAL 模式 + busy_timeout，降低百度同步盘对单文件 JSON 并发读写的损坏风险
- 每线程独立连接（threading.local）；用户与 token 以库为唯一权威，不再依赖进程内缓存
- 首次使用自动从旧 JSON 文件迁移（幂等），JSON 文件保留作为回退

表结构：
- users(id, username UNIQUE, password_hash, email, created_at, role)
- tokens(token PK, user_id, expires_at)
- user_projects(user_id, project_id, PK(user_id, project_id))
"""
import json
import os
import sqlite3
import threading
from typing import Optional

from src.core import storage

from src.config import DATA_DIR as _CONFIG_DATA_DIR

_DATA_DIR = str(_CONFIG_DATA_DIR)
os.makedirs(_DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(_DATA_DIR, "opennovel.db")

USERS_FILE = os.path.join(_DATA_DIR, "users.json")
TOKENS_FILE = os.path.join(_DATA_DIR, "tokens.json")
USER_PROJECTS_FILE = os.path.join(_DATA_DIR, "user_projects.json")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    email TEXT,
    created_at TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'user'
);
CREATE TABLE IF NOT EXISTS tokens (
    token TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    expires_at TEXT
);
CREATE TABLE IF NOT EXISTS user_projects (
    user_id TEXT NOT NULL,
    project_id TEXT NOT NULL,
    PRIMARY KEY (user_id, project_id)
);
"""

_local = threading.local()
_lock = threading.RLock()


def _connect() -> sqlite3.Connection:
    """获取当前线程的 SQLite 连接（WAL + busy_timeout）"""
    conn = getattr(_local, "conn", None)
    if conn is None:
        os.makedirs(_DATA_DIR, exist_ok=True)
        conn = sqlite3.connect(DB_PATH, timeout=15)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=15000")
        conn.execute("PRAGMA foreign_keys=ON")
        _local.conn = conn
    return conn


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, ddl: str) -> None:
    """表缺列时 ALTER TABLE 补列（结构升级，保留已有数据）"""
    cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def _ensure_users_schema(conn: sqlite3.Connection) -> None:
    """users 表结构升级：id 若为 INTEGER（历史遗留结构），备份为 users_legacy 后重建为 TEXT。

    JSON（data/users.json）是用户数据的权威源；历史遗留用户仅备份在 users_legacy，
    不导入新表，避免与 JSON 用户产生 username/id 冲突。
    """
    cols = conn.execute("PRAGMA table_info(users)").fetchall()
    id_type = [c[2] for c in cols if c[1] == "id"]
    if id_type and "INT" in (id_type[0] or "").upper():
        conn.execute("ALTER TABLE users RENAME TO users_legacy")
        conn.executescript(_SCHEMA)
        conn.commit()


def init_db() -> None:
    """建表 + 结构升级 + 幂等迁移旧 JSON 数据"""
    with _lock:
        conn = _connect()
        conn.executescript(_SCHEMA)
        # 结构升级：users 表 id 若为 INTEGER（历史遗留）→ 备份重建为 TEXT；再补 role / agent_policy 列
        _ensure_users_schema(conn)
        _ensure_column(conn, "users", "role", "TEXT NOT NULL DEFAULT 'user'")
        _ensure_column(conn, "users", "agent_policy", "TEXT NOT NULL DEFAULT 'balanced'")
        conn.commit()
        _migrate_from_json(conn)


def _migrate_from_json(conn: sqlite3.Connection) -> None:
    """旧 JSON → SQLite 幂等合并迁移（按主键 INSERT OR IGNORE，JSON 为权威源）"""
    cur = conn.cursor()

    # users：按 id 补入缺失用户（保留 DB 已有记录）
    if os.path.exists(USERS_FILE):
        try:
            users = storage.read_json(USERS_FILE, default=None)
            if not isinstance(users, dict):
                raise ValueError("users.json 为空或格式错误")
            for uid, u in users.items():
                cur.execute(
                    "INSERT OR IGNORE INTO users (id, username, password_hash, email, created_at, role) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (uid, u.get("username", ""), u.get("password_hash", ""),
                     u.get("email"), u.get("created_at", ""), u.get("role", "user")),
                )
            conn.commit()
        except (json.JSONDecodeError, OSError):
            pass

    # tokens：按 token 补入缺失项
    if os.path.exists(TOKENS_FILE):
        try:
            tokens = storage.read_json(TOKENS_FILE, default=None)
            if not isinstance(tokens, dict):
                raise ValueError("tokens.json 为空或格式错误")
            now = __import__("datetime").datetime.now()
            for token, value in tokens.items():
                if isinstance(value, dict):
                    user_id = value.get("user_id", "")
                    expires_at = value.get("expires_at")
                else:
                    user_id = value
                    expires_at = (now + __import__("datetime").timedelta(hours=168)).isoformat()
                if user_id:
                    cur.execute(
                        "INSERT OR IGNORE INTO tokens (token, user_id, expires_at) VALUES (?, ?, ?)",
                        (token, user_id, expires_at),
                    )
            conn.commit()
        except (json.JSONDecodeError, OSError):
            pass

    # user_projects：按主键补入缺失项
    if os.path.exists(USER_PROJECTS_FILE):
        try:
            mapping = storage.read_json(USER_PROJECTS_FILE, default=None)
            if not isinstance(mapping, dict):
                raise ValueError("user_projects.json 为空或格式错误")
            for uid, projects in mapping.items():
                for pid in projects or []:
                    cur.execute(
                        "INSERT OR IGNORE INTO user_projects (user_id, project_id) VALUES (?, ?)",
                        (uid, pid),
                    )
            conn.commit()
        except (json.JSONDecodeError, OSError):
            pass


# ============== users ==============

def load_users() -> dict:
    """返回 {user_id: 字段dict}"""
    with _lock:
        conn = _connect()
        cur = conn.execute("SELECT id, username, password_hash, email, created_at, role, agent_policy FROM users")
        return {
            row[0]: {
                "id": row[0], "username": row[1], "password_hash": row[2],
                "email": row[3], "created_at": row[4], "role": row[5],
                "agent_policy": row[6] or "balanced",
            }
            for row in cur.fetchall()
        }


def get_user(user_id: str) -> Optional[dict]:
    """按 user_id 读取单个用户（无缓存的权威读取路径）"""
    with _lock:
        conn = _connect()
        row = conn.execute(
            "SELECT id, username, password_hash, email, created_at, role, agent_policy "
            "FROM users WHERE id = ?", (user_id,)
        ).fetchone()
    if not row:
        return None
    return {
        "id": row[0], "username": row[1], "password_hash": row[2],
        "email": row[3], "created_at": row[4], "role": row[5],
        "agent_policy": row[6] or "balanced",
    }


def get_user_by_username(username: str) -> Optional[dict]:
    """按用户名读取单个用户"""
    with _lock:
        conn = _connect()
        row = conn.execute(
            "SELECT id, username, password_hash, email, created_at, role, agent_policy "
            "FROM users WHERE username = ?", (username,)
        ).fetchone()
    if not row:
        return None
    return {
        "id": row[0], "username": row[1], "password_hash": row[2],
        "email": row[3], "created_at": row[4], "role": row[5],
        "agent_policy": row[6] or "balanced",
    }


def upsert_user(u: dict) -> None:
    """写入单个用户（只影响这一行，不做全表写回）"""
    with _lock:
        conn = _connect()
        conn.execute(
            "INSERT INTO users (id, username, password_hash, email, created_at, role, agent_policy) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET username=excluded.username, "
            "password_hash=excluded.password_hash, email=excluded.email, "
            "created_at=excluded.created_at, role=excluded.role, agent_policy=excluded.agent_policy",
            (u.get("id"), u.get("username", ""), u.get("password_hash", ""), u.get("email"),
             u.get("created_at", ""), u.get("role", "user"), u.get("agent_policy", "balanced")),
        )
        conn.commit()


def save_users(users: dict) -> None:
    """全量写回（upsert，保持与原 JSON 语义一致）"""
    with _lock:
        conn = _connect()
        cur = conn.cursor()
        for uid, u in users.items():
            cur.execute(
                "INSERT INTO users (id, username, password_hash, email, created_at, role, agent_policy) "
                "VALUES (?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET username=excluded.username, "
                "password_hash=excluded.password_hash, email=excluded.email, "
                "created_at=excluded.created_at, role=excluded.role, agent_policy=excluded.agent_policy",
                (uid, u.get("username", ""), u.get("password_hash", ""), u.get("email"),
                 u.get("created_at", ""), u.get("role", "user"), u.get("agent_policy", "balanced")),
            )
        conn.commit()


# ============== tokens ==============

def load_tokens() -> dict:
    """返回 {token: {"user_id":..., "expires_at":...}}"""
    with _lock:
        conn = _connect()
        cur = conn.execute("SELECT token, user_id, expires_at FROM tokens")
        return {row[0]: {"user_id": row[1], "expires_at": row[2]} for row in cur.fetchall()}


def save_tokens(tokens: dict) -> None:
    """全量写回（先清空再插入，保持与原 JSON 语义一致）"""
    with _lock:
        conn = _connect()
        cur = conn.cursor()
        cur.execute("DELETE FROM tokens")
        for token, entry in tokens.items():
            user_id = entry.get("user_id") if isinstance(entry, dict) else entry
            expires_at = entry.get("expires_at") if isinstance(entry, dict) else None
            if user_id:
                cur.execute(
                    "INSERT OR REPLACE INTO tokens (token, user_id, expires_at) VALUES (?, ?, ?)",
                    (token, user_id, expires_at),
                )
        conn.commit()


def insert_token(token: str, user_id: str, expires_at: Optional[str]) -> None:
    """只插入一个 token（不做全表重写，多进程签发互不覆盖）"""
    with _lock:
        conn = _connect()
        conn.execute(
            "INSERT OR REPLACE INTO tokens (token, user_id, expires_at) VALUES (?, ?, ?)",
            (token, user_id, expires_at),
        )
        conn.commit()


def get_token(token: str) -> Optional[dict]:
    """按 token 单行读取（数据库为唯一权威，不走进程内缓存）"""
    with _lock:
        conn = _connect()
        row = conn.execute(
            "SELECT token, user_id, expires_at FROM tokens WHERE token = ?", (token,)
        ).fetchone()
    if not row:
        return None
    return {"user_id": row[1], "expires_at": row[2]}


def delete_token(token: str) -> None:
    """删除单个 token（过期惰性清理）"""
    with _lock:
        conn = _connect()
        conn.execute("DELETE FROM tokens WHERE token = ?", (token,))
        conn.commit()


def delete_expired_tokens(before_iso: str) -> int:
    """清理 expires_at 早于给定时间的 token，返回清理条数（空值的历史 token 保留）"""
    with _lock:
        conn = _connect()
        cur = conn.execute(
            "DELETE FROM tokens WHERE expires_at IS NOT NULL AND expires_at != '' AND expires_at < ?",
            (before_iso,),
        )
        conn.commit()
        return cur.rowcount or 0


# ============== user_projects ==============

def add_user_project(user_id: str, project_id: str) -> None:
    with _lock:
        conn = _connect()
        conn.execute(
            "INSERT OR IGNORE INTO user_projects (user_id, project_id) VALUES (?, ?)",
            (user_id, project_id),
        )
        conn.commit()


def get_user_projects(user_id: str) -> list:
    with _lock:
        conn = _connect()
        cur = conn.execute(
            "SELECT project_id FROM user_projects WHERE user_id = ? ORDER BY project_id",
            (user_id,),
        )
        return [row[0] for row in cur.fetchall()]
