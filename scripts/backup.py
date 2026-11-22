#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OpenNovel 数据备份脚本

- SQLite：打包 data/（含 opennovel.db）与 projects/
- PostgreSQL：先 pg_dump 出 database.dump，再与 projects/ 一起打包
- 输出目录默认 BACKUP_DIR，其次 ~/.opennovel/backups
- 每次备份写 backup_status.json，供 /metrics 抓取最近成功时间与体积
- 轮转只保留最近 keep 份

用法:
    python scripts/backup.py
    python scripts/backup.py -o D:\\backup --keep 20
"""
import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import zipfile
from datetime import datetime, timezone
from typing import Any, Dict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

DEFAULT_OUT = os.path.join(os.path.expanduser("~"), ".opennovel", "backups")
BACKUP_PREFIX = "opennovel_backup_"
STATUS_FILE = "backup_status.json"


def default_out_dir() -> str:
    return (os.getenv("BACKUP_DIR") or "").strip() or DEFAULT_OUT


def _iter_backup_files(out_dir):
    for f in sorted(os.listdir(out_dir)):
        if f.startswith(BACKUP_PREFIX) and f.endswith(".zip"):
            yield os.path.join(out_dir, f)


def _checkpoint_sqlite(project_root):
    """对 data/opennovel.db 执行 WAL checkpoint(TRUNCATE)，确保主库自洽后再打包。"""
    db = os.path.join(project_root, "data", "opennovel.db")
    if not os.path.exists(db):
        return
    try:
        con = sqlite3.connect(db, timeout=5)
        try:
            con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        finally:
            con.close()
        print("SQLite WAL checkpoint 完成: data/opennovel.db")
    except Exception as e:
        print(f"警告: WAL checkpoint 失败（不影响文件级备份）: {e}")


def _write_status(out_dir: str, ok: bool, **extra: Any) -> None:
    os.makedirs(out_dir, exist_ok=True)
    payload: Dict[str, Any] = {
        "ok": bool(ok),
        "finished_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "finished_at_epoch": int(time.time()),
    }
    payload.update(extra)
    tmp = os.path.join(out_dir, STATUS_FILE + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    os.replace(tmp, os.path.join(out_dir, STATUS_FILE))


def _dump_postgres(dest: str) -> str:
    from urllib.parse import unquote, urlsplit
    from src.core import db
    url = db.db_url()
    if not url:
        raise RuntimeError("PostgreSQL 备份失败：未配置数据库连接")
    parts = urlsplit(url)
    if not parts.hostname or not parts.path.strip("/"):
        raise RuntimeError("PostgreSQL 备份失败：连接串缺少主机或库名")
    env = os.environ.copy()
    # 密码放 PGPASSWORD，不放进 argv，避免 ps/日志看到完整 URL
    if parts.password:
        env["PGPASSWORD"] = unquote(parts.password)
    cmd = [
        "pg_dump",
        "--host", parts.hostname,
        "--port", str(parts.port or 5432),
        "--username", unquote(parts.username or "opennovel"),
        "--dbname", unquote(parts.path.strip("/")),
        "--format", "custom", "--no-owner", "--no-privileges", "--file", dest,
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True,
                       timeout=600, env=env)
    except FileNotFoundError as exc:
        raise RuntimeError("pg_dump 未安装，无法备份 PostgreSQL") from exc
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"pg_dump 失败：{exc.stderr.strip()[:300]}") from exc
    return dest


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def backup(project_root, out_dir=None, keep=10, checkpoint=True):
    """打包数据库与 projects/，返回备份文件路径；失败会写 status 并抛出。"""
    out_dir = out_dir or default_out_dir()
    os.makedirs(out_dir, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = os.path.join(out_dir, f"{BACKUP_PREFIX}{stamp}.zip")
    dump_path = None
    written = 0
    try:
        # 容器内直接跑 python scripts/backup.py 时，environment 只有 *_FILE，
        # 先把 secret 文件读进进程，db_url() 才能拼出带密码的连接串。
        from src.core.secret_files import load_secret_files
        load_secret_files()
        from src.core import db
        dialect = db.dialect()
        if checkpoint and dialect == "sqlite":
            _checkpoint_sqlite(project_root)

        if dialect == "postgres":
            fd, dump_path = tempfile.mkstemp(prefix="opennovel_", suffix=".dump")
            os.close(fd)
            _dump_postgres(dump_path)
        else:
            dump_path = None

        with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
            if dump_path:
                zf.write(dump_path, "database.dump")
            for item in ("data", "projects"):
                src = os.path.join(project_root, item)
                if not os.path.exists(src):
                    print(f"跳过（不存在）: {item}")
                    continue
                for base, dirs, files in os.walk(src):
                    # 避免把历史备份再次打包，造成体积指数增长
                    dirs[:] = [d for d in dirs if d not in
                               ("__pycache__", ".pytest_cache", "backups")]
                    for f in files:
                        if f.endswith((".pyc", ".pyo")):
                            continue
                        full = os.path.join(base, f)
                        rel = os.path.relpath(full, project_root).replace(os.sep, "/")
                        zf.write(full, rel)
                        written += 1
            manifest = {
                "version": 1,
                "created_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
                "dialect": dialect,
                "database_dump": "database.dump" if dump_path else "",
                "database_sha256": _sha256(dump_path) if dump_path else "",
                "files": written,
                "project_root": project_root,
            }
            zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))

        if written == 0 and not dump_path:
            os.remove(dest)
            raise RuntimeError("无可备份内容，已删除空备份")

        backups = sorted(_iter_backup_files(out_dir))
        removed = 0
        for old in backups[:-keep] if keep > 0 else []:
            os.remove(old)
            removed += 1
        retained = len(list(_iter_backup_files(out_dir)))
        size = os.path.getsize(dest)
        _write_status(
            out_dir, True, file=os.path.basename(dest), dialect=dialect,
            size_bytes=size, files=written, retained=retained,
            database_dump="database.dump" if dump_path else "",
        )
        print(f"备份完成: {dest}")
        print(f"  数据库方言: {dialect}, 文件数: {written}, 大小: {size/1024:.1f} KB")
        print(f"  当前保留: {retained} 份, 本轮清理: {removed} 份")
        return dest
    except Exception as exc:
        _write_status(out_dir, False, error=str(exc)[:500], file=os.path.basename(dest))
        raise
    finally:
        if dump_path and os.path.exists(dump_path):
            os.remove(dump_path)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="OpenNovel 数据备份（数据库 + projects）")
    ap.add_argument("-o", "--output", default=default_out_dir(), help=f"输出目录（默认 {default_out_dir()}）")
    ap.add_argument("--keep", type=int, default=10, help="保留最近备份份数（默认 10）")
    ap.add_argument("--no-checkpoint", action="store_true", help="跳过 SQLite WAL checkpoint")
    args = ap.parse_args()
    backup(ROOT, args.output, args.keep, checkpoint=not args.no_checkpoint)
