# -*- coding: utf-8 -*-
"""
写作辅助工具路由
卡文救星、灵感生成器、重复词检测、对话分析
"""
import os
import re
import logging
from typing import Optional, List, Dict
from collections import Counter

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from src.api.deps import project_manager, _validate_project_id, require_auth

router = APIRouter(tags=["写作辅助工具"])

logger = logging.getLogger(__name__)


@router.post("/projects/{project_id}/tools/stuck-helper")
async def stuck_helper(project_id: str, body: dict, user: dict = Depends(require_auth)):
    """卡文救星"""
    project_id = _validate_project_id(project_id)
    current_plot = body.get("current_plot", "")
    
    suggestions = [
        {
            "type": "引入新角色",
            "description": "突然出现一个神秘人物，带来新的冲突或机遇",
            "example": "就在主角不知如何是好时，一个黑衣人突然出现...",
        },
        {
            "type": "意外事件",
            "description": "发生突发事件，打断当前节奏，引入新剧情",
            "example": "突然，大地震动起来，远处传来一声巨响...",
        },
        {
            "type": "回忆杀",
            "description": "主角回忆过去的经历，呼应前文，埋下伏笔",
            "example": "看到这一幕，主角突然想起十年前的那个夜晚...",
        },
        {
            "type": "敌人出现",
            "description": "反派角色登场，制造危机感，推动剧情",
            "example": "就在这时，一阵阴笑声传来，\"没想到吧，我还活着！\"",
        },
        {
            "type": "获得奇遇",
            "description": "主角意外获得宝物/传承/信息，打破僵局",
            "example": "主角无意间触碰了石壁，一道金光突然射入他的脑海...",
        },
    ]
    
    return {
        "success": True,
        "current_plot": current_plot,
        "suggestions": suggestions,
    }


@router.post("/projects/{project_id}/tools/inspiration-generator")
async def inspiration_generator(project_id: str, body: dict, user: dict = Depends(require_auth)):
    """灵感生成器"""
    project_id = _validate_project_id(project_id)
    genre = body.get("genre", "玄幻")
    
    ideas = [
        "主角意外获得可以看到未来的能力",
        "主角发现自己是书中的人物，想要改变命运",
        "世界末日降临，主角带领人类寻找新家园",
        "主角穿越到游戏世界，必须通关才能回去",
        "主角获得轮回眼，可以看到前世今生",
        "主角发现自己的师傅是最终BOSS",
        "主角进入梦境世界，必须在梦中战斗",
        "主角获得时间暂停的能力",
    ]
    
    return {
        "success": True,
        "genre": genre,
        "ideas": ideas,
    }


@router.post("/projects/{project_id}/tools/repetition-detector")
async def repetition_detector(project_id: str, body: dict, user: dict = Depends(require_auth)):
    """重复词检测"""
    project_id = _validate_project_id(project_id)
    content = body.get("content", "")
    
    if not content:
        raise HTTPException(status_code=400, detail="缺少content参数")
    
    # 检测常用重复词
    common_words = ["然后", "非常", "突然", "觉得", "知道", "看到", "听到", "说道"]
    
    found = []
    for word in common_words:
        count = content.count(word)
        if count > 3:  # 出现3次以上才算重复
            found.append({
                "word": word,
                "count": count,
                "suggestion": f"「{word}」出现了{count}次，建议替换或删除部分",
            })
    
    found.sort(key=lambda x: x["count"], reverse=True)
    
    return {
        "success": True,
        "content_length": len(content),
        "repetition_found": len(found),
        "repetitions": found,
    }


@router.post("/projects/{project_id}/tools/dialogue-analyzer")
async def dialogue_analyzer(project_id: str, body: dict, user: dict = Depends(require_auth)):
    """对话占比分析"""
    project_id = _validate_project_id(project_id)
    content = body.get("content", "")
    
    if not content:
        raise HTTPException(status_code=400, detail="缺少content参数")
    
    # 统计对话（引号内的内容）
    dialogue_matches = re.findall(r'"[^"]*"|"[^"]*"|「[^」]*」', content)
    dialogue_chars = sum(len(m) for m in dialogue_matches)
    total_chars = len(content)
    
    dialogue_ratio = (dialogue_chars / total_chars * 100) if total_chars > 0 else 0
    
    # 判断对话比例是否合适
    if dialogue_ratio < 10:
        assessment = "对话偏少，建议增加角色互动"
    elif dialogue_ratio > 50:
        assessment = "对话偏多，建议增加描写和叙述"
    else:
        assessment = "对话比例适中"
    
    return {
        "success": True,
        "total_chars": total_chars,
        "dialogue_chars": dialogue_chars,
        "dialogue_ratio_percent": round(dialogue_ratio, 1),
        "dialogue_count": len(dialogue_matches),
        "assessment": assessment,
    }
