# -*- coding: utf-8 -*-
"""
流式调用（SSE）测试

覆盖：
- OpenAI 兼容 SSE 增量解析
- Anthropic Messages API SSE 增量解析
- 请求构建（双协议 URL/Header/Body）
- 流式故障转移（首模型未出内容即失败 → 切换下一个）
- Anthropic 非流式响应解析
"""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.core.model_router import ModelInfo, ModelRouter, ModelStatus


# ---------- 测试用 fakes ----------

class FakeContent:
    """模拟 aiohttp StreamReader 的行迭代"""

    def __init__(self, lines):
        self._lines = [line.encode("utf-8") for line in lines]

    def __aiter__(self):
        return self

    async def __anext__(self):
        if not self._lines:
            raise StopAsyncIteration
        return self._lines.pop(0)


class FakeResponse:
    def __init__(self, status=200, lines=None, payload=None):
        self.status = status
        self.content = FakeContent(lines or [])
        self._payload = payload

    async def json(self):
        return self._payload

    async def text(self):
        return json.dumps(self._payload or {}, ensure_ascii=False)


class FakePostContext:
    def __init__(self, response):
        self.response = response

    async def __aenter__(self):
        return self.response

    async def __aexit__(self, *args):
        return False


class FakeSession:
    """根据请求 body 中的 model 字段返回预设响应"""

    def __init__(self, responder):
        self.responder = responder

    def post(self, url, **kwargs):
        body = kwargs.get("json") or {}
        return FakePostContext(self.responder(url, body))

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


@pytest.fixture
def router():
    """不加载真实配置的路由器，手动注入模型"""
    r = ModelRouter(config_path="__nonexistent__.json")
    r.models["openai-model"] = ModelInfo(
        name="openai-model",
        provider="openai",
        api_key="test-key",
        base_url="https://api.example.com/v1",
        status=ModelStatus.HEALTHY,
    )
    r.models["claude-model"] = ModelInfo(
        name="claude-model",
        provider="anthropic",
        api_key="test-ant-key",
        base_url="https://api.anthropic.com/v1",
        status=ModelStatus.HEALTHY,
    )
    r.models["bad-model"] = ModelInfo(
        name="bad-model",
        provider="openai",
        api_key="bad-key",
        base_url="https://api.example.com/v1",
        status=ModelStatus.HEALTHY,
    )
    return r


async def _collect(generator):
    """收完异步生成器的全部事件"""
    events = []
    async for event in generator:
        events.append(event)
    return events


# ---------- 请求构建 ----------

def test_build_openai_request(router):
    model = router.models["openai-model"]
    url, headers, body = router._build_http_request(
        model, "你好", max_tokens=100, stream=True
    )
    assert url == "https://api.example.com/v1/chat/completions"
    assert headers["Authorization"] == "Bearer test-key"
    assert body["model"] == "openai-model"
    assert body["max_tokens"] == 100
    assert body["stream"] is True
    assert body["messages"] == [{"role": "user", "content": "你好"}]


def test_build_anthropic_request(router):
    model = router.models["claude-model"]
    messages = [
        {"role": "system", "content": "你是写作助手"},
        {"role": "user", "content": "写一段开头"},
    ]
    url, headers, body = router._build_http_request(
        model, "", max_tokens=500, messages=messages, stream=True
    )
    assert url == "https://api.anthropic.com/v1/messages"
    assert headers["x-api-key"] == "test-ant-key"
    assert headers["anthropic-version"] == "2023-06-01"
    assert body["model"] == "claude-model"
    assert body["max_tokens"] == 500
    assert body["stream"] is True
    assert body["system"] == "你是写作助手"
    assert body["messages"] == [{"role": "user", "content": "写一段开头"}]


# ---------- OpenAI SSE 解析 ----------

