# -*- coding: utf-8 -*-
"""
角色追踪路由
统计章节中角色出场情况，生成角色出场报告
"""
import os
import re
import logging
from typing import Optional, List, Dict

from fastapi import APIRouter, HTTPException, Depends

from src.api.deps import project_manager, _validate_project_id, require_auth
from src.core.character_tracker import CharacterTracker

router = APIRouter(tags=["角色追踪"])

logger = logging.getLogger(__name__)

# 初始化追踪器
tracker = CharacterTracker()


def _load_project_characters(project_dir: str) -> List[str]:
    """从项目中加载角色列表"""
    characters = []
    
    # 从角色档案目录读取
    chars_dir = os.path.join(project_dir, "创作资料", "角色档案")
    if os.path.exists(chars_dir):
        for filename in os.listdir(chars_dir):
            if filename.endswith('.md'):
                name = filename.replace('.md', '')
                # 清理前缀
                for prefix in ['主角-', '女主-', '反派-', '配角-']:
                    if name.startswith(prefix):
                        name = name[len(prefix):]
                        break
                characters.append(name)
    
    # 从设定库/角色.md读取
    if not characters:
        role_file = os.path.join(project_dir, "设定库", "角色.md")
        if os.path.exists(role_file):
            # 简单提取名字（## 开头的行）
            with open(role_file, 'r', encoding='utf-8') as f:
                content = f.read()
            for line in content.split('\n'):
                if line.startswith('## '):
                    name = line.lstrip('#').strip()
                    if name and len(name) < 10:
                        characters.append(name)
    
    return characters


@router.post("/projects/{project_id}/characters/track")
async def track_characters(project_id: str, 
                            content: Optional[str] = None,
                            volume: Optional[int] = None,
                            chapter: Optional[int] = None,
                            custom_characters: Optional[List[str]] = None,
                            user: dict = Depends(require_auth)):
    """
    追踪章节中的角色出场
    
    可以：
    1. 传入content直接统计
    2. 指定volume+chapter读取章节文件统计
    3. 自动从项目加载角色列表
    """
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 获取章节内容
    text = content or ""
    if not text and volume and chapter:
        # 从文件读取
        chapter_file = None
        volume_dir = os.path.join(project_dir, "章节", f"卷{volume}")
        if os.path.exists(volume_dir):
            for filename in os.listdir(volume_dir):
                if filename.endswith('.md'):
                    match = re.match(rf'第{chapter:03d}章', filename)
                    if match:
                        chapter_file = os.path.join(volume_dir, filename)
                        break
        
        if chapter_file:
            with open(chapter_file, 'r', encoding='utf-8') as f:
                text = f.read()
    
    if not text.strip():
        raise HTTPException(status_code=400, detail="章节内容为空")
    
    # 获取角色列表
    characters = custom_characters or _load_project_characters(project_dir)
    if not characters:
        characters = ["主角"]  # 兜底
    
    # 统计
    result = tracker.track(text, characters)
    
    # 生成报告
    total_appearances = sum(r['count'] for r in result)
    main_characters = [r for r in result if r['count'] > 0]
    
    return {
        "success": True,
        "text_length": len(text),
        "total_characters": len(characters),
        "characters_appeared": len(main_characters),
        "total_appearances": total_appearances,
        "appearances": result,
        "volume": volume,
        "chapter": chapter,
    }


@router.get("/projects/{project_id}/characters/stats")
async def get_character_stats(project_id: str, user: dict = Depends(require_auth)):
    """
    获取项目整体角色出场统计
    统计所有章节中各角色的出场次数
    """
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    characters = _load_project_characters(project_dir)
    if not characters:
        return {
            "success": True,
            "characters": [],
            "message": "项目中暂无角色档案",
        }
    
    # 统计所有章节
    char_stats = {char: {"count": 0, "chapters": []} for char in characters}
    
    chapters_dir = os.path.join(project_dir, "章节")
    if os.path.exists(chapters_dir):
        for vol_name in os.listdir(chapters_dir):
            vol_path = os.path.join(chapters_dir, vol_name)
            if not os.path.isdir(vol_path):
                continue
            
            for chap_file in os.listdir(vol_path):
                if not chap_file.endswith('.md'):
                    continue
                
                chap_path = os.path.join(vol_path, chap_file)
                with open(chap_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # 统计每个角色在本章的出场
                for char in characters:
                    count = content.count(char)
                    if count > 0:
                        char_stats[char]["count"] += count
                        char_stats[char]["chapters"].append(f"{vol_name}/{chap_file}")
    
    # 转换为列表并排序
    result = []
    for char, stats in char_stats.items():
        result.append({
            "name": char,
            "total_appearances": stats["count"],
            "chapters_appeared": len(stats["chapters"]),
            "chapters": stats["chapters"][:10],  # 最多显示10个
        })
    
    result.sort(key=lambda x: x["total_appearances"], reverse=True)
    
    return {
        "success": True,
        "total_characters": len(characters),
        "stats": result,
    }
