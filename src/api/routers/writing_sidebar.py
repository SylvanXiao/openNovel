# -*- coding: utf-8 -*-
"""
写作助手侧边栏路由
为章节编辑器提供侧边栏辅助信息：角色、世界观、大纲、伏笔、敏感词等
"""
import json
import logging
import os
import re
from typing import Optional, List, Dict

from fastapi import APIRouter, HTTPException, Depends

from src.api.deps import project_manager, _validate_project_id, require_auth
from src.utils.chapter_titles import extract_chapter_title
from src.utils.output_cleaner import count_effective_chars
from src.utils.word_stats import strip_chapter_title_line

router = APIRouter(tags=["写作助手"])
logger = logging.getLogger(__name__)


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
    
    # 6. 写作进度（统一走 scan_chapter_words，与 /progress、/dashboard 同源）
    from src.utils.word_stats import scan_chapter_words
    scan = scan_chapter_words(project_dir)
    progress = {
        "total_chapters": len(scan["chapters"]),
        "total_words": scan["total_words"],
        "current_volume": volume or 1,
        "current_chapter": chapter or 1,
    }
    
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
    
    # 1. 前一章摘要：优先用章节摘要的 key_events（真正的"摘要"），
    #    没有摘要记录时才回退到正文尾部 500 字（原行为，但语义上只是"衔接文本"）
    previous_summary = ""
    previous_source = "none"
    volume_dir = os.path.join(project_dir, "章节", f"卷{volume}")
    prev_chapter = chapter - 1
    summary_file = os.path.join(project_dir, "tracking", "chapter_summaries.json")
    if os.path.exists(summary_file):
        try:
            with open(summary_file, "r", encoding="utf-8") as f:
                _sums = json.load(f).get("summaries", [])
            for s in _sums:
                if (int(s.get("chapter", -1)) == prev_chapter
                        and int(s.get("volume", volume)) == volume):
                    events = s.get("key_events") or []
                    hooks = s.get("hooks_planted") or []
                    if events:
                        previous_summary = "；".join(str(e) for e in events)
                        if hooks:
                            previous_summary += "。埋下的钩子：" + "；".join(str(h) for h in hooks)
                        previous_source = "summary"
                    break
        except Exception as e:
            # 不静默吞异常：这里失败会表现为"没有摘要、退回正文尾部"，
            # 排查时分不清是数据缺失还是代码报错（曾因函数内 import json 遮蔽全局名而长期失败）
            logger.warning("chapter-context 读取章节摘要失败 prev=%s err=%s: %s",
                           prev_chapter, type(e).__name__, e)
            previous_summary = ""
            previous_source = "none"

    if not previous_summary and os.path.exists(volume_dir):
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
                previous_source = "tail"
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
                filepath = os.path.join(volume_dir, filename)
                content = _read_file(filepath)
                # 文件名带标题只在「第023章_标题.md」这类旧命名下成立；
                # 新版统一为「第023章.md」+ 首行标题，标题必须从正文取，否则全是空串
                chap_title = match.group(2) or extract_chapter_title(content) or ""
                written_chapters.append({
                    "chapter": chap_num,
                    "title": chap_title,
                    # 字数与详情/列表同一口径：剥离标题行后的有效字数
                    "word_count": count_effective_chars(strip_chapter_title_line(content)),
                })
    
    # 3. 项目基本信息
    project_info = {}
    project_file = os.path.join(project_dir, "project.json")
    if os.path.exists(project_file):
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
        "previous_source": previous_source,
        "written_chapters": written_chapters,
        "project_info": {
            "name": project_info.get("name", ""),
            "genre": project_info.get("genre", ""),
            "style": project_info.get("style", ""),
        },
    }
