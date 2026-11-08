# -*- coding: utf-8 -*-
"""
写作数据看板路由
统计写作数据：字数、天数、效率等
"""
import os
import re
import json
import logging
from typing import Optional, List, Dict
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Depends

from src.api.deps import project_manager, _validate_project_id, require_auth
from src.utils.output_cleaner import count_effective_chars
from src.utils.word_stats import strip_chapter_title_line

router = APIRouter(tags=["写作数据"])

logger = logging.getLogger(__name__)


@router.get("/projects/{project_id}/writing-stats")
async def get_writing_stats(project_id: str, user: dict = Depends(require_auth)):
    """获取写作统计数据"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    chapters_dir = os.path.join(project_dir, "章节")
    
    total_chapters = 0
    total_words = 0
    volumes = []
    all_chapters = []
    
    if os.path.exists(chapters_dir):
        for vol_name in sorted(os.listdir(chapters_dir)):
            vol_path = os.path.join(chapters_dir, vol_name)
            if not os.path.isdir(vol_path):
                continue
            
            vol_chapters = 0
            vol_words = 0
            
            for chap_file in sorted(os.listdir(vol_path)):
                if not chap_file.endswith('.md'):
                    continue
                
                chap_path = os.path.join(vol_path, chap_file)
                mtime = os.path.getmtime(chap_path)
                
                with open(chap_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                words = count_effective_chars(strip_chapter_title_line(content))
                vol_chapters += 1
                vol_words += words
                
                all_chapters.append({
                    "file": chap_file,
                    "words": words,
                    "modified": datetime.fromtimestamp(mtime).isoformat(),
                })
            
            volumes.append({
                "volume": vol_name,
                "chapters": vol_chapters,
                "words": vol_words,
            })
            
            total_chapters += vol_chapters
            total_words += vol_words
    
    # 计算写作效率
    avg_words_per_chapter = total_words / total_chapters if total_chapters > 0 else 0
    
    return {
        "success": True,
        "total_chapters": total_chapters,
        "total_words": total_words,
        "avg_words_per_chapter": round(avg_words_per_chapter, 1),
        "volumes": volumes,
        "recent_chapters": sorted(all_chapters, key=lambda x: x["modified"], reverse=True)[:10],
    }


@router.get("/projects/{project_id}/writing-goals")
async def get_writing_goals(project_id: str, user: dict = Depends(require_auth)):
    """获取写作目标进度"""
    project_id = _validate_project_id(project_id)
    
    # 从project.json读取目标
    project_dir = os.path.join(project_manager.projects_root, project_id)
    project_file = os.path.join(project_dir, "project.json")
    
    target_words = 500000
    chapter_words = 3000
    
    if os.path.exists(project_file):
        with open(project_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            target_words = data.get("target_words", 500000)
            chapter_words = data.get("chapter_words", 3000)
    
    # 获取当前字数
    stats = await get_writing_stats(project_id, user)
    current_words = stats.get("total_words", 0)
    
    progress = (current_words / target_words * 100) if target_words > 0 else 0
    
    return {
        "success": True,
        "target_words": target_words,
        "current_words": current_words,
        "progress_percent": round(progress, 1),
        "remaining_words": target_words - current_words,
        "chapter_words": chapter_words,
        "estimated_remaining_chapters": round((target_words - current_words) / chapter_words) if chapter_words > 0 else 0,
    }