@pytest.mark.asyncio
async def test_openai_sse_stream(router, monkeypatch):
    lines = [
        'data: {"choices":[{"delta":{"content":"你好"}}]}',
        'data: {"choices":[{"delta":{"content":"，世界"}}]}',
        'data: {"choices":[{"delta":{}}]}',
        'data: [DONE]',
    ]

    def fake_session_factory(*args, **kwargs):
        return FakeSession(lambda url, body: FakeResponse(status=200, lines=lines))

    monkeypatch.setattr(
        "src.core.model_router.aiohttp.ClientSession", fake_session_factory
    )

    events = await _collect(
        router.call_stream(preferred_model="openai-model", prompt="hi")
    )

    deltas = [e["content"] for e in events if e["type"] == "delta"]
    assert "".join(deltas) == "你好，世界"
    assert events[0]["type"] == "model"
    assert events[-1]["type"] == "done"


# ---------- Anthropic SSE 解析 ----------

@pytest.mark.asyncio
async def test_anthropic_sse_stream(router, monkeypatch):
    lines = [
        'event: message_start',
        'data: {"type":"message_start","message":{"id":"msg_1"}}',
        '',
        'event: content_block_delta',
        'data: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"夜色"}}',
        '',
        'event: content_block_delta',
        'data: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"深沉"}}',
        '',
        'event: message_stop',
        'data: {"type":"message_stop"}',
        '',
    ]

    def fake_session_factory(*args, **kwargs):
        return FakeSession(lambda url, body: FakeResponse(status=200, lines=lines))

    monkeypatch.setattr(
        "src.core.model_router.aiohttp.ClientSession", fake_session_factory
    )

    events = await _collect(
        router.call_stream(preferred_model="claude-model", prompt="hi")
    )

    deltas = [e["content"] for e in events if e["type"] == "delta"]
    assert "".join(deltas) == "夜色深沉"
    assert events[-1]["type"] == "done"


# ---------- 流式故障转移 ----------

@pytest.mark.asyncio
async def test_stream_fallback(router, monkeypatch):
    bad_lines = ['data: {"error":{"message":"rate limited"}}']

    def responder(url, body):
        if body.get("model") == "bad-model":
            return FakeResponse(status=429, lines=bad_lines)
        good_lines = [
            'data: {"choices":[{"delta":{"content":"兜底回复"}}]}',
            'data: [DONE]',
        ]
        return FakeResponse(status=200, lines=good_lines)

    monkeypatch.setattr(
        "src.core.model_router.aiohttp.ClientSession",
        lambda *a, **kw: FakeSession(responder),
    )

    events = await _collect(
        router.call_stream(preferred_model="bad-model", prompt="hi")
    )

    models_used = [e["model"] for e in events if e["type"] == "model"]
    assert "bad-model" in models_used
    assert "openai-model" in models_used or "claude-model" in models_used
    deltas = "".join(e["content"] for e in events if e["type"] == "delta")
    assert deltas == "兜底回复"
    assert events[-1]["type"] == "done"


# ---------- 非流式 Anthropic 响应 ----------

@pytest.mark.asyncio
async def test_non_stream_anthropic(router, monkeypatch):
    payload = {
        "id": "msg_1",
        "content": [
            {"type": "text", "text": "第一章"},
            {"type": "text", "text": "风起"},
        ],
    }

    monkeypatch.setattr(
        "src.core.model_router.aiohttp.ClientSession",
        lambda *a, **kw: FakeSession(
            lambda url, body: FakeResponse(status=200, payload=payload)
        ),
    )

    result = await router._call_model("claude-model", "写标题", 100)
    assert result["success"] is True
    assert result["content"] == "第一章风起"


# ---------- Claude 能力推断 ----------

def test_claude_capability_inference(router):
    assert "writing" in router._infer_capabilities("claude-3-5-sonnet-latest")
    assert "editing" in router._infer_capabilities("claude-3-opus")
    assert router._infer_complexity("claude-3-5-sonnet-latest").value == "complex"
    assert router._infer_context_window("claude-3-5-sonnet-latest") == 200000
