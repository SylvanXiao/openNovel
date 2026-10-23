# -*- coding: utf-8 -*-
"""
上下文自动管理器
借鉴OpenWork的上下文自动管理，AI自动记住角色、伏笔、设定
"""
import os
import json
import re
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime


@dataclass
class ContextItem:
    """上下文化项目"""
    category: str       # 分类：world/character/plot/foreshadowing
    title: str          # 标题
    content: str        # 内容摘要
    source: str         # 来源
    importance: int     # 重要性 1-5


class AutoContextManager:
    """
    上下文自动管理器
    
    自动从项目中提取关键信息，构建自动上下文：
    1. 扫描项目文件夹，提取角色、世界观、大纲
    2. 从章节中提取伏笔、关键情节
    3. 构建自动上下文摘要
    4. 对话时自动注入
    """
    
    def __init__(self, project_id: str, projects_root: str = "./projects"):
        self.project_id = project_id
        self.project_dir = os.path.join(projects_root, project_id)
        self.context_items: List[ContextItem] = []
        self._loaded = False
    
    def load(self):
        """加载项目上下文"""
        if self._loaded:
            return
        
        self.context_items = []
        
        # 1. 加载世界观设定
        self._load_world_setting()
        
        # 2. 加载角色设定
        self._load_characters()
        
        # 3. 加载大纲
        self._load_outline()
        
        # 4. 扫描章节提取关键信息
        self._scan_chapters()
        
        self._loaded = True
    
    def _load_world_setting(self):
        """加载世界观设定"""
        world_file = os.path.join(self.project_dir, "settings", "world.md")
        if not os.path.exists(world_file):
            return
        
        with open(world_file, "r", encoding="utf-8") as f:
            content = f.read()
        
        # 提取关键设定点
        key_points = self._extract_key_points(content)
        for i, point in enumerate(key_points[:5]):
            self.context_items.append(ContextItem(
                category="world",
                title=f"世界观设定 {i+1}",
                content=point,
                source="settings/world.md",
                importance=4,
            ))
    
    def _load_characters(self):
        """加载角色设定"""
        characters_dir = os.path.join(self.project_dir, "settings", "characters")
        if not os.path.exists(characters_dir):
            return
        
        for char_file in os.listdir(characters_dir):
            if not char_file.endswith(".md"):
                continue
            
            char_name = char_file.replace(".md", "")
            char_path = os.path.join(characters_dir, char_file)
            
            with open(char_path, "r", encoding="utf-8") as f:
                content = f.read()
            
            # 提取角色关键信息
            summary = self._summarize_character(content)
            
            self.context_items.append(ContextItem(
                category="character",
                title=f"角色：{char_name}",
                content=summary,
                source=f"settings/characters/{char_file}",
                importance=5,
            ))
    
    def _load_outline(self):
        """加载大纲"""
        outline_file = os.path.join(self.project_dir, "settings", "outline.md")
        if not os.path.exists(outline_file):
            return
        
        with open(outline_file, "r", encoding="utf-8") as f:
            content = f.read()
        
        # 提取大纲关键节点
        key_points = self._extract_key_points(content)
        for i, point in enumerate(key_points[:5]):
            self.context_items.append(ContextItem(
                category="plot",
                title=f"大纲节点 {i+1}",
                content=point,
                source="settings/outline.md",
                importance=3,
            ))
    
    def _scan_chapters(self):
        """扫描章节，提取伏笔和关键情节"""
        chapters_dir = os.path.join(self.project_dir, "chapters")
        if not os.path.exists(chapters_dir):
            # 兼容旧目录
            chapters_dir = os.path.join(self.project_dir, "章节")
            if not os.path.exists(chapters_dir):
                return
        
        # 只扫描最近几章
        recent_chapters = []
        for volume in sorted(os.listdir(chapters_dir))[-2:]:
            volume_path = os.path.join(chapters_dir, volume)
            if not os.path.isdir(volume_path):
                continue
            for chapter in sorted(os.listdir(volume_path))[-5:]:
                if chapter.endswith(".md"):
                    recent_chapters.append(os.path.join(volume_path, chapter))
        
        # 从最近章节提取伏笔
        for chapter_path in recent_chapters[-3:]:
            with open(chapter_path, "r", encoding="utf-8") as f:
                content = f.read()
            
            # 提取伏笔
            foreshadowings = self._extract_foreshadowing(content)
            for i, fs in enumerate(foreshadowings):
                self.context_items.append(ContextItem(
                    category="foreshadowing",
                    title=f"伏笔：{os.path.basename(chapter_path)}",
                    content=fs,
                    source=chapter_path,
                    importance=2,
                ))
    
    def _extract_key_points(self, content: str) -> List[str]:
        """提取关键设定点（简单版本：按段落提取）"""
        paragraphs = [p.strip() for p in content.split("\n\n") if p.strip()]
        return paragraphs[:5]
    
    def _summarize_character(self, content: str) -> str:
        """总结角色设定"""
        lines = content.split("\n")
        # 提取前几行作为摘要
        summary_lines = []
        for line in lines[:10]:
            if line.strip() and not line.startswith("#"):
                summary_lines.append(line.strip())
        return " ".join(summary_lines)[:200]
    
    def _extract_foreshadowing(self, content: str) -> List[str]:
        """从章节内容中提取伏笔（简单规则版）"""
        foreshadowings = []
        
        # 规则1：包含"似乎"、"好像"、"难道"等词的句子
        pattern1 = r"[^。！？]*(似乎|好像|难道|说不定|谁也没想到)[^。！？]*[。！？]"
        for match in re.finditer(pattern1, content):
            foreshadowings.append(match.group(0)[:100])
        
        # 规则2：包含"不久之后"、"后来"等词的句子
        pattern2 = r"[^。！？]*(不久之后|后来|多年以后|未来)[^。！？]*[。！？]"
        for match in re.finditer(pattern2, content):
            foreshadowings.append(match.group(0)[:100])
        
        return foreshadowings[:3]
    
    def get_auto_context(self, max_length: int = 1500) -> str:
        """
        获取自动上下文摘要
        
        Returns:
            自动注入的上下文字符串
        """
        self.load()
        
        if not self.context_items:
            return ""
        
        # 按重要性排序
        sorted_items = sorted(self.context_items, key=lambda x: x.importance, reverse=True)
        
        parts = []
        current_length = 0
        
        for item in sorted_items:
            if current_length >= max_length:
                break
            
            part = f"【{item.title}】\n{item.content}"
            parts.append(part)
            current_length += len(part)
        
        return "\n\n---\n\n".join(parts)
    
    def get_context_by_category(self, category: str) -> List[ContextItem]:
        """按分类获取上下文"""
        self.load()
        return [item for item in self.context_items if item.category == category]
    
    def refresh(self):
        """刷新上下文（重新扫描项目）"""
        self._loaded = False
        self.load()


# 全局缓存
_context_cache: Dict[str, AutoContextManager] = {}

def get_context_manager(project_id: str) -> AutoContextManager:
    """获取上下文管理器（带缓存）"""
    if project_id not in _context_cache:
        _context_cache[project_id] = AutoContextManager(project_id)
    return _context_cache[project_id]
