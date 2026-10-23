# -*- coding: utf-8 -*-
"""
网文设计工具路由
金手指设计器、反派设计器、爽点设计器、配角设计器
"""
import os
import logging
from typing import Optional, List, Dict

from fastapi import APIRouter, HTTPException, Depends

from src.api.deps import project_manager, _validate_project_id, require_auth

router = APIRouter(tags=["网文设计工具"])

logger = logging.getLogger(__name__)


@router.post("/projects/{project_id}/tools/cheat-designer")
async def cheat_designer(project_id: str, body: dict, user: dict = Depends(require_auth)):
    """金手指设计器"""
    project_id = _validate_project_id(project_id)
    genre = body.get("genre", "玄幻")
    
    cheats = [
        {
            "name": "系统流",
            "description": "主角获得系统，完成任务获得奖励",
            "pros": "节奏快，爽点密集",
            "cons": "容易套路化",
        },
        {
            "name": "重生流",
            "description": "主角带着前世记忆重生",
            "pros": "信息差优势，布局精彩",
            "cons": "容易上帝视角",
        },
        {
            "name": "传承流",
            "description": "主角获得上古强者传承",
            "pros": "设定宏大，成长清晰",
            "cons": "成长线固定",
        },
        {
            "name": "捡漏流",
            "description": "主角运气极好，总能捡到宝贝",
            "pros": "充满惊喜感",
            "cons": "逻辑容易崩",
        },
    ]
    
    return {"success": True, "genre": genre, "cheat_types": cheats}


@router.post("/projects/{project_id}/tools/villain-designer")
async def villain_designer(project_id: str, body: dict, user: dict = Depends(require_auth)):
    """反派设计器"""
    project_id = _validate_project_id(project_id)
    
    villains = [
        {
            "type": "嫉妒型反派",
            "motivation": "嫉妒主角的天赋/机遇",
            "behavior": "处处针对主角，暗中使坏",
            "ending": "被主角打脸，身败名裂",
        },
        {
            "type": "野心型反派",
            "motivation": "想要称霸世界/夺取权力",
            "behavior": "大阴谋家，步步为营",
            "ending": "阴谋败露，被主角击败",
        },
        {
            "type": "信念型反派",
            "motivation": "认为自己是对的，和主角理念冲突",
            "behavior": "立场坚定，实力强大",
            "ending": "最终被主角说服或击败",
        },
        {
            "type": "小丑型反派",
            "motivation": "纯粹的恶，享受破坏",
            "behavior": "疯狂变态，不择手段",
            "ending": "被主角消灭，正义伸张",
        },
    ]
    
    return {"success": True, "villain_types": villains}


@router.post("/projects/{project_id}/tools/cool-point-designer")
async def cool_point_designer(project_id: str, body: dict, user: dict = Depends(require_auth)):
    """爽点设计器"""
    project_id = _validate_project_id(project_id)
    
    cool_points = [
        {
            "type": "打脸爽点",
            "description": "被看不起后展现实力，震惊众人",
            "frequency": "每3-5章一个",
            "intensity": "高",
        },
        {
            "type": "升级爽点",
            "description": "突破境界，实力大增",
            "frequency": "每10章一个大突破",
            "intensity": "极高",
        },
        {
            "type": "获得宝物爽点",
            "description": "获得神器/秘籍/传承",
            "frequency": "每5-8章一个",
            "intensity": "中高",
        },
        {
            "type": "美女青睐爽点",
            "description": "女主/女配对主角产生好感",
            "frequency": "穿插进行",
            "intensity": "中",
        },
        {
            "type": "身份揭秘爽点",
            "description": "主角真实身份曝光，震惊所有人",
            "frequency": "每卷一个大揭秘",
            "intensity": "极高",
        },
    ]
    
    return {"success": True, "cool_points": cool_points}


@router.post("/projects/{project_id}/tools/supporting-character-designer")
async def supporting_character_designer(project_id: str, body: dict, user: dict = Depends(require_auth)):
    """配角设计器"""
    project_id = _validate_project_id(project_id)
    
    characters = [
        {
            "type": "忠诚兄弟型",
            "personality": "豪爽仗义，对主角绝对忠诚",
            "role": "主角的左膀右臂，搞笑担当",
            "examples": "西游记-猪八戒，隋唐演义-程咬金",
        },
        {
            "type": "傲娇师妹型",
            "personality": "嘴硬心软，一开始看不起主角后来喜欢",
            "role": "感情线副CP，成长线",
            "examples": "各类修仙文常见师妹角色",
        },
        {
            "type": "神秘导师型",
            "personality": "高深莫测，关键时刻指点主角",
            "role": "引导主角，交代世界观",
            "examples": "倚天屠龙记-张三丰",
        },
        {
            "type": "搞笑担当型",
            "personality": "逗比搞笑，调节气氛",
            "role": "缓解紧张，增加趣味性",
            "examples": "盗墓笔记-王胖子",
        },
    ]
    
    return {"success": True, "supporting_types": characters}
