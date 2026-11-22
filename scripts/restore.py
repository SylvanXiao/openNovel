#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OpenNovel 数据恢复脚本

从 backup.py 生成的 zip 备份中恢复：
- data/ 与 projects/：解压到 target root；实际写入前把现有目录挪到保险快照
- PostgreSQL：database.dump 用 pg_restore --clean --if-exists 恢复
- SQLite：数据库已在 data/ 中，随文件恢复

安全设计：
  * 默认 dry-run（只校验 zip 与打印 manifest），不写入任何文件；
  * 实际恢复需显式 --apply；
  * 文件恢复前自动把当前 data/ projects/ 挪到 ~/.opennovel/pre_restore_<时间戳>/；
  * 数据库恢复会覆盖目标库，必须显式 --database-url 或当前环境连接，且 --apply。

用法:
    python scripts/restore.py <zip>
    python scripts/restore.py <zip> --apply
    python scripts/restore.py <zip> --apply --target D:\\sandbox --files-only
    python scripts/restore.py <zip> --apply --database-url postgresql://... --db-only
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime
from typing import Any, Dict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
PRE_RESTORE_DIR = os.path.join(os.path.expanduser("~"), ".opennovel", "pre_restore")


def _manifest(zip_path: str) -> Dict[str, Any]:
    if not os.path.exists(zip_path):
        sys.exit(f"备份文件不存在: {zip_path}")
    bad = zipfile.ZipFile(zip_path).testzip()
    if bad is not None:
        sys.exit(f"备份文件损坏（CRC 校验失败）: {bad}")
    with zipfile.ZipFile(zip_path) as zf:
        if "manifest.json" not in zf.namelist():
            sys.exit("备份缺少 manifest.json，无法确认来源与数据库恢复方式")
        return json.loads(zf.read("manifest.json").decode("utf-8"))


def _safe_extract(zip_path: str, target_root: str) -> int:
    """只解压 data/ 与 projects/，拒绝路径穿越到这两个目录之外。"""
    target_root = os.path.abspath(target_root)
    allowed_roots = [os.path.join(target_root, "data"), os.path.join(target_root, "projects")]
    written = 0
    with zipfile.ZipFile(zip_path) as zf:
        for name in zf.namelist():
            if name in ("manifest.json", "database.dump") or name.endswith("/"):
                continue
            if not (name.startswith("data/") or name.startswith("projects/")):
                continue
            dest = os.path.abspath(os.path.join(target_root, name))
            if not any(dest.startswith(root + os.sep) for root in allowed_roots):
                raise RuntimeError(f"拒绝越界路径：{name}")
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with zf.open(name) as src, open(dest, "wb") as out:
                shutil.copyfileobj(src, out)
            written += 1
    return written


def _pg_restore(zip_path: str, database_url: str) -> None:
    from urllib.parse import unquote, urlsplit

    parts = urlsplit(database_url)
    if not parts.hostname or not parts.path.strip("/"):
        raise RuntimeError("PostgreSQL 恢复失败：连接串缺少主机或库名")
    env = os.environ.copy()
    if parts.password:
        env["PGPASSWORD"] = unquote(parts.password)
    fd, dump_path = tempfile.mkstemp(prefix="opennovel_restore_", suffix=".dump")
    os.close(fd)
    try:
        with zipfile.ZipFile(zip_path) as zf:
            with zf.open("database.dump") as src, open(dump_path, "wb") as out:
                shutil.copyfileobj(src, out)
        cmd = [
            "pg_restore", "--clean", "--if-exists", "--no-owner", "--no-privileges",
            "--host", parts.hostname, "--port", str(parts.port or 5432),
            "--username", unquote(parts.username or "opennovel"),
            "--dbname", unquote(parts.path.strip("/")), dump_path,
        ]
        try:
            subprocess.run(cmd, check=True, capture_output=True, text=True,
                           timeout=900, env=env)
        except FileNotFoundError as exc:
            raise RuntimeError("pg_restore 未安装") from exc
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(f"pg_restore 失败：{exc.stderr.strip()[:500]}") from exc
    finally:
        if os.path.exists(dump_path):
            os.remove(dump_path)


def _snapshot_existing(target_root: str) -> None:
    for name in ("data", "projects"):
        d = os.path.join(target_root, name)
        if not os.path.exists(d):
            continue
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe = os.path.join(PRE_RESTORE_DIR, f"pre_restore_{stamp}_{name}")
        os.makedirs(PRE_RESTORE_DIR, exist_ok=True)
        shutil.move(d, safe)
        print(f"保险快照: {d} -> {safe}")


def main() -> int:
    ap = argparse.ArgumentParser(description="OpenNovel 数据恢复（默认 dry-run，--apply 才写入）")
    ap.add_argument("zip", help="backup.py 生成的备份 zip 路径")
    ap.add_argument("--apply", action="store_true", help="执行实际恢复")
    ap.add_argument("--target", default=ROOT, help=f"恢复目标根目录（默认 {ROOT}）")
    ap.add_argument("--database-url", default="", help="目标 PostgreSQL URL；默认从当前环境组装")
    ap.add_argument("--files-only", action="store_true", help="只恢复 data/ 与 projects/")
    ap.add_argument("--db-only", action="store_true", help="只恢复 PostgreSQL dump")
    args = ap.parse_args()

    manifest = _manifest(args.zip)
    want_files = not args.db_only
    want_db = not args.files_only and bool(manifest.get("database_dump"))
    print(f"备份校验通过: {os.path.basename(args.zip)}")
    print(json.dumps({"manifest": manifest, "files": want_files, "database": want_db,
                      "target": os.path.abspath(args.target)}, ensure_ascii=False, indent=2))
    if not args.apply:
        print("dry-run 模式：未写入任何文件。加 --apply 执行实际恢复。")
        return 0

    if want_db:
        url = args.database_url.strip()
        if not url:
            from src.core import db
            url = db.db_url()
        if not url:
            raise RuntimeError("恢复 PostgreSQL 需要 --database-url，或设置数据库环境变量")
        print("恢复数据库 ...")
        _pg_restore(args.zip, url)

    if want_files:
        _snapshot_existing(args.target)
        count = _safe_extract(args.zip, args.target)
        print(f"恢复完成: {count} 个文件写入 {args.target}/data、{args.target}/projects")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
