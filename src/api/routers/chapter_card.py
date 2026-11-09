# -*- coding: utf-8 -*-
"""章节卡路由：让作者在界面里写「本章该写什么 / 不许写什么」。

卡片本身是纯数据（`projects/<id>/章节卡/卷N/第NNN章.json`），
`/auto-chapter` 在未显式传 outline 时直接读它；显式传了也仍会附加禁写项。
"""
import os
from typing import Any, Dict

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from src.api.deps import project_manager, _validate_project_id, require_auth
from src.core.chapter_card import (
    CARD_ROOT, load_card, save_card, compose_outline,
)

router = APIRouter(tags=["章节卡"])


class ChapterCardBody(BaseModel):
    card: Dict[str, Any]


def _require_project_dir(project_id: str) -> str:
    pid = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, pid)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    return project_dir


def _rel_path(volume: int, chapter: int) -> str:
    return os.path.join(CARD_ROOT, f"卷{volume}", f"第{chapter:03d}章.json")


@router.get("/projects/{project_id}/chapter-card/{volume}/{chapter}")
async def get_chapter_card(project_id: str, volume: int, chapter: int,
                           user: dict = Depends(require_auth)):
    project_dir = _require_project_dir(project_id)
    try:
        card = load_card(project_dir, volume, chapter)
    except Exception as e:
        # 解析失败不能当成"没有卡片"：否则作者会以为自己写的内容没了
        raise HTTPException(status_code=500, detail=f"章节卡解析失败：{e}")
    return {
        "success": True,
        "exists": card is not None,
        "path": _rel_path(volume, chapter),
        "card": card,
        "outline_preview": compose_outline(card) if card else "",
    }


@router.put("/projects/{project_id}/chapter-card/{volume}/{chapter}")
async def put_chapter_card(project_id: str, volume: int, chapter: int,
                           body: ChapterCardBody,
                           user: dict = Depends(require_auth)):
    project_dir = _require_project_dir(project_id)
    try:
        card = save_card(project_dir, volume, chapter, body.card)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"章节卡保存失败：{e}")
    return {
        "success": True,
        "path": _rel_path(volume, chapter),
        "card": card,
        "outline_preview": compose_outline(card),
    }
