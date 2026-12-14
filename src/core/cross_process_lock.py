# -*- coding: utf-8 -*-
"""跨进程文件锁（同一台机器上的多 worker / 多容器共享卷）。

标准库实现，零依赖：POSIX 用 fcntl.flock，Windows 用 msvcrt.locking。
同一线程内可重入，避免 _persist_state 被调用链重复进入时自锁。

注意：锁保护的是「单次状态文件读写」的原子性。
跨请求的「读-改-写整段事务」隔离仍需 docs/STORAGE_MIGRATION.md
阶段一（DB 行锁）才能彻底解决。
"""
from __future__ import annotations

import os
import threading
import time
from contextlib import contextmanager
from typing import Iterator

_local = threading.local()


def _backend_lock(handle, exclusive: bool = True) -> None:
    if os.name == "nt":
        import msvcrt
        # msvcrt 按「当前位置 + 长度」锁字节区间；必须与解锁位置一致
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        flags = fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH
        fcntl.flock(handle.fileno(), flags | fcntl.LOCK_NB)


def _backend_unlock(handle) -> None:
    if os.name == "nt":
        import msvcrt
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


@contextmanager
def exclusive_file_lock(path: str, timeout: float = 5.0,
                        poll_interval: float = 0.02) -> Iterator[None]:
    """对 path 加排他锁；超时抛 TimeoutError，调用方应降级而非中断业务。"""
    depth_map = getattr(_local, "depth_map", None)
    if depth_map is None:
        depth_map = {}
        _local.depth_map = depth_map

    key = os.path.abspath(path)
    if depth_map.get(key, 0) > 0:
        depth_map[key] += 1
        try:
            yield
        finally:
            depth_map[key] -= 1
        return

    lock_path = key + ".lock"
    parent = os.path.dirname(lock_path) or "."
    os.makedirs(parent, exist_ok=True)
    handle = open(lock_path, "a+b")
    # Windows 的字节区间锁要求文件至少有一个字节；a+b 打开时游标在末尾
    if os.name == "nt" and handle.tell() == 0:
        handle.write(b"0")
        handle.flush()
    deadline = time.monotonic() + timeout
    while True:
        try:
            _backend_lock(handle)
            break
        except OSError:
            if time.monotonic() >= deadline:
                handle.close()
                raise TimeoutError(f"获取文件锁超时：{lock_path}")
            time.sleep(poll_interval)

    depth_map[key] = 1
    try:
        yield
    finally:
        try:
            _backend_unlock(handle)
        finally:
            handle.close()
            depth_map[key] = 0
