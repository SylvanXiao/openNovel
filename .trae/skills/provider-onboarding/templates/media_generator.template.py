# -*- coding: utf-8 -*-
"""
<PROVIDER> 媒体生成服务（模板）
================================
复制本文件为 src/core/media_generator.py（或 <provider>_media.py），
替换所有 <...> 占位符为厂商实际值，再在 src/core/__init__.py 导出。

已实现范例：OpenNovel 的 Agnes —— src/core/media_generator.py。

设计要点：
- __init__ 从环境变量读 key；session 可注入 → 单测用 fake 替换，不打真网络
- 同步媒体（图像类）：一次请求拿结果；非 200 抛 MediaError
- 异步媒体（视频类）：create_video 建任务 + get_video_status 轮询，绝不在请求里阻塞等结果
- 响应做防御式解析（task id 可能在顶层或嵌套）
- _root()：去掉 base_url 末尾 /v1，让非 /v1 的查询/轮询接口落在网关根
"""
import os
from typing import Any, Dict, Optional


class MediaError(Exception):
    """媒体生成错误（鉴权缺失 / 上游非 200 / 参数校验失败）"""


class MediaGenerator:
    IMAGE_MODEL = "<provider-image-model>"      # 图像模型名
    VIDEO_MODEL = "<provider-video-model>"      # 视频模型名
    BASE_URL = "https://<host>/v1"             # 网关 base_url（末尾可带 /v1）
    KEY_ENV = "<PROVIDER>_API_KEY"            # key 所在环境变量名

    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None, session: Any = None):
        self.api_key = api_key or os.environ.get(self.KEY_ENV, "")
        self.base_url = (base_url or os.environ.get(self.KEY_ENV + "_BASE_URL") or self.BASE_URL).rstrip("/")
        self._session = session  # 注入的 aiohttp session（测试用）

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def _root(self) -> str:
        """网关根地址（去掉末尾 /v1）。轮询/查询等挂在根下的接口用这里。"""
        root = self.base_url
        return root[:-3] if root.endswith("/v1") else root

    def _headers(self) -> Dict[str, str]:
        if not self.api_key:
            raise MediaError(f"{self.KEY_ENV} 未配置，无法调用 {self.KEY_ENV} 媒体生成")
        # OpenAI 兼容：Bearer。若厂商是 Anthropic 协议，改成 x-api-key + 版本头。
        return {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

    # ---------- HTTP 传输（可注入 session 以支持 mock） ----------
    async def _request(self, method: str, url: str, headers: Dict[str, str],
                       payload: Optional[Dict[str, Any]] = None) -> tuple:
        import aiohttp
        if self._session is not None:
            return await self._do(self._session, method, url, headers, payload)
        timeout = aiohttp.ClientTimeout(total=300, sock_read=120)
        async with aiohttp.ClientSession(timeout=timeout, trust_env=True) as session:
            return await self._do(session, method, url, headers, payload)

    async def _do(self, session: Any, method: str, url: str,
                  headers: Dict[str, str], payload: Optional[Dict[str, Any]]) -> tuple:
        if method.lower() == "get":
            async with session.get(url, headers=headers) as resp:
                return resp.status, await resp.json()
        async with session.post(url, json=payload, headers=headers) as resp:
            return resp.status, await resp.json()

    # ---------- 同步媒体（图像类）：一次请求拿结果 ----------
    async def generate_image(self, prompt: str, **params: Any) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"model": self.IMAGE_MODEL, "prompt": prompt}
        payload.update(self._image_params(params))  # 通用入参 → 厂商字段
        url = f"{self._root()}/v1/images/generations"   # ← 换成厂商实际端点
        status, data = await self._request("post", url, self._headers(), payload)
        if status != 200:
            raise MediaError(f"图像生成失败 HTTP {status}: {str(data)[:300]}")
        item = (data.get("data") or [{}])[0]
        return {"url": item.get("url"), "b64_json": item.get("b64_json"), "model": self.IMAGE_MODEL}

    def _image_params(self, p: Dict[str, Any]) -> Dict[str, Any]:
        """把通用入参映射为厂商字段，按需重写。"""
        out: Dict[str, Any] = {}
        for key in ("size", "ratio", "image", "return_base64"):
            if p.get(key) is not None:
                out[key] = p[key]
        return out

    # ---------- 异步媒体（视频类）：建任务 + 轮询 ----------
    async def create_video(self, prompt: str, mode: str = "text", **params: Any) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"model": self.VIDEO_MODEL, "prompt": prompt, "mode": mode}
        payload.update(self._video_params(params))
        url = f"{self._root()}/v1/videos"               # ← 换成厂商实际端点
        status, data = await self._request("post", url, self._headers(), payload)
        if status != 200:
            raise MediaError(f"视频任务创建失败 HTTP {status}: {str(data)[:300]}")
        return {"video_id": self._extract_id(data), "task": data, "model": self.VIDEO_MODEL}

    def _video_params(self, p: Dict[str, Any]) -> Dict[str, Any]:
        """映射视频参数并按厂商约束校验（数量上限、mode 必填项等），违规抛 MediaError。"""
        out: Dict[str, Any] = {}
        if p.get("seconds"):
            out["seconds"] = str(p["seconds"])
        if p.get("aspect_ratio"):
            out["aspect_ratio"] = p["aspect_ratio"]
        # 例：reference 模式 images ≤ N、audios ≤ M；超限 raise MediaError(...)
        return out

    async def get_video_status(self, video_id: str) -> Dict[str, Any]:
        """轮询视频任务；status=completed 时返回视频 URL。"""
        if not video_id:
            raise MediaError("缺少 video_id")
        # ← 换成厂商查询/轮询端点（注意可能不在 /v1 下，用 _root()）
        url = f"{self._root()}/<query>?video_id={video_id}&model_name={self.VIDEO_MODEL}"
        status, data = await self._request("get", url, self._headers())
        if status != 200:
            raise MediaError(f"查询视频状态失败 HTTP {status}: {str(data)[:300]}")
        body = data if isinstance(data, dict) else {"data": data}
        return {
            "video_id": video_id,
            "status": body.get("status"),
            "video_url": body.get("url") or body.get("video_url"),
            "error": body.get("error"),
            "raw": data,
        }

    @staticmethod
    def _extract_id(data: Any) -> Optional[str]:
        """从建任务响应中尽力提取 task id（兼容顶层 / 嵌套多种结构）。"""
        if not isinstance(data, dict):
            return None
        for key in ("video_id", "task_id", "id"):
            if data.get(key):
                return data[key] if isinstance(data[key], str) else str(data[key])
        nested = data.get("data")
        if isinstance(nested, dict):
            return nested.get("video_id") or nested.get("task_id") or nested.get("id")
        if isinstance(nested, list) and nested and isinstance(nested[0], dict):
            return nested[0].get("video_id") or nested[0].get("task_id") or nested[0].get("id")
        return None
