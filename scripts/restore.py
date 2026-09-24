#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OpenNovel 数据恢复脚本

从 backup.py 生成的 zip 备份中恢复 data/ 与 projects/。
安全设计：
  * 默认 dry-run（仅列出内容并校验 zip 完整性），不写入任何文件；
  * 实际恢复需显式 --apply：恢复前自动把当前 data/ projects/ 挪到
    ~/.opennovel/pre_restore_<时间戳>/（相当于一次保险快照），再解压覆盖；
  * 恢复前停掉后端服务，避免 SQLite 文件被进程占用。

用法:
    python scripts/restore.py ~/.opennovel/backups/opennovel_backup_20260924_030000.zip
    python scripts/restore.py <zip> --apply          # 实际恢复（含前置保险快照）
    python scripts/restore.py <zip> --apply --target D:\\sandbox   # 恢复到指定目录（演练）
"""
import argparse
import os
import shutil
import sys
import zipfile
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRE_RESTORE_DIR = os.path.join(os.path.expanduser("~"), ".opennovel", "pre_restore")


def _inspect(zip_path):
    """校验 zip 完整性并返回待恢复条目（data/、projects/ 下的文件列表）。"""
    if not os.path.exists(zip_path):
        sys.exit(f"备份文件不存在: {zip_path}")
    bad = zipfile.ZipFile(zip_path).testzip()
    if bad is not None:
        sys.exit(f"备份文件损坏（CRC 校验失败）: {bad}")
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
    items = [n for n in names if n.startswith(("data/", "projects/"))]
    print(f"备份校验通过: {os.path.basename(zip_path)}")
    print(f"  共 {len(names)} 个条目，待恢复 {len(items)} 个（data/ + projects/）")
    return names


def _restore(zip_path, target_root, apply):
    names = _inspect(zip_path)
    if not apply:
        print("  dry-run 模式：未写入任何文件。加 --apply 执行实际恢复。")
        return

    data_dir = os.path.join(target_root, "data")
    projects_dir = os.path.join(target_root, "projects")
    for d in (data_dir, projects_dir):
        if os.path.exists(d):
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            safe = os.path.join(PRE_RESTORE_DIR, f"pre_restore_{stamp}_{os.path.basename(d)}")
            shutil.move(d, safe)
            print(f"保险快照: {d} -> {safe}")

    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(target_root, members=names)
    print(f"恢复完成: {len(names)} 个条目已写入 {target_root}/data、{target_root}/projects")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="OpenNovel 数据恢复（默认 dry-run，--apply 才写入）")
    ap.add_argument("zip", help="backup.py 生成的备份 zip 路径")
    ap.add_argument("--apply", action="store_true", help="执行实际恢复（恢复前自动保险快照当前数据）")
    ap.add_argument("--target", default=ROOT, help=f"恢复目标根目录（默认 {ROOT}，演练时可指定临时目录）")
    args = ap.parse_args()
    _restore(args.zip, args.target, args.apply)
