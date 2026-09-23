# -*- coding: utf-8 -*-
"""
OpenNovel 原子 IO 工具

JSON/文本文件原子写入：先写同目录临时文件再 os.replace 原子替换，
避免进程崩溃或同步盘并发读到"写一半"的文件内容。

用法:
    from src.utils.atomic_io import atomic_write_json, atomic_write_text
    atomic_write_json(path, obj)      # 与 json.dump(..., ensure_ascii=False, indent=2) 等价
    atomic_write_text(path, text)     # UTF-8 文本原子写入
"""
import json
import os
import tempfile


def atomic_write_json(path: str, obj, indent: int = 2) -> None:
    """原子写 JSON：临时文件 + os.replace，格式与 json.dump(ensure_ascii=False, indent=2) 一致"""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(
        dir=os.path.dirname(path) or ".",
        prefix=os.path.basename(path) + ".",
        suffix=".tmp",
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=indent)
        os.replace(tmp_path, path)
    except BaseException:
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        raise


def atomic_write_text(path: str, text: str) -> None:
    """原子写 UTF-8 文本"""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(
        dir=os.path.dirname(path) or ".",
        prefix=os.path.basename(path) + ".",
        suffix=".tmp",
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        os.replace(tmp_path, path)
    except BaseException:
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        raise
