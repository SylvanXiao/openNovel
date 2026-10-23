# -*- coding: utf-8 -*-
"""
写作目标与成就系统
设置每日写作目标、连续更新天数、成就徽章系统
"""
import os
import json
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta


@dataclass
class Achievement:
    """成就徽章"""
    id: str
    name: str
    description: str
    icon: str               # emoji图标
    condition: str          # 达成条件描述
    unlocked: bool = False
    unlocked_date: str = ""


class WritingGoalManager:
    """
    写作目标与成就管理器
    
    功能：
    1. 设置每日写作目标
    2. 追踪连续更新天数
    3. 成就徽章系统
    4. 进度可视化数据
    """
    
    # 预定义成就
    DEFAULT_ACHIEVEMENTS = [
        {
            "id": "first_word",
            "name": "初出茅庐",
            "description": "写下第一个字",
            "icon": "🌱",
            "condition": "完成第一天写作",
        },
        {
            "id": "streak_7",
            "name": "七日坚持",
            "description": "连续更新7天",
            "icon": "🔥",
            "condition": "连续更新7天",
        },
        {
            "id": "streak_30",
            "name": "月度王者",
            "description": "连续更新30天",
            "icon": "👑",
            "condition": "连续更新30天",
        },
        {
            "id": "streak_100",
            "name": "百日宗师",
            "description": "连续更新100天",
            "icon": "🏆",
            "condition": "连续更新100天",
        },
        {
            "id": "words_10k",
            "name": "万字达成",
            "description": "累计写满10000字",
            "icon": "✍️",
            "condition": "总字数达到10000",
        },
        {
            "id": "words_100k",
            "name": "十万字俱乐部",
            "description": "累计写满100000字",
            "icon": "📚",
            "condition": "总字数达到100000",
        },
        {
            "id": "words_1m",
            "name": "百万字大神",
            "description": "累计写满1000000字",
            "icon": "🐉",
            "condition": "总字数达到1000000",
        },
        {
            "id": "chapters_10",
            "name": "十章连载",
            "description": "完成10章",
            "icon": "📖",
            "condition": "完成10个章节",
        },
        {
            "id": "chapters_100",
            "name": "百章大作",
            "description": "完成100章",
            "icon": "📕",
            "condition": "完成100个章节",
        },
    ]
    
    def __init__(self, project_id: str, projects_root: str = "./projects"):
        self.project_id = project_id
        self.project_dir = os.path.join(projects_root, project_id)
        self.goals_dir = os.path.join(self.project_dir, "goals")
        self.daily_target: int = 3000  # 每日目标字数
        self.current_streak: int = 0   # 当前连续天数
        self.longest_streak: int = 0   # 最长连续天数
        self.total_words: int = 0      # 总字数
        self.total_chapters: int = 0   # 总章节数
        self.achievements: List[Achievement] = []
        self.last_write_date: str = ""
        self._loaded = False
    
    def _ensure_dir(self):
        os.makedirs(self.goals_dir, exist_ok=True)
    
    def _load(self):
        """加载数据"""
        if self._loaded:
            return
        
        self._ensure_dir()
        self.achievements = []
        
        goals_file = os.path.join(self.goals_dir, "goals.json")
        if os.path.exists(goals_file):
            with open(goals_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                self.daily_target = data.get("daily_target", 3000)
                self.current_streak = data.get("current_streak", 0)
                self.longest_streak = data.get("longest_streak", 0)
                self.total_words = data.get("total_words", 0)
                self.total_chapters = data.get("total_chapters", 0)
                self.last_write_date = data.get("last_write_date", "")
                
                for ach_data in data.get("achievements", []):
                    ach = Achievement(**ach_data)
                    self.achievements.append(ach)
        
        # 如果还没有成就，初始化默认成就
        if not self.achievements:
            for ach_def in self.DEFAULT_ACHIEVEMENTS:
                self.achievements.append(Achievement(**ach_def))
        
        self._loaded = True
    
    def _save(self):
        """保存数据"""
        self._ensure_dir()
        goals_file = os.path.join(self.goals_dir, "goals.json")
        
        data = {
            "project_id": self.project_id,
            "updated_at": datetime.now().isoformat(),
            "daily_target": self.daily_target,
            "current_streak": self.current_streak,
            "longest_streak": self.longest_streak,
            "total_words": self.total_words,
            "total_chapters": self.total_chapters,
            "last_write_date": self.last_write_date,
            "achievements": [asdict(a) for a in self.achievements],
        }
        
        with open(goals_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def set_daily_target(self, words: int):
        """设置每日写作目标"""
        self._load()
        self.daily_target = words
        self._save()
    
    def record_writing(self, words: int, chapters: int = 0):
        """
        记录写作（更新 streak 和统计）
        
        Args:
            words: 今天写了多少字
            chapters: 今天写了几章
        """
        self._load()
        
        today = datetime.now().date().isoformat()
        
        # 更新连续天数
        if self.last_write_date:
            last_date = datetime.fromisoformat(self.last_write_date).date()
            today_date = datetime.now().date()
            days_diff = (today_date - last_date).days
            
            if days_diff == 1:
                # 连续
                self.current_streak += 1
            elif days_diff == 0:
                # 同一天，不重复计算
                pass
            else:
                # 断签了
                self.current_streak = 1
        else:
            # 第一次
            self.current_streak = 1
        
        # 更新最长记录
        if self.current_streak > self.longest_streak:
            self.longest_streak = self.current_streak
        
        # 更新总数
        self.total_words += words
        self.total_chapters += chapters
        self.last_write_date = today
        
        # 检查成就解锁
        self._check_achievements()
        
        self._save()
    
    def _check_achievements(self):
        """检查并解锁成就"""
        # 初出茅庐
        if self.total_words > 0:
            self._unlock_achievement("first_word")
        
        # 连续7天
        if self.current_streak >= 7:
            self._unlock_achievement("streak_7")
        
        # 连续30天
        if self.current_streak >= 30:
            self._unlock_achievement("streak_30")
        
        # 连续100天
        if self.current_streak >= 100:
            self._unlock_achievement("streak_100")
        
        # 1万字
        if self.total_words >= 10000:
            self._unlock_achievement("words_10k")
        
        # 10万字
        if self.total_words >= 100000:
            self._unlock_achievement("words_100k")
        
        # 100万字
        if self.total_words >= 1000000:
            self._unlock_achievement("words_1m")
        
        # 10章
        if self.total_chapters >= 10:
            self._unlock_achievement("chapters_10")
        
        # 100章
        if self.total_chapters >= 100:
            self._unlock_achievement("chapters_100")
    
    def _unlock_achievement(self, achievement_id: str):
        """解锁成就"""
        for ach in self.achievements:
            if ach.id == achievement_id and not ach.unlocked:
                ach.unlocked = True
                ach.unlocked_date = datetime.now().isoformat()
    
    def get_progress(self, today_words: int = 0) -> Dict:
        """
        获取今日进度
        
        Returns:
            {
                "daily_target": 3000,
                "today_words": 1500,
                "progress_percent": 50,
                "streak": 7,
                "total_words": 50000,
            }
        """
        self._load()
        
        progress = min(100, int(today_words / self.daily_target * 100)) if self.daily_target > 0 else 0
        
        return {
            "daily_target": self.daily_target,
            "today_words": today_words,
            "progress_percent": progress,
            "current_streak": self.current_streak,
            "longest_streak": self.longest_streak,
            "total_words": self.total_words,
            "total_chapters": self.total_chapters,
        }
    
    def get_achievements(self) -> List[Achievement]:
        """获取所有成就"""
        self._load()
        return self.achievements
    
    def get_unlocked_count(self) -> Dict:
        """获取已解锁成就统计"""
        self._load()
        
        unlocked = sum(1 for a in self.achievements if a.unlocked)
        total = len(self.achievements)
        
        return {
            "unlocked": unlocked,
            "total": total,
            "percent": round(unlocked / total * 100, 1) if total > 0 else 0,
        }


# 全局缓存
_goal_cache: Dict[str, WritingGoalManager] = {}

def get_writing_goals(project_id: str) -> WritingGoalManager:
    """获取写作目标管理器（带缓存）"""
    if project_id not in _goal_cache:
        _goal_cache[project_id] = WritingGoalManager(project_id)
    return _goal_cache[project_id]
