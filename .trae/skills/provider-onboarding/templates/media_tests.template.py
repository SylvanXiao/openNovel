# -*- coding: utf-8 -*-
"""
媒体生成服务测试模板（fake aiohttp session，不打真实网络）
===========================================================
复制为 tests/test_media_generator.py（或 tests/test_<provider>_media.py）。
覆盖：happy path、上游非 200、参数约束、缺 key（用 monkeypatch 删环境里的 key）。
注：本仓库 pytest.ini 已设 asyncio_mode = auto，@pytest.mark.asyncio 可省略。
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.core.media_generator import MediaGenerator, MediaError


# ---------- fakes ----------

class FakeResponse:
    def __init__(self, status=200, payload=None):
        self.status = status
        self._payload = payload if payload is not None else {}

    async def json(self):
        return self._payload


class _Ctx:
    def __init__(self, resp):
        self._resp = resp

    async def __aenter__(self):
        return self._resp

    async def __aexit__(self, *args):
        return False


class FakeSession:
    """按脚本返回 (status, payload)，记录调用。"""

    def __init__(self, post_script=(), get_script=()):
        self.post = list(post_script)
        self.get = list(get_script)
        self.calls = []

    def post(self, url, json=None, headers=None):
        self.calls.append(("post", url, json, headers))
        status, payload = self.post.pop(0)
        return _Ctx(FakeResponse(status, payload))

    def get(self, url, headers=None):
        self.calls.append(("get", url, None, headers))
        status, payload = self.get.pop(0)
        return _Ctx(FakeResponse(status, payload))


def make_gen(**kw):
    kw.setdefault("api_key", "test-key")
    return MediaGenerator(**kw)


# ---------- 图像 ----------

async def test_generate_image_ok():
    session = FakeSession(post_script=[(200, {"data": [{"url": "https://x/i.png"}]})])
    out = await make_gen(session=session).generate_image("一只猫")
    assert out["url"] == "https://x/i.png"
    # 断言请求落到正确端点/鉴权
    method, url, payload, headers = session.calls[0]
    assert method == "post" and url.endswith("/images/generations")
    assert headers["Authorization"] == "Bearer test-key"


async def test_generate_image_upstream_error():
    session = FakeSession(post_script=[(401, {"error": "bad key"})])
    with pytest.raises(MediaError):
        await make_gen(session=session).generate_image("x")


# ---------- 视频（建任务 + 轮询） ----------

async def test_video_create_then_poll():
    session = FakeSession(
        post_script=[(200, {"video_id": "v1"})],
        get_script=[(200, {"status": "completed", "url": "https://x/v.mp4"})],
    )
    gen = make_gen(session=session)
    created = await gen.create_video("群山")
    assert created["video_id"] == "v1"
    status = await gen.get_video_status("v1")
    assert status["status"] == "completed"
    assert status["video_url"] == "https://x/v.mp4"


async def test_video_upstream_error():
    session = FakeSession(get_script=[(500, {"error": "boom"})])
    with pytest.raises(MediaError):
        await make_gen(session=session).get_video_status("v1")


# ---------- 鉴权缺失 ----------

async def test_missing_key_raises(monkeypatch):
    monkeypatch.delenv("PROVIDER_API_KEY", raising=False)  # 避免环境里的 key 干扰
    session = FakeSession(post_script=[(200, {"data": [{"url": "u"}]})])
    gen = MediaGenerator(api_key="", session=session)
    assert gen.configured is False
    with pytest.raises(MediaError):
        await gen.generate_image("x")
    assert session.calls == []  # 未发出请求
