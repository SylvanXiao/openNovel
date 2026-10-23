# -*- coding: utf-8 -*-
"""
战斗场景描写生成路由
自动生成精彩的战斗场景描写
"""
import os
import logging
from typing import Optional, Dict

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from src.api.deps import project_manager, _validate_project_id, require_auth
from src.core.battle_generator import BattleSceneGenerator

router = APIRouter(tags=["战斗场景"])

logger = logging.getLogger(__name__)

# 初始化生成器
battle_generator = BattleSceneGenerator()


class BattleRequest(BaseModel):
    """战斗生成请求"""
    battle_type: str = "duel"  # duel/group/magic/skill
    attacker: str = "主角"
    defender: str = "敌人"
    skill_name: str = ""
    ultimate_skill: str = ""
    winner: str = "主角"
    loser: str = "敌人"
    extra_notes: Optional[str] = ""


@router.post("/projects/{project_id}/battle/generate")
async def generate_battle_scene(project_id: str, request: BattleRequest,
                                 user: dict = Depends(require_auth)):
    """
    生成战斗场景描写
    
    battle_type:
    - duel: 单挑对决
    - group: 群战混战
    - magic: 法术对决
    - skill: 武技对决
    """
    project_id = _validate_project_id(project_id)
    
    # 获取模板
    template = battle_generator.templates.get(request.battle_type)
    if not template:
        raise HTTPException(status_code=400, detail=f"不支持的战斗类型: {request.battle_type}")
    
    # 填充模板
    battle_text = template.template_text.format(
        attacker=request.attacker,
        defender=request.defender,
        skill_name=request.skill_name or "基础招式",
        ultimate_skill=request.ultimate_skill or "绝招爆发",
        winner=request.winner,
        loser=request.loser,
    )
    
    # 清理多余空行
    battle_text = '\n'.join([line.strip() for line in battle_text.split('\n') if line.strip()])
    
    return {
        "success": True,
        "battle_type": request.battle_type,
        "battle_type_name": template.battle_type,
        "content": battle_text,
        "key_points": template.key_points,
        "writing_tips": template.tips,
        "word_count": len(battle_text),
    }


@router.get("/projects/{project_id}/battle/types")
async def get_battle_types(project_id: str, user: dict = Depends(require_auth)):
    """获取支持的战斗类型列表"""
    types = []
    for key, template in battle_generator.templates.items():
        types.append({
            "type": key,
            "name": template.battle_type,
            "key_points": template.key_points,
        })
    
    return {
        "success": True,
        "types": types,
    }
