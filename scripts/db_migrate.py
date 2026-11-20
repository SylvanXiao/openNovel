# -*- coding: utf-8 -*-
"""
SQLite → PostgreSQL 数据迁移 / 回滚导出脚本（P0-7）

用途：
1) 演练：不改目标库，只统计源库行数与将要写入的数量
   python scripts/db_migrate.py --to "postgresql://user:pass@host:5432/opennovel" --dry-run
2) 迁移：在目标库建表并幂等写入（可重复执行，不会重复插入）
   python scripts/db_migrate.py --to "postgresql://..." --yes
3) 回滚/备份：把 PostgreSQL 现有数据导出为 SQLite 文件 + JSON 快照
   python scripts/db_migrate.py --from-url "postgresql://..." --export-sqlite data/opennovel_rollback.db

约定：
- 源库默认取 OPENNOVEL_SQLITE_PATH 或 <项目根>/data/opennovel.db
- 目标库连接串也可用 OPENNOVEL_DB_URL 传入
- 只迁移 4 张核心表：users / tokens / user_projects / platform_kv
- 迁移前请先停后端；迁移后把 OPENNOVEL_DB_URL 指向 PG 再启动
"""
import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime
from typing import Any, Dict, List, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_SQLITE = os.getenv("OPENNOVEL_SQLITE_PATH") or os.path.join(ROOT, "data", "opennovel.db")

SCHEMA = """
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
    expires_at TEXT
);
CREATE TABLE IF NOT EXISTS user_projects (
    user_id TEXT NOT NULL,
    project_id TEXT NOT NULL,
    PRIMARY KEY (user_id, project_id)
);
CREATE TABLE IF NOT EXISTS platform_kv (
    namespace TEXT NOT NULL,
    key TEXT NOT NULL,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (namespace, key)
);
"""

TABLES = {
    "users": ["id", "username", "password_hash", "email", "created_at", "role", "agent_policy"],
    "tokens": ["token", "user_id", "expires_at"],
    "user_projects": ["user_id", "project_id"],
    "platform_kv": ["namespace", "key", "value", "updated_at"],
}

CONFLICT_KEYS = {
    "users": ["id"],
    "tokens": ["token"],
    "user_projects": ["user_id", "project_id"],
    "platform_kv": ["namespace", "key"],
}


def read_sqlite(path: str) -> Dict[str, List[tuple]]:
    if not os.path.exists(path):
        raise SystemExit(f"源库不存在：{path}")
    conn = sqlite3.connect(path, timeout=15)
    out: Dict[str, List[tuple]] = {}
    for table, columns in TABLES.items():
        try:
            rows = conn.execute(f"SELECT {', '.join(columns)} FROM {table}").fetchall()
        except sqlite3.OperationalError:
            rows = []
        out[table] = rows
    conn.close()
    return out


def _pg(url: str):
    try:
        import psycopg  # type: ignore
    except ImportError:
        raise SystemExit("缺少 psycopg：pip install 'psycopg[binary]>=3.1'")
    return psycopg.connect(url, connect_timeout=15)


def write_pg(url: str, data: Dict[str, List[tuple]], yes: bool) -> None:
    conn = _pg(url)
    try:
        with conn.cursor() as cur:
            for stmt in [s.strip() for s in SCHEMA.split(";") if s.strip()]:
                cur.execute(stmt)
            conn.commit()
            for table, columns in TABLES.items():
                rows = data.get(table, [])
                if not rows:
                    print(f"  {table}: 源库 0 行，跳过")
                    continue
                updates = [c for c in columns if c not in CONFLICT_KEYS[table]]
                set_clause = ", ".join(f"{c}=excluded.{c}" for c in updates) or "NOTHING"
                action = "DO UPDATE SET " + set_clause if updates else "DO NOTHING"
                sql = (
                    f"INSERT INTO {table} ({', '.join(columns)}) VALUES "
                    f"({', '.join(['%s'] * len(columns))}) "
                    f"ON CONFLICT ({', '.join(CONFLICT_KEYS[table])}) {action}"
                )
                cur.executemany(sql, rows)
                conn.commit()
                print(f"  {table}: 写入 {len(rows)} 行")
            # 行数核对
            for table in TABLES:
                cur.execute(f"SELECT COUNT(*) FROM {table}")
                print(f"  {table}: 目标库现有 {cur.fetchone()[0]} 行")
    finally:
        conn.close()


