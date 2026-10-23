# -*- coding: utf-8 -*-
"""
小说简介生成路由
自动生成小说简介和章节标题
"""
import os
import logging
from typing import Optional, List, Dict

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from src.api.deps import project_manager, _validate_project_id, require_auth

router = APIRouter(tags=["简介与标题"])

logger = logging.getLogger(__name__)


@router.post("/projects/{project_id}/intro/generate")
async def generate_intro(project_id: str, body: dict, user: dict = Depends(require_auth)):
    """生成小说简介"""
    project_id = _validate_project_id(project_id)
    
    genre = body.get("genre", "玄幻")
    protagonist = body.get("protagonist", "主角")
    setting = body.get("setting", "修炼世界")
    hook = body.get("hook", "逆袭崛起")
    
    # 生成不同风格的简介
    intros = [
        {
            "style": "经典版",
            "content": f"{protagonist}本是一个平凡少年，却意外踏入{setting}。从那一刻起，他的命运彻底改变。凭借着坚韧的意志和逆天的机缘，他一步步踏上巅峰，成为万众瞩目的存在！",
        },
        {
            "style": "悬念版",
            "content": f"当{protagonist}睁开眼时，发现自己身处一个完全陌生的世界。这里强者为尊，弱者如草芥。他不知道自己为何来到这里，只知道——必须活下去！而活下去的代价，是变得更强！",
        },
        {
            "style": "爽文版",
            "content": f"{hook}！{protagonist}获得逆天传承，从此开启无敌之路！什么天才妖孽，什么世家大族，在他面前统统不够看！女神倒贴，神器随便捡，这一世，我命由我不由天！",
        },
    ]
    
    return {
        "success": True,
        "genre": genre,
        "intros": intros,
    }


@router.post("/projects/{project_id}/chapter-title/generate")
async def generate_chapter_title(project_id: str, body: dict, user: dict = Depends(require_auth)):
    """生成章节标题建议"""
    project_id = _validate_project_id(project_id)
    
    chapter_num = body.get("chapter", 1)
    plot = body.get("plot", "")
    genre = body.get("genre", "玄幻")
    
    # 生成标题建议
    titles = [
        f"第{chapter_num}章 {plot[:10] or '初入江湖'}",
        f"第{chapter_num}章 风起云涌",
        f"第{chapter_num}章 意外之喜",
        f"第{chapter_num}章 危机降临",
        f"第{chapter_num}章 突破！",
    ]
    
    return {
        "success": True,
        "chapter": chapter_num,
        "suggestions": titles,
    }
