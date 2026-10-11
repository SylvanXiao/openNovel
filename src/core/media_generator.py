# -*- coding: utf-8 -*-
"""
Agnes 媒体生成服务

封装 Agnes AI 网关的两个生成能力（与 .trae/skills 下的 skill 文档对应）：
- agnes-image-2.5-flash：文生图 / 图生图 / 多图合成（同步，POST /v1/images/generations）
- agnes-video-2.5-flash：文生视频 / 关键帧 / 参考素材（异步任务，POST /v1/videos + GET /agnesapi）

两者共用 AGNES_API_KEY（Authorization: Bearer），直连 https://apihub.agnes-ai.com/v1。
"""
import os
import logging
from typing import Any, Dict, List, Optional


class MediaError(Exception):
    """媒体生成相关错误（鉴权缺失、上游 HTTP 非 200 等）"""


class MediaGenerator:
    """Agnes 图像 / 视频生成封装。

    用法：
    ```python
    gen = MediaGenerator()  # 从环境变量读取 AGNES_API_KEY
    img = await gen.generate_image("一只猫", size="2K", ratio="3:4")
    task = await gen.create_video("无人机掠过群山", mode="text", seconds="8")
    status = await gen.get_video_status(task["video_id"])
    ```
    """

    IMAGE_MODEL = "agnes-image-2.5-flash"
    IMAGE_MODEL_MULTI = "agnes-image-2.1-flash"  # 多图合成(≥2 输入图)专用，规避 2.5 在多图路径的 403 team_model_access_denied
    VIDEO_MODEL = "agnes-video-2.5-flash"
    DEFAULT_BASE_URL = "https://apihub.agnes-ai.com/v1"

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        session: Any = None,
    ):
        self.api_key = api_key or os.environ.get("AGNES_API_KEY", "")
        raw_base = base_url or os.environ.get("AGNES_BASE_URL") or self.DEFAULT_BASE_URL
        # 已知失效的旧网关域名 api.agnes.ai（2026-10 实测 DNS 无法解析，getaddrinfo failed）。
        # 若环境变量/显式参数仍指向它，回退到可用默认网关 apihub.agnes-ai.com，保证封面 AI 出图可用。
        if raw_base and "api.agnes.ai" in raw_base:
            logging.getLogger(__name__).warning(
                "AGNES_BASE_URL 指向失效网关 %s，已回退默认 %s", raw_base, self.DEFAULT_BASE_URL)
            raw_base = self.DEFAULT_BASE_URL
        self.base_url = raw_base.rstrip("/")
        # 注入的 aiohttp session（用于测试 mock）；为 None 时每次调用自建
        self._session = session

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def _root(self) -> str:
        """网关根地址（去掉末尾的 /v1）。状态查询走根下的 /agnesapi。"""
        root = self.base_url
        if root.endswith("/v1"):
            root = root[:-3]
        return root

    def _headers(self) -> Dict[str, str]:
        if not self.api_key:
            raise MediaError("AGNES_API_KEY 未配置，无法调用 Agnes 媒体生成")
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def _request(
        self,
        method: str,
        url: str,
        headers: Dict[str, str],
        payload: Optional[Dict[str, Any]] = None,
    ) -> tuple:
        """执行一次 HTTP 请求，返回 (status_code, json_body)。"""
        import asyncio
        import aiohttp

        if self._session is not None:
            try:
                return await self._do_request(self._session, method, url, headers, payload)
            except aiohttp.ClientError as e:
                raise MediaError(f"网络请求失败: {e}") from e
            except asyncio.TimeoutError as e:
                raise MediaError("请求超时") from e

        timeout = aiohttp.ClientTimeout(total=300, sock_read=120)
        try:
            async with aiohttp.ClientSession(timeout=timeout, trust_env=True) as session:
                return await self._do_request(session, method, url, headers, payload)
        except aiohttp.ClientError as e:
            raise MediaError(f"网络请求失败: {e}") from e
        except asyncio.TimeoutError as e:
            raise MediaError("请求超时") from e

    async def _do_request(
        self,
        session: Any,
        method: str,
        url: str,
        headers: Dict[str, str],
        payload: Optional[Dict[str, Any]],
    ) -> tuple:
        if method.lower() == "get":
            async with session.get(url, headers=headers) as resp:
                return resp.status, await resp.json()
        async with session.post(url, json=payload, headers=headers) as resp:
            return resp.status, await resp.json()

    # ========== 图像生成（agnes-image-2.5-flash） ==========

    async def generate_image(
        self,
        prompt: str,
        size: str = "2K",
        ratio: str = "1:1",
        image: Optional[List[str]] = None,
        return_base64: bool = False,
        response_format: Optional[str] = None,
        model: Optional[str] = None,
    ) -> Dict[str, Any]:
        """文生图 / 图生图 / 多图合成。

        Args:
            prompt: 生成或编辑指令
            size: 尺寸档 1K/2K/3K/4K
            ratio: 宽高比（1:1、16:9、9:16 等）
            image: 参考图列表（公网 URL 或 Data URI Base64）
            return_base64: True 时返回 b64_json 而非 URL
            response_format: 可选 "url"/"b64_json"（与 return_base64 二选一）
            model: 显式指定图像模型；缺省时按输入图数量自动选择
                   （≥2 张用 2.1-flash 多图版，否则 2.5-flash）

        Returns:
            {"url":..., "b64_json":..., "revised_prompt":..., "model":...}
        """
        # 多图合成(≥2 输入图)默认走 2.1-flash，规避 2.5 在多图路径的 403 team_model_access_denied
        chosen_model = model or (
            self.IMAGE_MODEL_MULTI if (image and len(image) >= 2) else self.IMAGE_MODEL
        )
        payload: Dict[str, Any] = {
            "model": chosen_model,
            "prompt": prompt,
            "size": size,
        }
        if ratio:
            payload["ratio"] = ratio
        if image:
            payload["image"] = image
        if return_base64:
            payload["return_base64"] = True
        if response_format:
            payload["extra_body"] = {"response_format": response_format}

        url = f"{self._root()}/v1/images/generations"
        status, data = await self._request("post", url, self._headers(), payload)
        if status != 200:
            raise MediaError(f"图像生成失败 HTTP {status}: {str(data)[:300]}")

        items = data.get("data") or []
        item = items[0] if items else {}
        return {
            "url": item.get("url"),
            "b64_json": item.get("b64_json"),
            "revised_prompt": item.get("revised_prompt"),
            "model": chosen_model,
        }

    # ========== 视频生成（agnes-video-2.5-flash，异步任务） ==========

    async def create_video(
        self,
        prompt: str,
        mode: str = "text",
        seconds: str = "5",
        aspect_ratio: str = "16:9",
        seed: Optional[int] = None,
        first_frame: Optional[str] = None,
        last_frame: Optional[str] = None,
        images: Optional[List[str]] = None,
        audios: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """创建视频生成任务（异步）。

        Args:
            mode: text / keyframe / reference
            seconds: 时长（"4"~"12"，默认 "5"）
            aspect_ratio: 宽高比
            seed: 随机种子
            first_frame/last_frame: keyframe 模式的首/末帧图 URL（至少一个）
            images/audios: reference 模式的参考素材（图≤5、音≤3）

        Returns:
            {"video_id":..., "task":<原始响应>, "model":..., "poll":查询说明}
        """
        if mode not in ("text", "keyframe", "reference"):
            raise MediaError(f"无效的 mode: {mode}（可选 text/keyframe/reference）")

        payload: Dict[str, Any] = {
            "model": self.VIDEO_MODEL,
            "prompt": prompt,
            "mode": mode,
            "seconds": str(seconds),
            "size": "720P",  # Flash 仅支持 720P，其他值返回 400
        }
        if aspect_ratio:
            payload["aspect_ratio"] = aspect_ratio
        if seed is not None:
            payload["seed"] = seed

        if mode == "keyframe":
            if not (first_frame or last_frame):
                raise MediaError("keyframe 模式需要 first_frame 或 last_frame 至少其一")
            if first_frame:
                payload["first_frame"] = first_frame
            if last_frame:
                payload["last_frame"] = last_frame
        elif mode == "reference":
            if not (images or audios):
                raise MediaError("reference 模式需要 images 或 audios 至少其一")
            if images:
                if len(images) > 5:
                    raise MediaError("images 最多 5 张")
                payload["images"] = images
            if audios:
                if len(audios) > 3:
                    raise MediaError("audios 最多 3 段")
                payload["audios"] = audios

        url = f"{self._root()}/v1/videos"
        status, data = await self._request("post", url, self._headers(), payload)
        if status != 200:
            raise MediaError(f"视频任务创建失败 HTTP {status}: {str(data)[:300]}")

        video_id = self._extract_video_id(data)
        return {
            "video_id": video_id,
            "task": data,
            "model": self.VIDEO_MODEL,
            "poll_hint": "轮询 GET /agnesapi?video_id=<VIDEO_ID>&model_name=agnes-video-2.5-flash，status=completed 时取视频 URL",
        }

    async def get_video_status(
        self,
        video_id: str,
        model_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """查询视频任务状态。

        Returns:
            {"video_id":..., "status":..., "video_url":..., "raw":<原始响应>}
        """
        if not video_id:
            raise MediaError("缺少 video_id")
        model_name = model_name or self.VIDEO_MODEL
        url = f"{self._root()}/agnesapi?video_id={video_id}&model_name={model_name}"
        status, data = await self._request("get", url, self._headers())
        if status != 200:
            raise MediaError(f"查询视频状态失败 HTTP {status}: {str(data)[:300]}")

        body = data if isinstance(data, dict) else {"data": data}
        nested = body.get("data") if isinstance(body.get("data"), dict) else {}
        video_url = (
            body.get("url")
            or body.get("video_url")
            or (nested or {}).get("url")
            or (nested or {}).get("video_url")
        )
        return {
            "video_id": video_id,
            "status": body.get("status") or nested.get("status"),
            "video_url": video_url,
            "error": body.get("error") or nested.get("error"),
            "raw": data,
        }

    @staticmethod
    def _extract_video_id(data: Any) -> Optional[str]:
        """从创建任务响应中尽力提取 video_id（兼容多种返回结构）。"""
        if not isinstance(data, dict):
            return None
        if data.get("video_id"):
            return data["video_id"]
        if data.get("id"):
            return str(data["id"])
        if data.get("task_id"):
            return data["task_id"]
        nested = data.get("data")
        if isinstance(nested, dict) and nested.get("video_id"):
            return nested["video_id"]
        if isinstance(nested, list) and nested and isinstance(nested[0], dict):
            return nested[0].get("video_id") or nested[0].get("id")
        return None
