# -*- coding: utf-8 -*-
"""
OpenNovel 存储抽象层（P0a）

目标：把「直接 open()/os.remove/shutil.rmtree」的本地文件读写收口到统一接口，
后续接对象存储（S3/OSS）或共享盘时只替换 FileStore 实现，业务代码不动。

设计约定：
- 路径仍用本地风格字符串（由调用方用 os.path.join 拼），实现负责映射；
- 写入默认原子（临时文件 + os.replace），避免写一半崩溃损坏数据；
- 读取不抛异常，缺失/损坏返回 default，由调用方决定语义；
- 当前只实现 LocalFileStore；云端实现留出注册位，用 OPENNOVEL_STORAGE 切换。
"""
import json
import os
import shutil
import tempfile
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

DEFAULT_ENCODING = "utf-8"


class FileStore(ABC):
    """文件存储接口：读/写/存在/列举/建目录/删/复制"""

    @abstractmethod
    def exists(self, path: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def read_text(self, path: str, encoding: str = DEFAULT_ENCODING,
                  default: Optional[str] = None) -> Optional[str]:
        raise NotImplementedError

    @abstractmethod
    def write_text(self, path: str, text: str, encoding: str = DEFAULT_ENCODING) -> None:
        raise NotImplementedError

    @abstractmethod
    def make_dirs(self, path: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def list_dir(self, path: str) -> List[str]:
        raise NotImplementedError

    @abstractmethod
    def delete(self, path: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def delete_tree(self, path: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def copy(self, src: str, dst: str) -> None:
        raise NotImplementedError

    # ---- 基于基础能力的组合方法 ----
    def read_json(self, path: str, encoding: str = DEFAULT_ENCODING,
                  default: Optional[Any] = None) -> Optional[Any]:
        text = self.read_text(path, encoding=encoding, default=None)
        if text is None:
            return default
        try:
            return json.loads(text)
        except (json.JSONDecodeError, TypeError):
            return default

    def write_json(self, path: str, obj: Any, encoding: str = DEFAULT_ENCODING,
                   indent: int = 2) -> None:
        self.write_text(path, json.dumps(obj, ensure_ascii=False, indent=indent), encoding=encoding)


class LocalFileStore(FileStore):
    """本地磁盘实现：原子写、静默读、目录操作走本地文件系统"""

    def exists(self, path: str) -> bool:
        return os.path.exists(path)

    def read_text(self, path: str, encoding: str = DEFAULT_ENCODING,
                  default: Optional[str] = None) -> Optional[str]:
        try:
            with open(path, "r", encoding=encoding) as f:
                return f.read()
        except (OSError, UnicodeDecodeError):
            return default

    def write_text(self, path: str, text: str, encoding: str = DEFAULT_ENCODING) -> None:
        directory = os.path.dirname(os.path.abspath(path))
        os.makedirs(directory, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(dir=directory, prefix=".tmp_", suffix=".part")
        try:
            with os.fdopen(fd, "w", encoding=encoding) as f:
                f.write(text)
            os.replace(tmp_path, path)
        except Exception:
            try:
                os.remove(tmp_path)
            except OSError:
                pass
            raise

    def make_dirs(self, path: str) -> None:
        os.makedirs(path, exist_ok=True)

    def list_dir(self, path: str) -> List[str]:
        try:
            return os.listdir(path)
        except OSError:
            return []

    def delete(self, path: str) -> bool:
        try:
            os.remove(path)
            return True
        except OSError:
            return False

    def delete_tree(self, path: str) -> bool:
        if not os.path.isdir(path):
            return False
        shutil.rmtree(path)
        return True

    def copy(self, src: str, dst: str) -> None:
        directory = os.path.dirname(os.path.abspath(dst))
        os.makedirs(directory, exist_ok=True)
        shutil.copyfile(src, dst)


_STORES: Dict[str, FileStore] = {"local": LocalFileStore()}
_store: FileStore = _STORES["local"]


def register_store(name: str, store: FileStore) -> None:
    """注册新的存储实现（后续接对象存储用）"""
    _STORES[name] = store


def set_store(name: str) -> FileStore:
    """切换当前存储实现"""
    global _store
    if name not in _STORES:
        raise ValueError(f"未知存储实现：{name}")
    _store = _STORES[name]
    return _store


def get_store() -> FileStore:
    """取得当前存储实现；每次读取环境变量，便于部署时切换"""
    env_name = os.getenv("OPENNOVEL_STORAGE", "").strip()
    if env_name and env_name in _STORES and _store is not _STORES[env_name]:
        set_store(env_name)
    return _store


# 便捷函数：业务侧优先用这些，避免再引入 open()
def read_text(path: str, encoding: str = DEFAULT_ENCODING,
              default: Optional[str] = None) -> Optional[str]:
    return get_store().read_text(path, encoding=encoding, default=default)


def write_text(path: str, text: str, encoding: str = DEFAULT_ENCODING) -> None:
    get_store().write_text(path, text, encoding=encoding)


def read_json(path: str, encoding: str = DEFAULT_ENCODING, default: Optional[Any] = None) -> Optional[Any]:
    return get_store().read_json(path, encoding=encoding, default=default)


def write_json(path: str, obj: Any, encoding: str = DEFAULT_ENCODING, indent: int = 2) -> None:
    get_store().write_json(path, obj, encoding=encoding, indent=indent)


def exists(path: str) -> bool:
    return get_store().exists(path)


def list_dir(path: str) -> List[str]:
    return get_store().list_dir(path)


def make_dirs(path: str) -> None:
    get_store().make_dirs(path)


def delete(path: str) -> bool:
    return get_store().delete(path)


def delete_tree(path: str) -> bool:
    return get_store().delete_tree(path)


def copy(src: str, dst: str) -> None:
    get_store().copy(src, dst)
