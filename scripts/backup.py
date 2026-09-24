#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OpenNovel 数据备份脚本

备份 data/（SQLite 数据库 + 用户 JSON）与 projects/（全部创作项目），
打包为带时间戳的 zip，默认输出到非同步盘目录（~/.opennovel/backups），
避免百度同步盘对数据库/项目目录的并发同步冲突。

用法:
    python scripts/backup.py                 # 备份到默认目录，保留最近 10 份
    python scripts/backup.py -o D:\\backup    # 指定输出目录
    python scripts/backup.py --keep 20       # 保留最近 20 份

建议配合定时任务（如 Windows 任务计划/ cron）每周执行一次。
"""
import argparse
import os
import sqlite3
import zipfile
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_OUT = os.path.join(os.path.expanduser("~"), ".opennovel", "backups")
BACKUP_PREFIX = "opennovel_backup_"


def _iter_backup_files(out_dir):
    for f in sorted(os.listdir(out_dir)):
        if f.startswith(BACKUP_PREFIX) and f.endswith(".zip"):
            yield os.path.join(out_dir, f)


def _checkpoint_sqlite(project_root):
    """对 data/opennovel.db 执行 WAL checkpoint(TRUNCATE)，确保主库自洽后再打包。

    失败（如库被其他连接占用/不存在）仅告警，不阻断备份。
    """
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


def backup(project_root, out_dir, keep=10, checkpoint=True):
    """打包 data/ 与 projects/ 到 out_dir，轮转保留最近 keep 份。"""
    if checkpoint:
        _checkpoint_sqlite(project_root)
    os.makedirs(out_dir, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = os.path.join(out_dir, f"{BACKUP_PREFIX}{stamp}.zip")

    items = ["data", "projects"]
    written = 0
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
        for item in items:
            src = os.path.join(project_root, item)
            if not os.path.exists(src):
                print(f"跳过（不存在）: {item}")
                continue
            for base, dirs, files in os.walk(src):
                dirs[:] = [d for d in dirs if d not in ("__pycache__", ".pytest_cache")]
                for f in files:
                    if f.endswith((".pyc", ".pyo")):
                        continue
                    full = os.path.join(base, f)
                    rel = os.path.relpath(full, project_root)
                    zf.write(full, rel)
                    written += 1

    if written == 0:
        os.remove(dest)
        print("无可备份内容，已删除空备份。")
        return

    # 轮转：只保留最近 keep 份
    backups = sorted(_iter_backup_files(out_dir))
    removed = 0
    for old in backups[:-keep] if keep > 0 else []:
        os.remove(old)
        removed += 1

    size_kb = os.path.getsize(dest) / 1024
    print(f"备份完成: {dest}")
    print(f"  文件数: {written}, 大小: {size_kb:.1f} KB")
    print(f"  当前保留: {min(len(backups), keep)} 份, 本轮清理: {removed} 份")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="OpenNovel 数据备份（data + projects）")
    ap.add_argument("-o", "--output", default=DEFAULT_OUT, help=f"输出目录（默认 {DEFAULT_OUT}）")
    ap.add_argument("--keep", type=int, default=10, help="保留最近备份份数（默认 10）")
    ap.add_argument("--no-checkpoint", action="store_true", help="跳过 SQLite WAL checkpoint")
    args = ap.parse_args()
    backup(ROOT, args.output, args.keep, checkpoint=not args.no_checkpoint)
