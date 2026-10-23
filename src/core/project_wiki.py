# -*- coding: utf-8 -*-
"""
项目Wiki自动生成器
借鉴ZCode的Wiki设计，自动生成项目索引：世界观、角色、大纲、章节列表
"""
import os
import json
from typing import Dict, List, Optional
from datetime import datetime


def scan_project(project_id: str, projects_root: str = "./projects") -> Dict:
    """
    扫描项目文件夹，生成项目Wiki数据
    
    Args:
        project_id: 项目ID
        projects_root: 项目根目录
        
    Returns:
        项目Wiki数据
    """
    project_dir = os.path.join(projects_root, project_id)
    if not os.path.exists(project_dir):
        return {"error": "项目不存在"}
    
    # 读取项目元信息
    project_info = {}
    project_file = os.path.join(project_dir, "project.json")
    if os.path.exists(project_file):
        with open(project_file, "r", encoding="utf-8") as f:
            project_info = json.load(f)
    
    # 扫描章节
    chapters = _scan_chapters(project_dir)
    
    # 扫描设定
    settings = _scan_settings(project_dir)
    
    # 扫描资产
    assets = _scan_assets(project_dir)
    
    # 统计信息
    stats = _calc_stats(project_info, chapters)
    
    return {
        "project_id": project_id,
        "project_info": project_info,
        "chapters": chapters,
        "settings": settings,
        "assets": assets,
        "stats": stats,
        "generated_at": datetime.now().isoformat(),
    }


def _scan_chapters(project_dir: str) -> List[Dict]:
    """扫描章节列表"""
    chapters = []
    
    # 优先从chapters目录扫描
    chapters_dir = os.path.join(project_dir, "chapters")
    if os.path.exists(chapters_dir):
        for volume_dir in sorted(os.listdir(chapters_dir)):
            volume_path = os.path.join(chapters_dir, volume_dir)
            if os.path.isdir(volume_path):
                for chapter_file in sorted(os.listdir(volume_path)):
                    if chapter_file.endswith(".md"):
                        chapter_path = os.path.join(volume_path, chapter_file)
                        chapters.append({
                            "volume": volume_dir,
                            "title": chapter_file.replace(".md", ""),
                            "path": f"chapters/{volume_dir}/{chapter_file}",
                            "size": os.path.getsize(chapter_path),
                        })
    
    # 兼容旧的"章节"目录
    if not chapters:
        old_dir = os.path.join(project_dir, "章节")
        if os.path.exists(old_dir):
            for volume_dir in sorted(os.listdir(old_dir)):
                volume_path = os.path.join(old_dir, volume_dir)
                if os.path.isdir(volume_path):
                    for chapter_file in sorted(os.listdir(volume_path)):
                        if chapter_file.endswith(".md"):
                            chapters.append({
                                "volume": volume_dir,
                                "title": chapter_file.replace(".md", ""),
                                "path": f"章节/{volume_dir}/{chapter_file}",
                            })
    
    return chapters


def _scan_settings(project_dir: str) -> Dict:
    """扫描设定资料"""
    settings = {
        "world": None,
        "characters": [],
        "outline": None,
    }
    
    # 设定目录
    settings_dir = os.path.join(project_dir, "settings")
    if not os.path.exists(settings_dir):
        return settings
    
    # 世界观设定
    world_file = os.path.join(settings_dir, "world.md")
    if os.path.exists(world_file):
        with open(world_file, "r", encoding="utf-8") as f:
            settings["world"] = f.read()[:500]  # 只取前500字
    
    # 角色设定
    characters_dir = os.path.join(settings_dir, "characters")
    if os.path.exists(characters_dir):
        for char_file in sorted(os.listdir(characters_dir)):
            if char_file.endswith(".md"):
                char_path = os.path.join(characters_dir, char_file)
                with open(char_path, "r", encoding="utf-8") as f:
                    content = f.read()[:300]
                settings["characters"].append({
                    "name": char_file.replace(".md", ""),
                    "preview": content,
                })
    
    # 大纲
    outline_file = os.path.join(settings_dir, "outline.md")
    if os.path.exists(outline_file):
        with open(outline_file, "r", encoding="utf-8") as f:
            settings["outline"] = f.read()[:500]
    
    return settings


def _scan_assets(project_dir: str) -> Dict:
    """扫描生成的素材"""
    assets = {
        "cover": None,
        "illustrations": [],
    }
    
    # 封面
    cover_file = os.path.join(project_dir, "cover.png")
    if os.path.exists(cover_file):
        assets["cover"] = "cover.png"
    
    # 插图
    illustrations_dir = os.path.join(project_dir, "assets", "illustrations")
    if os.path.exists(illustrations_dir):
        for img_file in sorted(os.listdir(illustrations_dir)):
            if img_file.endswith((".png", ".jpg", ".webp")):
                assets["illustrations"].append(img_file)
    
    return assets


def _calc_stats(project_info: Dict, chapters: List[Dict]) -> Dict:
    """计算统计信息"""
    total_words = project_info.get("current_words", 0)
    target_words = project_info.get("target_words", 500000)
    
    return {
        "total_chapters": len(chapters),
        "total_words": total_words,
        "target_words": target_words,
        "progress": round(total_words / target_words * 100, 1) if target_words > 0 else 0,
        "status": project_info.get("status", "unknown"),
    }


def generate_wiki_markdown(wiki_data: Dict) -> str:
    """
    生成Markdown格式的项目Wiki
    
    Args:
        wiki_data: 项目Wiki数据
        
    Returns:
        Markdown格式的Wiki
    """
    if "error" in wiki_data:
        return f"# 项目不存在\n\n{wiki_data['error']}"
    
    info = wiki_data["project_info"]
    stats = wiki_data["stats"]
    chapters = wiki_data["chapters"]
    settings = wiki_data["settings"]
    
    md = f"""# {info.get('name', '未命名项目')} · 项目Wiki

> 自动生成于 {wiki_data['generated_at'][:19]}

## 📊 项目概览

| 指标 | 数值 |
|---|---|
| 状态 | {stats['status']} |
| 总章节 | {stats['total_chapters']} |
| 总字数 | {stats['total_words']:,} |
| 目标字数 | {stats['target_words']:,} |
| 完成进度 | {stats['progress']}% |

---

## 🌍 世界观设定

"""
    
    if settings["world"]:
        md += settings["world"] + "\n"
    else:
        md += "*暂无世界观设定*\n"
    
    md += "\n---\n\n## 👥 主要角色\n\n"
    
    if settings["characters"]:
        for char in settings["characters"]:
            md += f"### {char['name']}\n\n{char['preview']}...\n\n"
    else:
        md += "*暂无角色设定*\n"
    
    md += "\n---\n\n## 📋 大纲\n\n"
    
    if settings["outline"]:
        md += settings["outline"] + "\n"
    else:
        md += "*暂无大纲*\n"
    
    md += "\n---\n\n## 📚 章节列表\n\n"
    
    if chapters:
        # 按卷分组
        volumes = {}
        for ch in chapters:
            vol = ch["volume"]
            if vol not in volumes:
                volumes[vol] = []
            volumes[vol].append(ch)
        
        for vol, ch_list in volumes.items():
            md += f"### {vol}\n\n"
            for ch in ch_list:
                md += f"- {ch['title']}\n"
            md += "\n"
    else:
        md += "*暂无章节*\n"
    
    return md
