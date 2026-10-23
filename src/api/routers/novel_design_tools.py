# -*- coding: utf-8 -*-
"""
网文设计工具路由
金手指设计器、反派设计器、爽点设计器、配角设计器
"""
import os
import json
import logging
from typing import Optional, List, Dict

from fastapi import APIRouter, HTTPException, Depends

from src.api.deps import project_manager, _validate_project_id, require_auth
from src.core.ai_client import call_ai_with_fallback

router = APIRouter(tags=["网文设计工具"])

logger = logging.getLogger(__name__)


# ========== 降级模板 ==========

def fallback_cheat(genre: str):
    return [
        {"name": "系统流", "description": "主角获得系统，完成任务获得奖励", "pros": "节奏快，爽点密集", "cons": "容易套路化"},
        {"name": "重生流", "description": "主角带着前世记忆重生", "pros": "信息差优势，布局精彩", "cons": "容易上帝视角"},
        {"name": "传承流", "description": "主角获得上古强者传承", "pros": "设定宏大，成长清晰", "cons": "成长线固定"},
        {"name": "捡漏流", "description": "主角运气极好，总能捡到宝贝", "pros": "充满惊喜感", "cons": "逻辑容易崩"},
    ]

def fallback_villain(genre: str):
    return [
        {"type": "嫉妒型反派", "motivation": "嫉妒主角的天赋/机遇", "behavior": "处处针对主角，暗中使坏", "ending": "被主角打脸，身败名裂"},
        {"type": "野心型反派", "motivation": "想要称霸世界/夺取权力", "behavior": "大阴谋家，步步为营", "ending": "阴谋败露，被主角击败"},
        {"type": "信念型反派", "motivation": "认为自己是对的，和主角理念冲突", "behavior": "立场坚定，实力强大", "ending": "最终被主角说服或击败"},
        {"type": "小丑型反派", "motivation": "单纯为了坏而坏", "behavior": "搞笑又可恨，经常出糗", "ending": "被主角轻松解决"},
    ]

def fallback_cool_point(genre: str):
    return [
        {"name": "扮猪吃虎", "description": "主角隐藏实力，关键时刻爆发", "effect": "读者代入感强，爽感足", "frequency": "每3-5章一次"},
        {"name": "打脸装逼", "description": "被人看不起，结果实力打脸", "effect": "最经典爽点，永不过时", "frequency": "每章都可以有"},
        {"name": "越级挑战", "description": "主角打败比自己强很多的对手", "effect": "成长感强烈", "frequency": "每卷1-2次"},
        {"name": "捡漏奇遇", "description": "别人不要的东西，主角用了逆天", "effect": "惊喜感强", "frequency": "每10章一次"},
        {"name": "美女倒贴", "description": "高冷女神主动倒贴主角", "effect": "满足男性幻想", "frequency": "每5章一次"},
    ]

def fallback_supporting(genre: str):
    return [
        {"type": "忠诚兄弟", "name": "大汉", "role": "主角的第一个兄弟", "personality": "豪爽仗义，武力担当", "arc": "从普通人变成主角的左膀右臂"},
        {"type": "聪明智囊", "name": "书生", "role": "主角的军师", "personality": "足智多谋，算无遗策", "arc": "从落魄书生变成天下第一谋士"},
        {"type": "傲娇女主", "name": "大小姐", "role": "女主角", "personality": "高傲冷漠，逐渐被主角打动", "arc": "从看不起主角到深爱主角"},
        {"type": "搞笑担当", "name": "胖子", "role": "团队开心果", "personality": "贪财怕死但关键时刻靠得住", "arc": "从搞笑角色变成重要战力"},
    ]


# ========== API端点 ==========

