# -*- coding: utf-8 -*-
"""请求级资源缓存：保证同一请求内同一资源键拿到同一个实例。

背景
----
全局 LRU 缓存（如 MemoryManager / TrackingManager / TruthFileManager）在容量
满时会淘汰最旧项。若一个请求处理过程中发生淘汰，同一请求再次获取同一项目
就会 ``new`` 出一个新实例——出现「一个请求两个 manager」，请求内先写入的
状态与后拿到的实例不一致。

设计
----
* 每个请求通过 ``ContextVar`` 持有一份私有 dict，对同一 ``cache_key`` 永久
  命中请求内实例（强引用），不受全局 LRU 淘汰影响。
* 全局 ``OrderedDict`` 仍负责跨请求复用与淘汰，只解决「热点项目重复加载」。
* 两级职责分离：请求内一致性 → request cache；跨请求内存上限 → global LRU。

本模块只依赖标准库，便于在无 FastAPI 环境下做回归测试。
"""
from contextvars import ContextVar
from threading import RLock
from typing import Any, Callable, Dict, Optional

_request_cache: ContextVar[Optional[Dict[str, Any]]] = ContextVar(
    "opennovel_request_resource_cache", default=None
)

# 保护全局 LRU 的组合操作（hit-then-move / create-then-evict），GIL 不足以覆盖
_cache_lock = RLock()


def get_request_cache() -> Dict[str, Any]:
    """返回当前请求私有的缓存字典（首次访问时惰性创建）。"""
    cache = _request_cache.get()
    if cache is None:
        cache = {}
        _request_cache.set(cache)
    return cache


def set_request_cache(cache: Optional[Dict[str, Any]]):
    """替换当前请求的缓存，返回可用于 :func:`reset_request_cache` 的 Token。"""
    return _request_cache.set(cache)


def reset_request_cache(token) -> None:
    """把请求缓存恢复到 :func:`set_request_cache` 之前的状态。"""
    _request_cache.reset(token)


def get_or_create(
    cache_key: Any,
    global_cache,
    project_id: str,
    factory: Callable[[], Any],
    max_entries: int = 50,
):
    """请求内单例 + 全局 LRU。

    同一请求内 ``cache_key`` 命中时直接返回请求内实例；即使该实例已被全局
    LRU 淘汰也照样返回，从而杜绝「一个请求两个实例」。未命中时先查全局
    LRU，仍无则由 ``factory`` 创建并写回，超限淘汰最旧项。
    """
    request_cache = get_request_cache()
    if cache_key in request_cache:
        return request_cache[cache_key]

    with _cache_lock:
        if project_id in global_cache:
            manager = global_cache[project_id]
            global_cache.move_to_end(project_id)
        else:
            manager = factory()
            global_cache[project_id] = manager
            while len(global_cache) > max_entries:
                global_cache.popitem(last=False)

    request_cache[cache_key] = manager
    return manager
