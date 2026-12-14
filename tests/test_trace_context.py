# -*- coding: utf-8 -*-
"""trace_id 请求链路：W3C 格式、注入、透传、隔离与日志关联。"""
import logging
import re

from src.core import trace_context as tc


TRACE_ID_RE = re.compile(r"^[0-9a-f]{32}$")
SPAN_ID_RE = re.compile(r"^[0-9a-f]{16}$")


def test_parse_traceparent_valid():
    trace_id, span_id = tc.parse_traceparent(
        "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01"
    )
    assert trace_id == "0af7651916cd43dd8448eb211c80319c"
    assert span_id == "b7ad6b7169203331"


def test_parse_traceparent_rejects_invalid():
    invalid = [
        None,
        "",
        "01-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01",  # 非 00 版本
        "ff-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01",  # 保留版本
        "00-00000000000000000000000000000000-b7ad6b7169203331-01",  # 全 0 trace
        "00-0af7651916cd43dd8448eb211c80319c-0000000000000000-01",  # 全 0 span
        "00-0AF7651916CD43DD8448EB211C80319C-b7ad6b7169203331-01",  # 必须小写
        "00-short-b7ad6b7169203331-01",
        "garbage",
    ]
    for value in invalid:
        assert tc.parse_traceparent(value) == (None, None), value


def test_bind_and_reset_headers():
    ctx = tc.bind({})
    try:
        assert TRACE_ID_RE.fullmatch(ctx.trace_id)
        assert SPAN_ID_RE.fullmatch(ctx.span_id)
        assert ctx.trace_id != "0" * 32
        assert ctx.span_id != "0" * 16
        headers = ctx.response_headers()
        assert headers["X-Trace-Id"] == ctx.trace_id
        assert headers["traceparent"] == (
            f"00-{ctx.trace_id}-{ctx.span_id}-01"
        )
        assert tc.parse_traceparent(headers["traceparent"])[0] == ctx.trace_id
    finally:
        ctx.reset()
    assert tc.get_trace_id() == "-"
    assert tc.current_traceparent() is None


def test_bind_reuses_valid_incoming_ids():
    incoming = "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01"
    ctx = tc.bind({"traceparent": incoming, "X-Trace-Id": "ignored"})
    try:
        assert ctx.trace_id == "0af7651916cd43dd8448eb211c80319c"
        assert ctx.span_id != "b7ad6b7169203331"  # 新 span，父 span 不复用
    finally:
        ctx.reset()


def test_bind_reuses_valid_x_trace_id_and_ignores_dirty():
    ctx = tc.bind({"X-Trace-Id": "ABCDEF0123456789ABCDEF0123456789"})
    try:
        assert ctx.trace_id == "abcdef0123456789abcdef0123456789"
    finally:
        ctx.reset()

    dirty = tc.bind({"traceparent": "bad", "X-Trace-Id": "0" * 32})
    try:
        assert TRACE_ID_RE.fullmatch(dirty.trace_id)
        assert dirty.trace_id != "0" * 32
    finally:
        dirty.reset()


def test_log_filter_injects_trace_fields():
    tc.install_log_filter()  # 幂等
    ctx = tc.bind({})
    try:
        # 用 root 上已安装的 filter 直接验证注入结果
        root_filters = [f for h in logging.getLogger().handlers
                        for f in h.filters if isinstance(f, tc.TraceIdFilter)]
        assert root_filters, "root logger 未安装 TraceIdFilter"
        record = logging.LogRecord("t", logging.INFO, __file__, 1, "msg", (), None)
        root_filters[0].filter(record)
        assert record.trace_id == ctx.trace_id
        assert record.span_id == ctx.span_id
    finally:
        ctx.reset()


def test_http_responses_carry_trace_headers(api_client):
    r1 = api_client.get("/health")
    r2 = api_client.get("/health")
    assert r1.status_code == r2.status_code == 200
    t1, t2 = r1.headers["X-Trace-Id"], r2.headers["X-Trace-Id"]
    assert TRACE_ID_RE.fullmatch(t1) and TRACE_ID_RE.fullmatch(t2)
    assert t1 != t2, "不同请求必须生成不同 trace_id"
    assert tc.parse_traceparent(r1.headers["traceparent"])[0] == t1
    assert tc.get_trace_id() == "-", "请求结束后上下文必须复位"


def test_http_reuses_incoming_trace_and_covers_auth_failure(api_client):
    incoming = "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01"
    r = api_client.get("/auth/me", headers={"traceparent": incoming})
    assert r.status_code == 401  # 公开路径之外的失败分支也要有 trace_id
    assert r.headers["X-Trace-Id"] == "0af7651916cd43dd8448eb211c80319c"


def test_http_ignores_dirty_trace_header(api_client):
    r = api_client.get("/health", headers={"X-Trace-Id": "not-a-trace-id"})
    assert TRACE_ID_RE.fullmatch(r.headers["X-Trace-Id"])
    assert r.headers["X-Trace-Id"] != "not-a-trace-id"
