# -*- coding: utf-8 -*-
"""
写作助手侧边栏路由
为章节编辑器提供侧边栏辅助信息：角色、世界观、大纲、伏笔、敏感词等
"""
import os
import re
from typing import Optional, List, Dict

from fastapi import APIRouter, HTTPException, Depends

from src.api.deps import project_manager, _validate_project_id, require_auth

router = APIRouter(tags=["写作助手"])


def _read_file(path: str) -> str:
    """安全读取文件内容"""
    if not os.path.exists(path):
        return ""
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return f.read()
    except:
        return ""


@router.get("/projects/{project_id}/writing-sidebar")
async def get_writing_sidebar(project_id: str, 
                               volume: Optional[int] = None,
                               chapter: Optional[int] = None,
                               user: dict = Depends(require_auth)):
    """
    获取写作助手侧边栏信息
    
    返回：
    - 主要角色列表
    - 世界观要点
    - 当前卷大纲
    - 未回收伏笔提示
    - 敏感词统计
    """
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 1. 主要角色
    characters = []
    chars_dir = os.path.join(project_dir, "创作资料", "角色档案")
    if os.path.exists(chars_dir):
        for filename in os.listdir(chars_dir):
            if filename.endswith('.md'):
                filepath = os.path.join(chars_dir, filename)
                content = _read_file(filepath)
                
                # 提取角色名
                char_name = filename.replace('.md', '')
                char_type = "配角"
                if filename.startswith("主角-"):
                    char_type = "主角"
                    char_name = filename.replace("主角-", "").replace('.md', '')
                elif filename.startswith("女主-"):
                    char_type = "女主"
                    char_name = filename.replace("女主-", "").replace('.md', '')
                elif filename.startswith("反派-"):
                    char_type = "反派"
                    char_name = filename.replace("反派-", "").replace('.md', '')
                
                # 提取摘要（前200字）
                summary = content[:200] + "..." if len(content) > 200 else content
                
                characters.append({
                    "name": char_name,
                    "type": char_type,
                    "summary": summary,
                    "word_count": len(content),
                })
    
    # 兼容设定库/角色.md
    if not characters:
        role_file = os.path.join(project_dir, "设定库", "角色.md")
        content = _read_file(role_file)
        if content:
            characters.append({
                "name": "角色设定",
                "type": "设定",
                "summary": content[:300] + "..." if len(content) > 300 else content,
                "word_count": len(content),
            })
    
    # 2. 世界观要点
    worldview = ""
    worldview_file = os.path.join(project_dir, "设定库", "世界观.md")
    if not os.path.exists(worldview_file):
        worldview_file = os.path.join(project_dir, "创作资料", "世界观手册.md")
    worldview = _read_file(worldview_file)
    
    # 提取要点（取前500字作为概要）
    worldview_summary = worldview[:500] + "..." if len(worldview) > 500 else worldview
    
    # 3. 当前卷大纲
    outline = ""
    outline_file = os.path.join(project_dir, "设定库", "大纲.md")
    if not os.path.exists(outline_file):
        outline_file = os.path.join(project_dir, "大纲", "总大纲.md")
    outline = _read_file(outline_file)
    
    # 如果指定了卷号，尝试提取该卷的大纲
    current_volume_outline = ""
    if volume and outline:
        # 尝试按卷号分割大纲
        vol_pattern = rf'第{volume}卷|卷{volume}|第{volume}部'
        lines = outline.split('\n')
        capture = False
        vol_lines = []
        for line in lines:
            if re.search(vol_pattern, line):
                capture = True
                vol_lines.append(line)
                continue
            if capture:
                # 遇到下一个卷号就停止
                if re.search(r'第\d+卷|卷\d+|第\d+部', line) and not re.search(vol_pattern, line):
                    break
                vol_lines.append(line)
        if vol_lines:
            current_volume_outline = '\n'.join(vol_lines)
    
    # 4. 未回收伏笔提示
    foreshadowing = []
    # 尝试从伏笔追踪系统读取
    try:
        from src.core.foreshadowing_tracker import ForeshadowingTracker
        tracker = ForeshadowingTracker(project_dir)
        pending = tracker.get_pending()
        for f in pending[:10]:  # 最多显示10个
            foreshadowing.append({
                "id": f.get("id", ""),
                "content": f.get("content", ""),
                "planted_chapter": f.get("planted_chapter", 0),
                "status": f.get("status", "pending"),
            })
    except:
        pass
    
    # 5. 敏感词统计
    sensitive_words = {
        "total_checked": 0,
        "found": [],
        "warning": "",
    }
    try:
        from src.core.sensitive_word_manager import SensitiveWordManager
        mgr = SensitiveWordManager(project_dir)
        stats = mgr.get_stats()
        sensitive_words.update(stats)
    except:
        pass
    
    # 6. 写作进度
    progress = {
        "total_chapters": 0,
        "total_words": 0,
        "current_volume": volume or 1,
        "current_chapter": chapter or 1,
    }
    
    chapters_dir = os.path.join(project_dir, "章节")
    if os.path.exists(chapters_dir):
        for vol_name in os.listdir(chapters_dir):
            vol_path = os.path.join(chapters_dir, vol_name)
            if os.path.isdir(vol_path):
                for chap_file in os.listdir(vol_path):
                    if chap_file.endswith('.md'):
                        progress["total_chapters"] += 1
                        chap_path = os.path.join(vol_path, chap_file)
                        content = _read_file(chap_path)
                        progress["total_words"] += len(content)
    
    return {
        "success": True,
        "characters": characters,
        "worldview": {
            "summary": worldview_summary,
            "word_count": len(worldview),
        },
        "outline": {
            "full": outline,
            "current_volume": current_volume_outline,
            "word_count": len(outline),
        },
        "foreshadowing": {
            "pending": foreshadowing,
            "count": len(foreshadowing),
        },
        "sensitive_words": sensitive_words,
        "progress": progress,
    }


