# -*- coding: utf-8 -*-
"""请求链路标识（W3C Trace Context 兼容）。

设计取舍（开源盘点见 docs/OBSERVABILITY.md）：
- 采用 W3C Trace Context 标准格式，生成的 traceparent 可被 OpenTelemetry /
  Jaeger / Zipkin 等直接识别；只参考 OTel SDK 的语义，不引入 SDK 依赖。
- 当前诉求只是「请求 → 日志 → 响应」三者关联，不需要 span 树与 exporter，
  因此用标准库实现约百行的绑定层，避免给 CI / Docker 增加 4+ 依赖。
- ContextVar 保证并发请求（以及 BackgroundTasks 复制的 context）互不串号。

对外契约：
    入站  traceparent / X-Trace-Id  -> 复用（合法时）或新建 trace_id
    出站  X-Trace-Id / traceparent  -> 响应头，前端与日志可检索同一个 ID
    日志  %(trace_id)s / %(span_id)s -> 由 TraceIdFilter 注入
"""
from __future__ import annotations

import logging
import re
import secrets
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any, Mapping, Tuple

# version(2) - trace-id(32) - span-id(16) - flags(2)，全部小写 hex
_TRACEPARENT_RE = re.compile(
    r"^(?P<version>[0-9a-f]{2})-(?P<trace_id>[0-9a-f]{32})-"
    r"(?P<span_id>[0-9a-f]{16})-(?P<flags>[0-9a-f]{2})$"
)
_TRACE_ID_RE = re.compile(r"^[0-9a-f]{32}$")
_SPAN_ID_RE = re.compile(r"^[0-9a-f]{16}$")

_trace_id_ctx: ContextVar[str | None] = ContextVar("opennovel_trace_id", default=None)
_span_id_ctx: ContextVar[str | None] = ContextVar("opennovel_span_id", default=None)


def new_trace_id() -> str:
    """生成 16 字节、非零的 W3C trace-id。"""
    return secrets.token_hex(16)


def new_span_id() -> str:
    """生成 8 字节、非零的 W3C span-id。"""
    return secrets.token_hex(8)


def _is_valid_hex(value: str, pattern: re.Pattern[str]) -> bool:
    return bool(pattern.fullmatch(value or "")) and any(c != "0" for c in value)


def parse_traceparent(value: str | None) -> Tuple[str | None, str | None]:
    """解析 W3C traceparent；任何字段非法都按「未携带」处理。

    返回 (trace_id, parent_span_id)。parent_span_id 仅用于校验与日志语义，
    本服务为每个入站请求生成新的 span_id，不复用上游 span-id。
    """
    if not value:
        return None, None
    match = _TRACEPARENT_RE.fullmatch(value.strip())
    if not match:
        return None, None
    # 当前实现只支持 version 00；ff 是保留值，其他版本格式未定义，
    # 一律忽略整个头，避免把不同语义的版本误当成合法链路。
    if match.group("version") != "00":
        return None, None
    trace_id = match.group("trace_id")
    span_id = match.group("span_id")
    if not _is_valid_hex(trace_id, _TRACE_ID_RE):
        return None, None
    if not _is_valid_hex(span_id, _SPAN_ID_RE):
        return None, None
    return trace_id, span_id


def _header(headers: Mapping[str, Any], name: str) -> str | None:
    """兼容 Starlette Headers（大小写不敏感）与普通 dict。"""
    value = headers.get(name)
    if value is None and hasattr(headers, "get"):
        value = headers.get(name.lower()) or headers.get(name.upper())
    return str(value) if value is not None else None


@dataclass(frozen=True)
class TraceContext:
    """一次请求的链路标识；必须在 finally 中调用 reset()。"""

    trace_id: str
    span_id: str
    _trace_token: Any
    _span_token: Any

    @property
    def traceparent(self) -> str:
        return f"00-{self.trace_id}-{self.span_id}-01"

    def response_headers(self) -> dict[str, str]:
        """回写给调用方，前端报错时可直接报 trace_id 定位日志。"""
        return {"X-Trace-Id": self.trace_id, "traceparent": self.traceparent}

    def reset(self) -> None:
        _span_id_ctx.reset(self._span_token)
        _trace_id_ctx.reset(self._trace_token)


def bind(headers: Mapping[str, Any]) -> TraceContext:
    """从入站请求头建立请求级 trace 上下文。

    优先级：合法 traceparent > 合法 X-Trace-Id > 新建。
    上游传来的非法值一律忽略，不把脏数据写进日志与响应。
    """
    trace_id, _parent = parse_traceparent(_header(headers, "traceparent"))
    if trace_id is None:
        candidate = (_header(headers, "X-Trace-Id") or "").strip().lower()
        trace_id = candidate if _is_valid_hex(candidate, _TRACE_ID_RE) else new_trace_id()
    span_id = new_span_id()
    return TraceContext(
        trace_id=trace_id,
        span_id=span_id,
        _trace_token=_trace_id_ctx.set(trace_id),
        _span_token=_span_id_ctx.set(span_id),
    )


def get_trace_id() -> str:
    """当前请求的 trace-id；请求外返回 '-'，保证日志格式不缺失字段。"""
    return _trace_id_ctx.get() or "-"


def get_span_id() -> str:
    return _span_id_ctx.get() or "-"


def current_traceparent() -> str | None:
    """供出站 HTTP 调用透传；请求外返回 None。"""
    trace_id = _trace_id_ctx.get()
    span_id = _span_id_ctx.get()
    if not trace_id or not span_id:
        return None
    return f"00-{trace_id}-{span_id}-01"


class TraceIdFilter(logging.Filter):
    """把 trace_id / span_id 注入每条 LogRecord。"""

    def filter(self, record: logging.LogRecord) -> bool:
        record.trace_id = get_trace_id()
        record.span_id = get_span_id()
        return True


_installed_handlers: set[int] = set()


def install_log_filter() -> None:
    """幂等安装日志过滤器，覆盖 root / uvicorn 常用 logger 的 handler。"""
    loggers = [logging.getLogger()]
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        loggers.append(logging.getLogger(name))
    for logger_obj in loggers:
        for handler in logger_obj.handlers:
            key = id(handler)
            if key in _installed_handlers:
                continue
            handler.addFilter(TraceIdFilter())
            _installed_handlers.add(key)
