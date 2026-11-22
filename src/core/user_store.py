# -*- coding: utf-8 -*-
"""
OpenNovel 用户数据存储层（SQLite / PostgreSQL 双后端）

用户/Token/用户-项目映射统一走 src.core.db：
- 默认 SQLite（data/opennovel.db，WAL + busy_timeout + 每线程连接）
- 设置 OPENNOVEL_DB_URL 后切换到 PostgreSQL，同一套 SQL 由 db 层处理方言差异
- 用户与 token 以数据库为唯一权威，不做进程内缓存（多 worker 各自读库）
- 首次使用自动从旧 JSON 文件迁移（幂等），JSON 文件保留作为回退

表结构：
- users(id, username UNIQUE, password_hash, email, created_at, role, agent_policy)
- tokens(token PK, user_id, expires_at, created_at)
- invitations(code PK, created_by, created_at, expires_at, used_by, used_at, revoked_at, note)
- user_projects(user_id, project_id, PK(user_id, project_id))
"""
import json
import os
from datetime import datetime, timezone
from typing import Optional

from src.core import db
from src.core import storage

from src.config import DATA_DIR as _CONFIG_DATA_DIR

_DATA_DIR = str(_CONFIG_DATA_DIR)
# 兼容旧引用（platform_store 早期从这里导入）；真实连接由 db 层按方言决定
DB_PATH = db.sqlite_path()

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
    role TEXT NOT NULL DEFAULT 'user',
    agent_policy TEXT NOT NULL DEFAULT 'balanced'
);
CREATE TABLE IF NOT EXISTS tokens (
    token TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    expires_at TEXT,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS user_projects (
    user_id TEXT NOT NULL,
    project_id TEXT NOT NULL,
    PRIMARY KEY (user_id, project_id)
);
CREATE TABLE IF NOT EXISTS invitations (
    code TEXT PRIMARY KEY,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT,
    used_by TEXT,
    used_at TEXT,
    revoked_at TEXT,
    note TEXT
);
"""

_USER_COLUMNS = ["id", "username", "password_hash", "email", "created_at", "role", "agent_policy"]


def _ensure_column(table: str, column: str, ddl: str) -> None:
    """表缺列时 ALTER TABLE 补列（结构升级，保留已有数据）"""
    if column not in db.table_columns(table):
        db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def _ensure_users_schema() -> None:
    """users 表结构升级：id 若为整数类型（历史遗留结构），备份为 users_legacy 后重建为 TEXT。

    旧 JSON（data/users.json）是用户数据的回退源；历史遗留用户仅备份在 users_legacy，
    不导入新表，避免与 JSON 用户产生 username/id 冲突。
    """
    id_type = db.column_type("users", "id")
    if id_type and "INT" in id_type:
        existing = db.table_columns("users_legacy")
        if existing:
            # 已备份过：直接重建主表，避免二次改名失败
            db.execute("DROP TABLE users")
        else:
            db.execute("ALTER TABLE users RENAME TO users_legacy")
        db.script(_SCHEMA)


def init_db() -> None:
    """建表 + 结构升级 + 幂等迁移旧 JSON 数据"""
    db.script(_SCHEMA)
    # 结构升级：users 表 id 若为整数（历史遗留）→ 备份重建为 TEXT；再补 role / agent_policy 列
    _ensure_users_schema()
    _ensure_column("users", "role", "TEXT NOT NULL DEFAULT 'user'")
    _ensure_column("users", "agent_policy", "TEXT NOT NULL DEFAULT 'balanced'")
    _ensure_column("tokens", "created_at", "TEXT")
    _backfill_token_created_at()
    _migrate_from_json()


def _backfill_token_created_at() -> None:
    """给历史 token 补 created_at（按签发时的 7 天有效期反推；无法解析时用当前时间）"""
    from datetime import datetime, timedelta

    rows = db.fetchall(
        "SELECT token, expires_at FROM tokens WHERE created_at IS NULL OR created_at = ''"
    )
    for token, expires_at in rows:
        created_at = datetime.now()
        if expires_at:
            try:
                created_at = datetime.fromisoformat(expires_at) - timedelta(hours=168)
            except (ValueError, TypeError):
                pass
        db.execute(
            "UPDATE tokens SET created_at = ? WHERE token = ?",
            (created_at.isoformat(), token),
        )


def _migrate_from_json() -> None:
    """旧 JSON → 数据库幂等合并迁移（按主键跳过已存在行，JSON 为回退源）"""
    # users：按 id 补入缺失用户（保留库内已有记录）
    if os.path.exists(USERS_FILE):
        try:
            users = storage.read_json(USERS_FILE, default=None)
            if not isinstance(users, dict):
                raise ValueError("users.json 为空或格式错误")
            for uid, u in users.items():
                db.insert_ignore(
                    "users", _USER_COLUMNS,
                    (uid, u.get("username", ""), u.get("password_hash", ""),
                     u.get("email"), u.get("created_at", ""),
                     u.get("role", "user"), u.get("agent_policy", "balanced")),
                    conflict_columns=["id"],
                )
        except (json.JSONDecodeError, OSError):
            pass

    # tokens：按 token 补入缺失项
    if os.path.exists(TOKENS_FILE):
        try:
            tokens = storage.read_json(TOKENS_FILE, default=None)
            if not isinstance(tokens, dict):
                raise ValueError("tokens.json 为空或格式错误")
            from datetime import datetime, timedelta
            now = datetime.now()
            for token, value in tokens.items():
                if isinstance(value, dict):
                    user_id = value.get("user_id", "")
                    expires_at = value.get("expires_at")
                else:
                    user_id = value
                    expires_at = (now + timedelta(hours=168)).isoformat()
                if user_id:
                    created_at = None
                    if isinstance(value, dict):
                        created_at = value.get("created_at")
                    if not created_at:
                        try:
                            created_at = (
                                datetime.fromisoformat(expires_at) - timedelta(hours=168)
                            ).isoformat() if expires_at else now.isoformat()
                        except (ValueError, TypeError):
                            created_at = now.isoformat()
                    db.insert_ignore(
                        "tokens", ["token", "user_id", "expires_at", "created_at"],
                        (token, user_id, expires_at, created_at),
                        conflict_columns=["token"],
                    )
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
                    db.insert_ignore(
                        "user_projects", ["user_id", "project_id"],
                        (uid, pid),
                        conflict_columns=["user_id", "project_id"],
                    )
        except (json.JSONDecodeError, OSError):
            pass


def _row_to_user(row) -> dict:
    return {
        "id": row[0], "username": row[1], "password_hash": row[2],
        "email": row[3], "created_at": row[4], "role": row[5],
        "agent_policy": row[6] or "balanced",
    }


def _select_users() -> str:
    return (
        "SELECT id, username, password_hash, email, created_at, role, agent_policy FROM users"
    )


# ============== users ==============

def load_users() -> dict:
    """返回 {user_id: 字段dict}"""
    rows = db.fetchall(_select_users())
    return {row[0]: _row_to_user(row) for row in rows}


def get_user(user_id: str) -> Optional[dict]:
    """按 user_id 读取单个用户（无缓存的权威读取路径）"""
    row = db.fetchone(_select_users() + " WHERE id = ?", (user_id,))
    return _row_to_user(row) if row else None


def get_user_by_username(username: str) -> Optional[dict]:
    """按用户名读取单个用户"""
    row = db.fetchone(_select_users() + " WHERE username = ?", (username,))
    return _row_to_user(row) if row else None


def _user_values(u: dict) -> tuple:
    return (u.get("id"), u.get("username", ""), u.get("password_hash", ""), u.get("email"),
            u.get("created_at", ""), u.get("role", "user"), u.get("agent_policy", "balanced"))


def upsert_user(u: dict) -> None:
    """写入单个用户（只影响这一行，不做全表写回）"""
    db.upsert("users", _USER_COLUMNS, _user_values(u), conflict_columns=["id"],
              update_columns=_USER_COLUMNS)


def delete_user(user_id: str) -> None:
    """删除单个用户（仅用于注册补偿；不级联删除其他数据）"""
    db.execute("DELETE FROM users WHERE id = ?", (user_id,))


def save_users(users: dict) -> None:
    """全量写回（upsert，保持与原 JSON 语义一致）"""
    for u in users.values():
        upsert_user(u)


# ============== tokens ==============

def load_tokens() -> dict:
    """返回 {token: {"user_id":..., "expires_at":..., "created_at":...}}"""
    rows = db.fetchall("SELECT token, user_id, expires_at, created_at FROM tokens")
    return {
        row[0]: {"user_id": row[1], "expires_at": row[2], "created_at": row[3]}
        for row in rows
    }


def save_tokens(tokens: dict) -> None:
    """全量写回（先清空再插入，保持与原 JSON 语义一致）"""
    db.execute("DELETE FROM tokens")
    for token, entry in tokens.items():
        user_id = entry.get("user_id") if isinstance(entry, dict) else entry
        expires_at = entry.get("expires_at") if isinstance(entry, dict) else None
        created_at = entry.get("created_at") if isinstance(entry, dict) else None
        if user_id:
            insert_token(token, user_id, expires_at, created_at)


def insert_token(token: str, user_id: str, expires_at: Optional[str],
                 created_at: Optional[str] = None) -> None:
    """只插入一个 token（不做全表重写，多进程签发互不覆盖）"""
    from datetime import datetime

    created_at = created_at or datetime.now().isoformat()
    db.upsert("tokens", ["token", "user_id", "expires_at", "created_at"],
              (token, user_id, expires_at, created_at),
              conflict_columns=["token"],
              update_columns=["token", "user_id", "expires_at", "created_at"])


def get_token(token: str) -> Optional[dict]:
    """按 token 单行读取（数据库为唯一权威，不走进程内缓存）"""
    row = db.fetchone(
        "SELECT token, user_id, expires_at, created_at FROM tokens WHERE token = ?",
        (token,),
    )
    if not row:
        return None
    return {"user_id": row[1], "expires_at": row[2], "created_at": row[3]}


def delete_token(token: str) -> None:
    """删除单个 token（过期惰性清理）"""
    db.execute("DELETE FROM tokens WHERE token = ?", (token,))


def delete_expired_tokens(before_iso: str) -> int:
    """清理 expires_at 早于给定时间的 token，返回清理条数（空值的历史 token 保留）"""
    cur = db.execute(
        "DELETE FROM tokens WHERE expires_at IS NOT NULL AND expires_at != '' AND expires_at < ?",
        (before_iso,),
    )
    return cur.rowcount or 0


def prune_user_tokens(user_id: str, max_tokens: int, now_iso: str) -> int:
    """清理该用户的过期 token，并只保留最近 max_tokens 个有效 token。

    按 created_at 倒序保留最新签发；created_at 相同时按 expires_at、token 倒序稳定取舍。
    返回删除条数。
    """
    keep = max(1, int(max_tokens))
    removed = db.execute(
        "DELETE FROM tokens WHERE user_id = ? AND expires_at IS NOT NULL "
        "AND expires_at != '' AND expires_at < ?",
        (user_id, now_iso),
    ).rowcount or 0

    rows = db.fetchall(
        "SELECT token FROM tokens WHERE user_id = ? "
        "ORDER BY created_at DESC, expires_at DESC, token DESC",
        (user_id,),
    )
    for (token,) in rows[keep:]:
        delete_token(token)
        removed += 1
    return removed


def prune_all_users_tokens(max_tokens: int, now_iso: str) -> int:
    """对所有持有 token 的用户执行 prune_user_tokens，返回总删除条数。"""
    user_ids = [row[0] for row in db.fetchall("SELECT DISTINCT user_id FROM tokens")]
    return sum(prune_user_tokens(uid, max_tokens, now_iso) for uid in user_ids)


# ============== 邀请码 ==============

_INVITATION_COLUMNS = [
    "code", "created_by", "created_at", "expires_at",
    "used_by", "used_at", "revoked_at", "note",
]


def _row_to_invitation(row) -> dict:
    if not row:
        return {}
    if hasattr(row, "keys"):
        return {k: row[k] for k in row.keys()}
    return dict(zip(_INVITATION_COLUMNS, row))


def create_invitation(code: str, created_by: str, expires_at: Optional[str] = None,
                      note: Optional[str] = None) -> dict:
    """写入一条邀请码；code 由调用方生成并保证唯一。"""
    now = datetime.now(timezone.utc).isoformat()
    db.insert_ignore("invitations", _INVITATION_COLUMNS,
                     [code, created_by, now, expires_at, None, None, None, note],
                     conflict_columns=["code"])
    return get_invitation(code) or {}


def get_invitation(code: str) -> Optional[dict]:
    if not code:
        return None
    row = db.fetchone(
        "SELECT code, created_by, created_at, expires_at, used_by, used_at, revoked_at, note "
        "FROM invitations WHERE code = ?", (code.strip(),)
    )
    return _row_to_invitation(row) if row else None


def list_invitations(limit: int = 50) -> list:
    limit = max(1, min(int(limit or 50), 200))
    rows = db.fetchall(
        "SELECT code, created_by, created_at, expires_at, used_by, used_at, revoked_at, note "
        "FROM invitations ORDER BY created_at DESC LIMIT ?", (limit,)
    )
    return [_row_to_invitation(r) for r in rows]


def invitation_state(inv: Optional[dict], now_iso: Optional[str] = None) -> str:
    """返回 unused / used / revoked / expired / missing。"""
    if not inv:
        return "missing"
    if inv.get("revoked_at"):
        return "revoked"
    if inv.get("used_at") or inv.get("used_by"):
        return "used"
    now_iso = now_iso or datetime.now(timezone.utc).isoformat()
    expires_at = inv.get("expires_at")
    if expires_at and str(expires_at) <= now_iso:
        return "expired"
    return "unused"


def consume_invitation(code: str, user_id: str, now_iso: Optional[str] = None) -> bool:
    """原子消费邀请码；并发下只有一个调用能成功。"""
    now_iso = now_iso or datetime.now(timezone.utc).isoformat()
    cur = db.execute(
        "UPDATE invitations SET used_by = ?, used_at = ? "
        "WHERE code = ? AND used_by IS NULL AND used_at IS NULL AND revoked_at IS NULL "
        "AND (expires_at IS NULL OR expires_at > ?)",
        (user_id, now_iso, code.strip(), now_iso),
    )
    return bool(getattr(cur, "rowcount", 0))


def revoke_invitation(code: str) -> bool:
    now_iso = datetime.now(timezone.utc).isoformat()
    cur = db.execute(
        "UPDATE invitations SET revoked_at = ? "
        "WHERE code = ? AND revoked_at IS NULL AND used_at IS NULL",
        (now_iso, code.strip()),
    )
    return bool(getattr(cur, "rowcount", 0))


# ============== user_projects ==============

def add_user_project(user_id: str, project_id: str) -> None:
    db.insert_ignore("user_projects", ["user_id", "project_id"], (user_id, project_id),
                     conflict_columns=["user_id", "project_id"])


def get_user_projects(user_id: str) -> list:
    rows = db.fetchall(
        "SELECT project_id FROM user_projects WHERE user_id = ? ORDER BY project_id",
        (user_id,),
    )
    return [row[0] for row in rows]