@router.get("/projects/{project_id}/chapter-context")
async def get_chapter_context(project_id: str, 
                                volume: int,
                                chapter: int,
                                user: dict = Depends(require_auth)):
    """
    获取当前章节的上下文信息
    
    返回：
    - 前一章内容摘要
    - 本章出场角色
    - 本章相关伏笔
    """
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 1. 前一章内容摘要
    previous_summary = ""
    volume_dir = os.path.join(project_dir, "章节", f"卷{volume}")
    if os.path.exists(volume_dir):
        prev_chapter = chapter - 1
        for filename in os.listdir(volume_dir):
            if not filename.endswith('.md'):
                continue
            match = re.match(rf'第{prev_chapter:03d}章', filename)
            if match:
                filepath = os.path.join(volume_dir, filename)
                content = _read_file(filepath)
                # 取最后500字作为衔接
                if len(content) > 500:
                    previous_summary = "...\n" + content[-500:]
                else:
                    previous_summary = content
                break
    
    # 2. 本卷已写章节列表（快速回顾）
    written_chapters = []
    if os.path.exists(volume_dir):
        for filename in sorted(os.listdir(volume_dir)):
            if not filename.endswith('.md'):
                continue
            match = re.match(r'第(\d+)章(?:_(.+))?\.md', filename)
            if match:
                chap_num = int(match.group(1))
                chap_title = match.group(2) or ""
                filepath = os.path.join(volume_dir, filename)
                content = _read_file(filepath)
                written_chapters.append({
                    "chapter": chap_num,
                    "title": chap_title,
                    "word_count": len(content),
                })
    
    # 3. 项目基本信息
    project_info = {}
    project_file = os.path.join(project_dir, "project.json")
    if os.path.exists(project_file):
        import json
        try:
            with open(project_file, 'r', encoding='utf-8') as f:
                project_info = json.load(f)
        except:
            pass
    
    return {
        "success": True,
        "project_id": project_id,
        "volume": volume,
        "chapter": chapter,
        "previous_summary": previous_summary,
        "written_chapters": written_chapters,
        "project_info": {
            "name": project_info.get("name", ""),
            "genre": project_info.get("genre", ""),
            "style": project_info.get("style", ""),
        },
    }
