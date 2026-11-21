# -*- coding: utf-8 -*-
"""请求/任务级用量归属上下文（P0-6 模型网关）。

- Web 请求：AuthMiddleware 鉴权后绑定 user_id / project_id
- worker：任务执行前按 job.owner_id / job.project_id 绑定
- CLI / 脚本：无绑定时归属 global
"""
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Iterator, Optional

_user_id: ContextVar[Optional[str]] = ContextVar("usage_user_id", default=None)
_project_id: ContextVar[Optional[str]] = ContextVar("usage_project_id", default=None)


def current_user_id() -> Optional[str]:
    return _user_id.get()


def current_project_id() -> Optional[str]:
    return _project_id.get()


def set_project(project_id: Optional[str]) -> None:
    """业务层加载项目后同步用量归属（同一请求上下文内）。"""
    _project_id.set(project_id)


def bind(user_id: Optional[str] = None, project_id: Optional[str] = None):
    """返回 (user_token, project_token)，调用方在 finally 里 reset。"""
    return _user_id.set(user_id), _project_id.set(project_id)


def reset(tokens) -> None:
    try:
        user_token, project_token = tokens
        _user_id.reset(user_token)
        _project_id.reset(project_token)
    except Exception:  # noqa: BLE001
        pass


@contextmanager
def scope(user_id: Optional[str] = None, project_id: Optional[str] = None) -> Iterator[None]:
    tokens = bind(user_id, project_id)
    try:
        yield
    finally:
        reset(tokens)
