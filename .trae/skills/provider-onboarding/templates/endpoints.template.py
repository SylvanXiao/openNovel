# -*- coding: utf-8 -*-
"""
FastAPI 端点模板（把内容挂进 src/api/main.py）
==============================================
替换 <PROVIDER> / <PROVIDER>_API_KEY 占位符。约定：
- 未配置 key  → HTTP 400（明确文案）
- 上游失败    → HTTP 502（透传 MediaError）
- 异步任务    → 返回 task id + 客户端轮询用的 poll_path

顶部需：
    from src.core.media_generator import MediaGenerator, MediaError
    media_generator = MediaGenerator()   # 全局实例（放在 model_manager 附近）
并复用已有的 _validate_project_id / require_auth。
"""
from fastapi import Depends, HTTPException
from pydantic import BaseModel
from typing import Optional, List


class GenerateImageRequest(BaseModel):
    prompt: str
    size: str = "2K"
    ratio: str = "1:1"
    image: Optional[List[str]] = None     # 参考图（公网 URL / Data URI），用于图生图/多图
    return_base64: bool = False


class GenerateVideoRequest(BaseModel):
    prompt: str
    mode: str = "text"                    # text / keyframe / reference（按厂商）
    seconds: str = "5"
    aspect_ratio: str = "16:9"
    images: Optional[List[str]] = None
    audios: Optional[List[str]] = None


@app.post("/projects/{project_id}/generate-image")
async def generate_image(project_id: str, request: GenerateImageRequest,
                         user: dict = Depends(require_auth)):
    """调用 <PROVIDER> 图像模型（同步）。"""
    _validate_project_id(project_id)
    if not media_generator.configured:
        raise HTTPException(status_code=400, detail="<PROVIDER>_API_KEY 未配置，无法生成图像")
    try:
        result = await media_generator.generate_image(
            prompt=request.prompt, size=request.size, ratio=request.ratio,
            image=request.image, return_base64=request.return_base64,
        )
    except MediaError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return {"success": True, **result}


@app.post("/projects/{project_id}/generate-video")
async def generate_video(project_id: str, request: GenerateVideoRequest,
                         user: dict = Depends(require_auth)):
    """创建 <PROVIDER> 视频任务（异步）。返回 video_id + poll_path。"""
    _validate_project_id(project_id)
    if not media_generator.configured:
        raise HTTPException(status_code=400, detail="<PROVIDER>_API_KEY 未配置，无法生成视频")
    try:
        result = await media_generator.create_video(
            prompt=request.prompt, mode=request.mode, seconds=request.seconds,
            aspect_ratio=request.aspect_ratio, images=request.images, audios=request.audios,
        )
    except MediaError as e:
        raise HTTPException(status_code=502, detail=str(e))

    resp = {"success": True, **result}
    if result.get("video_id"):
        resp["poll_path"] = f"/projects/{project_id}/video-status/{result['video_id']}"
    return resp


@app.get("/projects/{project_id}/video-status/{video_id}")
async def video_status(project_id: str, video_id: str, user: dict = Depends(require_auth)):
    """查询视频任务；status=completed 时返回视频 URL。"""
    _validate_project_id(project_id)
    if not media_generator.configured:
        raise HTTPException(status_code=400, detail="<PROVIDER>_API_KEY 未配置")
    try:
        result = await media_generator.get_video_status(video_id)
    except MediaError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return {"success": True, **result}
