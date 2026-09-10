# -*- coding: utf-8 -*-
"""
Agnes 媒体生成（图像 / 视频）测试

覆盖：
- 图像生成：URL 输出、Base64 输出、图生图（image 传入）、上游非 200 报错
- 视频任务创建：text / keyframe / reference 模式、video_id 提取、缺参校验、超限校验
- 视频状态查询：completed 取 URL、非 200 报错
- 未配置 AGNES_API_KEY 时拒绝调用
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.core.media_generator import MediaGenerator, MediaError


# ---------- 测试用 fakes ----------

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
    """记录调用并按脚本返回 (status, payload)。"""

    def __init__(self, post_script=(), get_script=()):
        self.post_script = list(post_script)
        self.get_script = list(get_script)
        self.calls = []

    def post(self, url, json=None, headers=None):
        self.calls.append(("post", url, json, headers))
        status, payload = self.post_script.pop(0)
        return _Ctx(FakeResponse(status, payload))

    def get(self, url, headers=None):
        self.calls.append(("get", url, None, headers))
        status, payload = self.get_script.pop(0)
        return _Ctx(FakeResponse(status, payload))


def make_gen(**kw):
    """构造一个带 AGNES_API_KEY 的 MediaGenerator。"""
    kw.setdefault("api_key", "test-key")
    return MediaGenerator(**kw)


# ---------- 图像 ----------

@pytest.mark.asyncio
async def test_generate_image_url():
    session = FakeSession(post_script=[
        (200, {"created": 1, "data": [{"url": "https://x/img.png"}]})
    ])
    gen = make_gen(session=session)
    out = await gen.generate_image("一只猫", size="2K", ratio="3:4")
    assert out["url"] == "https://x/img.png"
    assert out["model"] == "agnes-image-2.5-flash"
    # 请求落到正确端点
    method, url, payload, headers = session.calls[0]
    assert method == "post"
    assert url.endswith("/v1/images/generations")
    assert payload["model"] == "agnes-image-2.5-flash"
    assert payload["size"] == "2K" and payload["ratio"] == "3:4"
    assert headers["Authorization"] == "Bearer test-key"


@pytest.mark.asyncio
async def test_generate_image_base64_and_image_input():
    session = FakeSession(post_script=[
        (200, {"data": [{"b64_json": "AAABBB"}]})
    ])
    gen = make_gen(session=session)
    out = await gen.generate_image(
        "改成水彩风",
        image=["https://x/ref.jpg"],
        return_base64=True,
    )
    assert out["b64_json"] == "AAABBB"
    _, _, payload, _ = session.calls[0]
    assert payload["image"] == ["https://x/ref.jpg"]
    assert payload["return_base64"] is True


@pytest.mark.asyncio
async def test_generate_image_upstream_error():
    session = FakeSession(post_script=[(401, {"error": "invalid key"})])
    gen = make_gen(session=session)
    with pytest.raises(MediaError):
        await gen.generate_image("x")


@pytest.mark.asyncio
async def test_network_error_raises_media_error():
    """连接/DNS/超时等网络错误应转成 MediaError（端点侧 502），而非未捕获异常（500）。"""
    import aiohttp

    class FailingSession:
        def post(self, url, json=None, headers=None):
            raise aiohttp.ClientError("dns/conn fail")

    gen = make_gen(session=FailingSession())
    with pytest.raises(MediaError):
        await gen.generate_image("x")


@pytest.mark.asyncio
async def test_generate_image_multi_image_uses_2_1():
    """≥2 张输入图默认走 2.1-flash（多图版），单张/无图走 2.5-flash。"""
    # 多图 → 2.1
    s = FakeSession(post_script=[(200, {"data": [{"url": "u"}]})])
    out = await make_gen(session=s).generate_image("合成", image=["a.png", "b.png"])
    assert out["model"] == "agnes-image-2.1-flash"
    _, _, payload, _ = s.calls[0]
    assert payload["model"] == "agnes-image-2.1-flash"

    # 单图 → 2.5
    s2 = FakeSession(post_script=[(200, {"data": [{"url": "u"}]})])
    out2 = await make_gen(session=s2).generate_image("风格化", image=["a.png"])
    assert out2["model"] == "agnes-image-2.5-flash"

    # 无图（文生图）→ 2.5
    s3 = FakeSession(post_script=[(200, {"data": [{"url": "u"}]})])
    out3 = await make_gen(session=s3).generate_image("一只猫")
    assert out3["model"] == "agnes-image-2.5-flash"

    # 显式 model 覆盖优先
    s4 = FakeSession(post_script=[(200, {"data": [{"url": "u"}]})])
    out4 = await make_gen(session=s4).generate_image("合成", image=["a.png", "b.png"], model="agnes-image-2.5-flash")
    assert out4["model"] == "agnes-image-2.5-flash"


# ---------- 视频 ----------

@pytest.mark.asyncio
async def test_create_video_text_mode():
    session = FakeSession(post_script=[(200, {"video_id": "vid-1", "status": "pending"})])
    gen = make_gen(session=session)
    out = await gen.create_video("无人机掠过群山", mode="text", seconds="8")
    assert out["video_id"] == "vid-1"
    _, _, payload, _ = session.calls[0]
    assert payload["model"] == "agnes-video-2.5-flash"
    assert payload["mode"] == "text" and payload["size"] == "720P"
    assert payload["seconds"] == "8"
    assert session.calls[0][1].endswith("/v1/videos")


@pytest.mark.asyncio
async def test_create_video_keyframe_requires_frame():
    session = FakeSession()
    gen = make_gen(session=session)
    with pytest.raises(MediaError):
        await gen.create_video("转场", mode="keyframe")  # 缺 first/last_frame
    # 正常 keyframe
    session.post_script = [(200, {"id": "vid-2"})]
    out = await gen.create_video(
        "白天到黑夜", mode="keyframe",
        first_frame="https://x/day.jpg", last_frame="https://x/night.jpg",
    )
    # 兼容顶层 id 的 video_id 提取
    assert out["video_id"] == "vid-2"
    _, _, payload, _ = session.calls[0]
    assert payload["first_frame"] and payload["last_frame"]


@pytest.mark.asyncio
async def test_create_video_reference_limits():
    session = FakeSession()
    gen = make_gen(session=session)
    # 缺少 images/audios
    with pytest.raises(MediaError):
        await gen.create_video("x", mode="reference")
    # images 超 5 张
    with pytest.raises(MediaError):
        await gen.create_video("x", mode="reference", images=[f"u{i}" for i in range(6)])
    # 正常：images + audios
    session.post_script = [(200, {"data": [{"video_id": "vid-3"}]})]
    out = await gen.create_video(
        "结合角色", mode="reference",
        images=["a.png", "b.png"], audios=["t.mp3"],
    )
    assert out["video_id"] == "vid-3"


@pytest.mark.asyncio
async def test_get_video_status_completed():
    session = FakeSession(get_script=[(200, {"status": "completed", "url": "https://x/v.mp4"})])
    gen = make_gen(session=session)
    out = await gen.get_video_status("vid-1")
    assert out["status"] == "completed"
    assert out["video_url"] == "https://x/v.mp4"
    _, url, _, _ = session.calls[0]
    assert "/agnesapi?" in url
    assert "video_id=vid-1" in url
    assert "model_name=agnes-video-2.5-flash" in url


@pytest.mark.asyncio
async def test_get_video_status_upstream_error():
    session = FakeSession(get_script=[(500, {"error": "boom"})])
    gen = make_gen(session=session)
    with pytest.raises(MediaError):
        await gen.get_video_status("vid-x")


# ---------- 鉴权 ----------

@pytest.mark.asyncio
async def test_missing_key_raises(monkeypatch):
    monkeypatch.delenv("AGNES_API_KEY", raising=False)
    session = FakeSession(post_script=[(200, {"data": [{"url": "u"}]})])
    gen = MediaGenerator(api_key="", session=session)
    assert gen.configured is False
    with pytest.raises(MediaError):
        await gen.generate_image("x")
    # 未真正发出请求
    assert session.calls == []
