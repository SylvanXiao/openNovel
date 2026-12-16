#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""备份恢复演练（不碰真实数据）。

在临时沙箱里造最小 data/ 与 projects/ 快照 → backup.py 打包 →
人为破坏沙箱文件 → restore.py --apply --files-only 恢复 → 逐字节校验。

用法：
    python scripts/drill_restore.py
    python scripts/drill_restore.py --keep-sandbox D:\\drill   # 保留沙箱供人工检查

退出码 0 表示演练通过；非 0 表示恢复链路存在问题，应及时排查。
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _seed(root: str) -> dict:
    """造最小可备份快照，返回 {相对路径: sha256}。"""
    data = os.path.join(root, "data")
    projects = os.path.join(root, "projects")
    os.makedirs(data, exist_ok=True)
    os.makedirs(os.path.join(projects, "demo"), exist_ok=True)

    files = {
        "data/opennovel.db": b"sqlite-drill-content",
        "data/notes.txt": "备份演练文本".encode("utf-8"),
        "projects/demo/chapter.md": "第一章 演练正文\n".encode("utf-8"),
    }
    digests = {}
    for rel, content in files.items():
        path = os.path.join(root, rel)
        with open(path, "wb") as f:
            f.write(content)
        digests[rel] = _sha256(path)
    return digests


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="备份→恢复端到端演练")
    ap.add_argument("--keep-sandbox", default="", help="保留沙箱目录到指定路径")
    args = ap.parse_args(argv)

    from scripts import backup as backup_mod

    restore_script = os.path.join(ROOT, "scripts", "restore.py")
    python_exe = sys.executable

    def run_restore(extra_args):
        return subprocess.run(
            [python_exe, restore_script, zpath, *extra_args],
            cwd=ROOT, capture_output=True, text=True, timeout=120,
        )

    pre_restore_root = os.path.join(
        os.path.expanduser("~"), ".opennovel", "pre_restore"
    )
    before_snapshots = set()
    if os.path.isdir(pre_restore_root):
        before_snapshots = set(os.listdir(pre_restore_root))

    sandbox = tempfile.mkdtemp(prefix="opennovel_drill_")
    try:
        # 备份时要让 backup 按 SQLite 方言走（避免误触发 pg_dump）
        os.environ["OPENNOVEL_DB_URL"] = ""
        digests = _seed(sandbox)
        out = os.path.join(sandbox, "out")
        zpath = backup_mod.backup(sandbox, out, keep=3, checkpoint=False)
        assert os.path.exists(zpath), "备份未产出 zip"

        status_path = os.path.join(out, backup_mod.STATUS_FILE)
        with open(status_path, encoding="utf-8") as f:
            status = json.load(f)
        assert status.get("ok") is True, f"备份状态异常: {status}"

        # 人为破坏：删除两个文件并改写第三个，模拟数据丢失/损坏
        os.remove(os.path.join(sandbox, "data", "opennovel.db"))
        os.remove(os.path.join(sandbox, "projects", "demo", "chapter.md"))
        with open(os.path.join(sandbox, "data", "notes.txt"), "wb") as f:
            f.write(b"corrupted")

        # dry-run 不得写入
        dry = run_restore([])
        assert dry.returncode == 0, f"dry-run 失败: {dry.stderr}"
        assert "dry-run 模式" in dry.stdout, "dry-run 未明确提示"
        assert not os.path.exists(os.path.join(sandbox, "data", "opennovel.db")), \
            "dry-run 竟然写入了文件"

        # 实际恢复：只恢复文件，跳过数据库（沙箱未配置 PG）
        applied = run_restore(["--apply", "--target", sandbox, "--files-only"])
        assert applied.returncode == 0, f"恢复失败: {applied.stderr}"
        assert "恢复完成" in applied.stdout, f"恢复输出异常: {applied.stdout}"

        for rel, expected in digests.items():
            path = os.path.join(sandbox, rel)
            assert os.path.exists(path), f"恢复后文件缺失: {rel}"
            actual = _sha256(path)
            assert actual == expected, f"恢复内容不一致: {rel}"

        print(json.dumps({
            "ok": True,
            "zip": os.path.basename(zpath),
            "files_verified": len(digests),
            "sandbox": sandbox,
        }, ensure_ascii=False))
        if args.keep_sandbox:
            dst = os.path.abspath(args.keep_sandbox)
            if os.path.exists(dst):
                shutil.rmtree(dst)
            shutil.copytree(sandbox, dst)
            print(f"沙箱已保留: {dst}")
        return 0
    except Exception as exc:
        print(f"演练失败: {exc}", file=sys.stderr)
        return 1
    finally:
        if not args.keep_sandbox:
            shutil.rmtree(sandbox, ignore_errors=True)
        # 清理由本次演练产生的保险快照，避免污染用户 ~/.opennovel
        if os.path.isdir(pre_restore_root):
            for name in set(os.listdir(pre_restore_root)) - before_snapshots:
                shutil.rmtree(os.path.join(pre_restore_root, name), ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
