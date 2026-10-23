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
from src.core.ai_client import call_ai_with_fallback

router = APIRouter(tags=["简介与标题"])

logger = logging.getLogger(__name__)


def fallback_intro(genre: str, protagonist: str, setting: str, hook: str):
    """降级：模板简介"""
    return [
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


@router.post("/projects/{project_id}/intro/generate")
async def generate_intro(project_id: str, body: dict, user: dict = Depends(require_auth)):
    """生成小说简介"""
    project_id = _validate_project_id(project_id)
    
    genre = body.get("genre", "玄幻")
    protagonist = body.get("protagonist", "主角")
    setting = body.get("setting", "修炼世界")
    hook = body.get("hook", "逆袭崛起")
    
    prompt = f"""请为一本{genre}小说生成3种不同风格的简介，每种风格100字左右。
    主角：{protagonist}
    世界观：{setting}
    核心卖点：{hook}
    
    请按以下格式输出：
    【经典版】
    简介内容...
    
    【悬念版】
    简介内容...
    
    【爽文版】
    简介内容...
    """
    
    def fallback():
        return fallback_intro(genre, protagonist, setting, hook)
    
    ai_result, is_ai = await call_ai_with_fallback(prompt, fallback, max_tokens=600)
    
    # 如果是AI生成，解析结果
    intros = []
    if is_ai:
        # 简单解析AI返回
        import re
        styles = ["经典版", "悬念版", "爽文版"]
        for i, style in enumerate(styles):
            # 尝试提取对应风格的简介
            pattern = rf"【{style}】\s*(.*?)(?=【|$)"
            match = re.search(pattern, ai_result, re.DOTALL)
            if match:
                content = match.group(1).strip()
                intros.append({"style": style, "content": content})
            else:
                # 找不到就用模板补
                intros.append(fallback_intro(genre, protagonist, setting, hook)[i])
    else:
        intros = ai_result
    
    return {
        "success": True,
        "genre": genre,
        "intros": intros,
        "ai_generated": is_ai,
    }


def fallback_chapter_title(chapter_num: int, plot: str, genre: str):
    """降级：模板章节标题"""
    return [
        f"第{chapter_num}章 {plot[:10] or '初入江湖'}",
        f"第{chapter_num}章 风起云涌",
        f"第{chapter_num}章 意外之喜",
        f"第{chapter_num}章 危机降临",
        f"第{chapter_num}章 突破！",
    ]


@router.post("/projects/{project_id}/chapter-title/generate")
async def generate_chapter_title(project_id: str, body: dict, user: dict = Depends(require_auth)):
    """生成章节标题建议"""
    project_id = _validate_project_id(project_id)
    
    chapter_num = body.get("chapter", 1)
    plot = body.get("plot", "")
    genre = body.get("genre", "玄幻")
    
    prompt = f"""请为第{chapter_num}章生成5个吸引人的章节标题。
    类型：{genre}
    本章剧情：{plot or '（请根据书名和类型自行发挥）'}
    
    请直接输出标题列表，每行一个，不要序号，不要解释。
    """
    
    def fallback():
        return fallback_chapter_title(chapter_num, plot, genre)
    
    ai_result, is_ai = await call_ai_with_fallback(prompt, fallback, max_tokens=200)
    
    titles = []
    if is_ai:
        lines = [line.strip() for line in ai_result.strip().split('\n') if line.strip()]
        for i, line in enumerate(lines[:5]):
            line = line.lstrip('0123456789.、) 】')
            titles.append(f"第{chapter_num}章 {line}")
        # 不够就补
        while len(titles) < 5:
            titles.extend(fallback_chapter_title(chapter_num, plot, genre))
            break
    else:
        titles = ai_result
    
    return {
        "success": True,
        "chapter": chapter_num,
        "suggestions": titles,
        "ai_generated": is_ai,
    }