def _read_pg(url: str) -> Dict[str, List[tuple]]:
    conn = _pg(url)
    out: Dict[str, List[tuple]] = {}
    try:
        with conn.cursor() as cur:
            for table, columns in TABLES.items():
                try:
                    cur.execute(f"SELECT {', '.join(columns)} FROM {table}")
                    out[table] = cur.fetchall()
                except Exception:
                    conn.rollback()
                    out[table] = []
    finally:
        conn.close()
    return out


def _write_sqlite(out_path: str, data: Dict[str, List[tuple]]) -> None:
    if os.path.exists(out_path):
        os.remove(out_path)
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    conn = sqlite3.connect(out_path)
    try:
        conn.executescript(SCHEMA)
        for table, columns in TABLES.items():
            rows = data.get(table, [])
            if rows:
                conn.executemany(
                    f"INSERT INTO {table} ({', '.join(columns)}) VALUES "
                    f"({', '.join(['?'] * len(columns))})",
                    rows,
                )
        conn.commit()
    finally:
        conn.close()


def export_sqlite(out_path: str, source_url: str = "") -> None:
    """回滚/备份：导出 SQLite 副本 + JSON 快照。

    - 给了 --from-url：从 PostgreSQL 读出现有数据写成新的 SQLite 文件
    - 没给：复制本地 SQLite 源库（迁移前快照）
    """
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    if source_url:
        data = _read_pg(source_url)
        _write_sqlite(out_path, data)
        print(f"已从 PostgreSQL 导出 SQLite：{out_path}")
    else:
        if not os.path.exists(DEFAULT_SQLITE):
            raise SystemExit(f"本地 SQLite 不存在，无法导出：{DEFAULT_SQLITE}")
        import shutil
        shutil.copy2(DEFAULT_SQLITE, out_path)
        data = read_sqlite(out_path)
        print(f"已复制本地 SQLite：{out_path}")

    snapshot = out_path + f".{ts}.json"
    with open(snapshot, "w", encoding="utf-8") as f:
        json.dump({t: [list(r) for r in rows] for t, rows in data.items()}, f,
                  ensure_ascii=False, indent=2)
    print(f"JSON 快照已导出：{snapshot}")


def main() -> int:
    parser = argparse.ArgumentParser(description="OpenNovel SQLite ↔ PostgreSQL 迁移")
    parser.add_argument("--from", dest="source", default=DEFAULT_SQLITE, help="源 SQLite 路径")
    parser.add_argument("--to", dest="target", default=os.getenv("OPENNOVEL_DB_URL", ""),
                        help="目标 PostgreSQL 连接串")
    parser.add_argument("--from-url", dest="source_url", default="",
                        help="从 PostgreSQL 导出的连接串（回滚场景）")
    parser.add_argument("--export-sqlite", dest="export_path", default="",
                        help="导出 SQLite 副本路径（回滚/备份）")
    parser.add_argument("--dry-run", action="store_true", help="只统计，不写目标库")
    parser.add_argument("--yes", action="store_true", help="确认执行写入（否则拒绝）")
    args = parser.parse_args()

    if args.export_path:
        export_sqlite(args.export_path, args.source_url)
        return 0

    data = read_sqlite(args.source)
    print(f"源库：{args.source}")
    for table, rows in data.items():
        print(f"  {table}: {len(rows)} 行")

    if not args.target:
        print("未指定 --to / OPENNOVEL_DB_URL，仅完成源库统计")
        return 0
    safe = args.target.split("@", 1)[-1] if "@" in args.target else args.target
    print(f"目标库：{safe}")

    if args.dry_run:
        print("dry-run：未写入目标库")
        return 0
    if not args.yes:
        print("拒绝写入：请加 --yes 确认（建议先 --dry-run）")
        return 2

    write_pg(args.target, data, yes=True)
    print("迁移完成。把 OPENNOVEL_DB_URL 指向目标库并重启后端；回滚见 docs/部署与迁移.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