@router.post("/projects/{project_id}/tools/cheat-designer")
async def cheat_designer(project_id: str, body: dict, user: dict = Depends(require_auth)):
    """金手指设计器"""
    project_id = _validate_project_id(project_id)
    genre = body.get("genre", "玄幻")
    
    prompt = f"""请为{genre}小说设计4种不同的金手指（主角的特殊能力/机遇）。
    每种金手指包括：
    - 名称
    - 描述（怎么获得的，有什么用）
    - 优点（为什么读者喜欢）
    - 缺点（写作时需要注意什么）
    
    请按JSON数组格式输出，不要有其他解释。
    """
    
    def fallback():
        return fallback_cheat(genre)
    
    result, is_ai = await call_ai_with_fallback(prompt, fallback, max_tokens=600)
    
    # 如果是AI生成，尝试解析JSON
    cheats = result
    if is_ai:
        try:
            # 尝试提取JSON
            import re
            json_match = re.search(r'\[.*\]', result, re.DOTALL)
            if json_match:
                cheats = json.loads(json_match.group())
        except:
            cheats = fallback()
    
    return {"success": True, "genre": genre, "cheat_types": cheats, "ai_generated": is_ai}


@router.post("/projects/{project_id}/tools/villain-designer")
async def villain_designer(project_id: str, body: dict, user: dict = Depends(require_auth)):
    """反派设计器"""
    project_id = _validate_project_id(project_id)
    genre = body.get("genre", "玄幻")
    
    prompt = f"""请为{genre}小说设计4种不同类型的反派。
    每种反派包括：
    - 类型
    - 动机（为什么和主角作对）
    - 行为方式（平时怎么针对主角）
    - 结局（最后怎么被解决）
    
    请按JSON数组格式输出，不要有其他解释。
    """
    
    def fallback():
        return fallback_villain(genre)
    
    result, is_ai = await call_ai_with_fallback(prompt, fallback, max_tokens=600)
    
    villains = result
    if is_ai:
        try:
            import re
            json_match = re.search(r'\[.*\]', result, re.DOTALL)
            if json_match:
                villains = json.loads(json_match.group())
        except:
            villains = fallback()
    
    return {"success": True, "genre": genre, "villain_types": villains, "ai_generated": is_ai}


@router.post("/projects/{project_id}/tools/cool-point-designer")
async def cool_point_designer(project_id: str, body: dict, user: dict = Depends(require_auth)):
    """爽点设计器"""
    project_id = _validate_project_id(project_id)
    genre = body.get("genre", "玄幻")
    
    prompt = f"""请为{genre}小说设计5种最有效的爽点模式。
    每种爽点包括：
    - 名称
    - 描述（具体是什么场景）
    - 效果（为什么让读者爽）
    - 使用频率（大概多久用一次）
    
    请按JSON数组格式输出，不要有其他解释。
    """
    
    def fallback():
        return fallback_cool_point(genre)
    
    result, is_ai = await call_ai_with_fallback(prompt, fallback, max_tokens=600)
    
    cool_points = result
    if is_ai:
        try:
            import re
            json_match = re.search(r'\[.*\]', result, re.DOTALL)
            if json_match:
                cool_points = json.loads(json_match.group())
        except:
            cool_points = fallback()
    
    return {"success": True, "genre": genre, "cool_points": cool_points, "ai_generated": is_ai}


@router.post("/projects/{project_id}/tools/supporting-character-designer")
async def supporting_character_designer(project_id: str, body: dict, user: dict = Depends(require_auth)):
    """配角设计器"""
    project_id = _validate_project_id(project_id)
    genre = body.get("genre", "玄幻")
    
    prompt = f"""请为{genre}小说设计4个经典配角。
    每个配角包括：
    - 类型（兄弟/智囊/女主/搞笑担当等）
    - 名字
    - 角色定位
    - 性格特点
    - 人物弧光（从什么变成什么）
    
    请按JSON数组格式输出，不要有其他解释。
    """
    
    def fallback():
        return fallback_supporting(genre)
    
    result, is_ai = await call_ai_with_fallback(prompt, fallback, max_tokens=600)
    
    characters = result
    if is_ai:
        try:
            import re
            json_match = re.search(r'\[.*\]', result, re.DOTALL)
            if json_match:
                characters = json.loads(json_match.group())
        except:
            characters = fallback()
    
    return {"success": True, "genre": genre, "supporting_characters": characters, "ai_generated": is_ai}
