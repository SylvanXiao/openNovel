# -*- coding: utf-8 -*-
"""
章节质量评分路由
自动评估章节质量，多维度打分并给出改进建议
"""
import os
import logging
from typing import Optional, Dict

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from src.api.deps import project_manager, _validate_project_id, require_auth
from src.core.chapter_scorer import ChapterScorer

router = APIRouter(tags=["章节评分"])

logger = logging.getLogger(__name__)

# 初始化评分器
scorer = ChapterScorer()


class ScoreRequest(BaseModel):
    """评分请求"""
    content: str
    chapter_title: str = ""
    volume: Optional[int] = None
    chapter: Optional[int] = None


@router.post("/projects/{project_id}/chapter/score")
async def score_chapter(project_id: str, request: ScoreRequest,
                         user: dict = Depends(require_auth)):
    """
    给章节打分
    
    多维度评分：
    - 文笔：用词、描写、句子结构
    - 节奏：情节推进速度、张弛有度
    - 吸引力：开头钩子、章末悬念
    - 逻辑一致性：前后矛盾、人物行为合理性
    - 对话质量：对话自然度、个性化
    """
    project_id = _validate_project_id(project_id)
    
    if not request.content.strip():
        raise HTTPException(status_code=400, detail="章节内容不能为空")
    
    # 评分
    result = scorer.score_chapter(request.content, request.chapter_title)
    
    # 保存评分结果（可选）
    saved_to_file = False
    if request.volume and request.chapter:
        score_dir = os.path.join(project_manager.projects_root, project_id, "审核记录")
        os.makedirs(score_dir, exist_ok=True)
        score_file = os.path.join(score_dir, f"卷{request.volume}_第{request.chapter:03d}章_质量评分.json")
        
        score_data = {
            "total_score": result.total_score,
            "writing": result.writing,
            "pacing": result.pacing,
            "attraction": result.attraction,
            "logic": result.logic,
            "dialogue": result.dialogue,
            "suggestions": result.suggestions,
            "level": result.level,
        }
        
        import json
        with open(score_file, 'w', encoding='utf-8') as f:
            json.dump(score_data, f, ensure_ascii=False, indent=2)
        saved_to_file = True
    
    return {
        "success": True,
        "score": {
            "total_score": result.total_score,
            "level": result.level,
            "dimensions": {
                "writing": {"score": result.writing, "name": "文笔"},
                "pacing": {"score": result.pacing, "name": "节奏"},
                "attraction": {"score": result.attraction, "name": "吸引力"},
                "logic": {"score": result.logic, "name": "逻辑一致性"},
                "dialogue": {"score": result.dialogue, "name": "对话质量"},
            },
            "suggestions": result.suggestions,
        },
        "word_count": len(request.content),
        "saved_to_file": saved_to_file,
    }


@router.get("/projects/{project_id}/chapter/{volume}/{chapter}/score")
async def get_chapter_score(project_id: str, volume: int, chapter: int,
                             user: dict = Depends(require_auth)):
    """获取已保存的章节评分"""
    project_id = _validate_project_id(project_id)
    
    score_file = os.path.join(
        project_manager.projects_root, project_id,
        "审核记录", f"卷{volume}_第{chapter:03d}章_质量评分.json"
    )
    
    if not os.path.exists(score_file):
        return {
            "success": True,
            "has_score": False,
            "score": None,
        }
    
    import json
    with open(score_file, 'r', encoding='utf-8') as f:
        score_data = json.load(f)
    
    return {
        "success": True,
        "has_score": True,
        "score": score_data,
    }
