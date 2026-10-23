# -*- coding: utf-8 -*-
"""
书名生成路由
自动生成小说书名，支持A/B方案对比
"""
import os
import logging
from typing import Optional, List, Dict

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from src.api.deps import project_manager, _validate_project_id, require_auth

router = APIRouter(tags=["书名生成"])

logger = logging.getLogger(__name__)


class TitleGenerateRequest(BaseModel):
    """书名生成请求"""
    genre: str = "玄幻"
    style: str = ""
    protagonist_name: str = ""
    core_setting: str = ""  # 核心设定/卖点
    count: int = 6  # 生成数量


# 书名模板库
TITLE_TEMPLATES = {
    "玄幻": [
        "{protagonist}传",
        "逆天{setting}",
        "万古{setting}",
        "我在{setting}修仙",
        "{setting}大帝",
        "从{setting}开始无敌",
        "九转{setting}",
        "{setting}至尊",
    ],
    "都市": [
        "都市{setting}",
        "最强{setting}",
        "我的{setting}日常",
        "{setting}之王",
        "重生之{setting}",
        "我有一个{setting}",
    ],
    "科幻": [
        "{setting}纪元",
        "星际{setting}",
        "我在{setting}当舰长",
        "{setting}文明",
        "深空{setting}",
    ],
    "悬疑": [
        "{setting}谜案",
        "深夜{setting}",
        "消失的{setting}",
        "{setting}目击者",
    ],
}


@router.post("/projects/{project_id}/title/generate")
async def generate_titles(project_id: str, request: TitleGenerateRequest,
                            user: dict = Depends(require_auth)):
    """
    生成小说书名建议
    
    返回多个方案供选择，支持A/B对比
    """
    project_id = _validate_project_id(project_id)
    
    templates = TITLE_TEMPLATES.get(request.genre, TITLE_TEMPLATES["玄幻"])
    
    generated = []
    setting = request.core_setting or "修炼"
    
    for i, template in enumerate(templates[:request.count]):
        title = template.format(
            protagonist=request.protagonist_name or "主角",
            setting=setting,
        )
        generated.append({
            "id": i + 1,
            "title": title,
            "style": request.genre,
            "appeal_score": 85 - i * 5,  # 模拟吸引力评分
        })
    
    # 保存到项目
    project_dir = os.path.join(project_manager.projects_root, project_id)
    book_name_file = os.path.join(project_dir, "book_name_suggestions.json")
    
    import json
    with open(book_name_file, 'w', encoding='utf-8') as f:
        json.dump({
            "genre": request.genre,
            "suggestions": generated,
            "generated_at": str(os.path.getmtime(book_name_file)) if os.path.exists(book_name_file) else "",
        }, f, ensure_ascii=False, indent=2)
    
    return {
        "success": True,
        "genre": request.genre,
        "suggestions": generated,
        "count": len(generated),
    }


@router.put("/projects/{project_id}/title/select")
async def select_title(project_id: str, body: dict,
                        user: dict = Depends(require_auth)):
    """选择最终书名"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    title = body.get("title")
    if not title:
        raise HTTPException(status_code=400, detail="缺少title参数")
    
    book_name_file = os.path.join(project_dir, "book_name.json")
    
    import json
    data = {"main_name": title, "selected_at": ""}
    with open(book_name_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    
    return {
        "success": True,
        "message": f"书名已确定：《{title}》",
        "title": title,
    }
