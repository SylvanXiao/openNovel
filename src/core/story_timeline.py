# -*- coding: utf-8 -*-
"""
故事时间线管理
管理故事中的时间线，记录关键事件发生的时间点
"""
import os
import json
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class TimelineEvent:
    """时间线事件"""
    id: str
    chapter: str            # 发生在第几章
    story_time: str        # 故事中的时间（如"三年后"、"第二天清晨"）
    event: str             # 事件描述
    characters: List[str]   # 涉及的角色
    importance: int = 2     # 重要性 1-3


class StoryTimeline:
    """
    故事时间线管理器
    
    功能：
    1. 记录关键事件和发生时间
    2. 按时间顺序浏览
    3. 按章节查看事件
    4. 检测时间矛盾
    """
    
    def __init__(self, project_id: str, projects_root: str = "./projects"):
        self.project_id = project_id
        self.project_dir = os.path.join(projects_root, project_id)
        self.timeline_dir = os.path.join(self.project_dir, "timeline")
        self.events: List[TimelineEvent] = []
        self._loaded = False
    
    def _ensure_dir(self):
        os.makedirs(self.timeline_dir, exist_ok=True)
    
    def _load(self):
        """加载数据"""
        if self._loaded:
            return
        
        self._ensure_dir()
        self.events = []
        
        tl_file = os.path.join(self.timeline_dir, "timeline.json")
        if os.path.exists(tl_file):
            with open(tl_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                for event_data in data.get("events", []):
                    event = TimelineEvent(**event_data)
                    self.events.append(event)
        
        self._loaded = True
    
    def _save(self):
        """保存数据"""
        self._ensure_dir()
        tl_file = os.path.join(self.timeline_dir, "timeline.json")
        
        data = {
            "project_id": self.project_id,
            "updated_at": datetime.now().isoformat(),
            "events": [asdict(e) for e in self.events],
        }
        
        with open(tl_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def add_event(self, chapter: str, story_time: str, event: str,
                  characters: List[str] = None, importance: int = 2) -> TimelineEvent:
        """添加时间线事件"""
        self._load()
        
        event_id = f"evt_{len(self.events) + 1:04d}"
        
        evt = TimelineEvent(
            id=event_id,
            chapter=chapter,
            story_time=story_time,
            event=event,
            characters=characters or [],
            importance=importance,
        )
        
        self.events.append(evt)
        self._save()
        
        return evt
    
    def list_by_chapter(self, chapter: str) -> List[TimelineEvent]:
        """按章节列出事件"""
        self._load()
        return [e for e in self.events if e.chapter == chapter]
    
    def list_by_character(self, character: str) -> List[TimelineEvent]:
        """按角色列出事件"""
        self._load()
        return [e for e in self.events if character in e.characters]
    
    def get_timeline(self) -> List[TimelineEvent]:
        """获取完整时间线（按章节顺序）"""
        self._load()
        # 按章节排序（简单字符串排序）
        return sorted(self.events, key=lambda e: e.chapter)
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        self._load()
        
        chapters = set(e.chapter for e in self.events)
        characters = set()
        for e in self.events:
            characters.update(e.characters)
        
        return {
            "total_events": len(self.events),
            "total_chapters": len(chapters),
            "total_characters": len(characters),
        }
    
    def detect_time_conflicts(self) -> List[Dict]:
        """
        检测时间矛盾（简化版）
        
        Returns:
            可能的时间矛盾列表
        """
        self._load()
        
        conflicts = []
        
        # 简单检查：同一章节内时间是否矛盾
        # 比如同一章里既说"早上"又说"深夜"
        time_keywords = ["早上", "中午", "下午", "傍晚", "晚上", "深夜", "凌晨"]
        
        chapters = {}
        for event in self.events:
            if event.chapter not in chapters:
                chapters[event.chapter] = []
            chapters[event.chapter].append(event)
        
        for chapter, events in chapters.items():
            times_found = set()
            for event in events:
                for kw in time_keywords:
                    if kw in event.story_time:
                        times_found.add(kw)
            
            # 如果同一章里出现了差异很大的时间点，标记为可能矛盾
            if len(times_found) >= 3:
                conflicts.append({
                    "chapter": chapter,
                    "times_found": list(times_found),
                    "warning": "同一章节出现多个时间点，请检查是否合理",
                })
        
        return conflicts


# 全局缓存
_tl_cache: Dict[str, StoryTimeline] = {}

def get_story_timeline(project_id: str) -> StoryTimeline:
    """获取故事时间线（带缓存）"""
    if project_id not in _tl_cache:
        _tl_cache[project_id] = StoryTimeline(project_id)
    return _tl_cache[project_id]
