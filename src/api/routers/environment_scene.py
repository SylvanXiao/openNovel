# -*- coding: utf-8 -*-
"""
环境描写生成路由
自动生成场景环境描写（视觉/听觉/嗅觉/触觉）
"""
import os
import logging
from typing import Optional, Dict

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from src.api.deps import project_manager, _validate_project_id, require_auth
from src.core.environment_generator import EnvironmentGenerator

router = APIRouter(tags=["环境描写"])

logger = logging.getLogger(__name__)

# 初始化生成器
env_generator = EnvironmentGenerator()


class EnvRequest(BaseModel):
    """环境生成请求"""
    scene_type: str = "city_night"  # city_night/ancient_forest/palace/battlefield
    place_name: str = ""
    mood: str = ""  # 氛围：紧张/宁静/压抑/热闹


@router.post("/projects/{project_id}/environment/generate")
async def generate_environment(project_id: str, request: EnvRequest,
                                user: dict = Depends(require_auth)):
    """
    生成环境描写
    
    scene_type:
    - city_night: 都市夜景
    - ancient_forest: 原始森林
    - palace: 宏伟宫殿
    - battlefield: 古战场
    """
    project_id = _validate_project_id(project_id)
    
    # 获取模板
    template = env_generator.templates.get(request.scene_type)
    if not template:
        raise HTTPException(status_code=400, detail=f"不支持的场景类型: {request.scene_type}")
    
    # 填充模板
    env_text = template.template_text.format(
        city_name=request.place_name or "这座城市",
        place_name=request.place_name or "此地",
    )
    
    # 清理多余空行
    env_text = '\n'.join([line.strip() for line in env_text.split('\n') if line.strip()])
    
    # 如果指定了氛围，补充一句氛围描写
    mood_suffix = ""
    if request.mood:
        mood_map = {
            "紧张": "气氛瞬间凝重起来，仿佛有什么大事即将发生。",
            "宁静": "四下一片静谧，只有风吹过树叶的沙沙声。",
            "压抑": "空气仿佛凝固了一般，让人喘不过气来。",
            "热闹": "到处都是欢声笑语，一派繁荣景象。",
            "神秘": "这里透着一股说不出的诡异，让人心里发毛。",
        }
        mood_suffix = mood_map.get(request.mood, "")
        if mood_suffix:
            env_text += "\n\n" + mood_suffix
    
    return {
        "success": True,
        "scene_type": request.scene_type,
        "scene_type_name": template.scene_type,
        "content": env_text,
        "sensory_details": template.sensory_details,
        "writing_tips": template.tips,
        "mood": request.mood,
        "word_count": len(env_text),
    }


@router.get("/projects/{project_id}/environment/types")
async def get_environment_types(project_id: str, user: dict = Depends(require_auth)):
    """获取支持的场景类型列表"""
    types = []
    for key, template in env_generator.templates.items():
        types.append({
            "type": key,
            "name": template.scene_type,
            "sensory_details": template.sensory_details,
        })
    
    return {
        "success": True,
        "types": types,
    }
