# -*- coding: utf-8 -*-
"""章节健康 / 状态聚合路由。

- ``GET /projects/{id}/chapter-health``：全书逐章状态与问题聚合（P0-5 目录健康视图）
- ``GET /projects/{id}/chapter-status/{vol}/{ch}``：单章状态聚合（P0-3 章节头部状态条）

只读聚合，不写档案、不触发审校或发布。
"""
import os

from fastapi import APIRouter, Depends, HTTPException

from src.api.deps import (
    project_manager,
    _validate_project_id,
    require_auth,
    get_truth_manager,
)
from src.core import chapter_health

router = APIRouter(tags=["章节健康聚合"])


def _project_dir(project_id: str) -> str:
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.isdir(project_dir):
        raise HTTPException(status_code=404, detail="项目不存在")
    return project_dir


@router.get("/projects/{project_id}/chapter-health")
async def chapter_health_dashboard(
    project_id: str,
    platform: str = "fanqie",
    user: dict = Depends(require_auth),
):
    """全书目录健康聚合：逐章 flags、按卷分组、问题计数与缺号章。"""
    project_dir = _project_dir(project_id)
    try:
        truth = get_truth_manager(project_id)
    except Exception:
        truth = None
    return chapter_health.scan_project_health(
        project_dir=project_dir,
        project_id=project_id,
        truth=truth,
        platform=platform,
    )


@router.get("/projects/{project_id}/chapter-status/{volume}/{chapter}")
async def chapter_status(
    project_id: str,
    volume: int,
    chapter: int,
    platform: str = "fanqie",
    user: dict = Depends(require_auth),
):
    """单章状态聚合：正文状态、章节卡、评分、审校、摘要 stale、版本数、发布状态。"""
    project_dir = _project_dir(project_id)
    try:
        truth = get_truth_manager(project_id)
    except Exception:
        truth = None
    entry = chapter_health.chapter_status(
        project_dir=project_dir,
        project_id=project_id,
        vol=volume,
        ch=chapter,
        truth=truth,
        platform=platform,
    )
    if entry is None:
        raise HTTPException(status_code=404, detail="章节不存在")
    return {"success": True, "chapter": entry}
