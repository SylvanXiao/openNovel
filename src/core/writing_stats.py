# -*- coding: utf-8 -*-
"""
写作数据看板
统计写作效率、字数趋势、更新频率等数据可视化
"""
import os
import json
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from collections import defaultdict


@dataclass
class WritingSession:
    """写作会话记录"""
    date: str              # 日期 YYYY-MM-DD
    start_time: str        # 开始时间
    end_time: str          # 结束时间
    words: int             # 写了多少字
    chapter: str           # 哪一章
    duration_minutes: int   # 写了多少分钟


class WritingStats:
    """
    写作数据统计器
    
    功能：
    1. 记录写作会话
    2. 统计每日字数
    3. 计算写作效率
    4. 生成趋势数据
    """
    
    def __init__(self, project_id: str, projects_root: str = "./projects"):
        self.project_id = project_id
        self.project_dir = os.path.join(projects_root, project_id)
        self.stats_dir = os.path.join(self.project_dir, "stats")
        self.sessions: List[WritingSession] = []
        self._loaded = False
    
    def _ensure_dir(self):
        os.makedirs(self.stats_dir, exist_ok=True)
    
    def _load(self):
        """加载历史记录"""
        if self._loaded:
            return
        
        self._ensure_dir()
        self.sessions = []
        
        sessions_file = os.path.join(self.stats_dir, "writing_sessions.json")
        if os.path.exists(sessions_file):
            with open(sessions_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                for session_data in data.get("sessions", []):
                    session = WritingSession(**session_data)
                    self.sessions.append(session)
        
        self._loaded = True
    
    def _save(self):
        """保存记录"""
        self._ensure_dir()
        sessions_file = os.path.join(self.stats_dir, "writing_sessions.json")
        
        data = {
            "project_id": self.project_id,
            "updated_at": datetime.now().isoformat(),
            "sessions": [asdict(s) for s in self.sessions],
        }
        
        with open(sessions_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def record_session(self, date: str, start_time: str, end_time: str,
                       words: int, chapter: str = "",
                       duration_minutes: int = None) -> WritingSession:
        """记录一次写作会话"""
        self._load()
        
        if duration_minutes is None:
            # 计算时长
            try:
                start = datetime.fromisoformat(start_time)
                end = datetime.fromisoformat(end_time)
                duration_minutes = int((end - start).total_seconds() / 60)
            except:
                duration_minutes = 0
        
        session = WritingSession(
            date=date,
            start_time=start_time,
            end_time=end_time,
            words=words,
            chapter=chapter,
            duration_minutes=duration_minutes,
        )
        
        self.sessions.append(session)
        self._save()
        
        return session
    
    def get_daily_words(self, days: int = 30) -> List[Dict]:
        """
        获取最近N天的每日字数
        
        Returns:
            [{"date": "2026-10-01", "words": 3000, "sessions": 2}, ...]
        """
        self._load()
        
        # 按日期分组
        daily = defaultdict(lambda: {"words": 0, "sessions": 0})
        
        for session in self.sessions:
            daily[session.date]["words"] += session.words
            daily[session.date]["sessions"] += 1
        
        # 生成最近N天的数据
        result = []
        today = datetime.now().date()
        
        for i in range(days - 1, -1, -1):
            date = today - timedelta(days=i)
            date_str = date.isoformat()
            
            result.append({
                "date": date_str,
                "words": daily.get(date_str, {}).get("words", 0),
                "sessions": daily.get(date_str, {}).get("sessions", 0),
            })
        
        return result
    
    def get_overview(self) -> Dict:
        """获取总览数据"""
        self._load()
        
        total_words = sum(s.words for s in self.sessions)
        total_sessions = len(self.sessions)
        total_minutes = sum(s.duration_minutes for s in self.sessions)
        
        # 计算平均每日字数（按有写作的天数算）
        active_days = len(set(s.date for s in self.sessions))
        avg_daily = total_words // active_days if active_days > 0 else 0
        
        # 写作速度（字/小时）
        words_per_hour = int(total_words / (total_minutes / 60)) if total_minutes > 0 else 0
        
        return {
            "total_words": total_words,
            "total_sessions": total_sessions,
            "total_hours": round(total_minutes / 60, 1),
            "active_days": active_days,
            "avg_daily_words": avg_daily,
            "words_per_hour": words_per_hour,
        }
    
    def get_weekly_trend(self) -> List[Dict]:
        """获取每周趋势"""
        self._load()
        
        # 按周分组
        weekly = defaultdict(int)
        
        for session in self.sessions:
            date = datetime.fromisoformat(session.date)
            week_num = date.isocalendar()[1]
            year = date.isocalendar()[0]
            week_key = f"{year}-W{week_num:02d}"
            weekly[week_key] += session.words
        
        # 最近8周
        result = []
        current_date = datetime.now()
        
        for i in range(7, -1, -1):
            # 简单计算：往前推i周
            week_date = current_date - timedelta(weeks=i)
            week_num = week_date.isocalendar()[1]
            year = week_date.isocalendar()[0]
            week_key = f"{year}-W{week_num:02d}"
            
            result.append({
                "week": week_key,
                "words": weekly.get(week_key, 0),
            })
        
        return result
    
    def get_efficiency_stats(self) -> Dict:
        """获取写作效率统计"""
        self._load()
        
        if not self.sessions:
            return {"best_session": None, "worst_session": None, "avg_speed": 0}
        
        # 找最快和最慢的会话
        valid_sessions = [s for s in self.sessions if s.duration_minutes > 0]
        
        if not valid_sessions:
            return {"best_session": None, "worst_session": None, "avg_speed": 0}
        
        # 按速度排序（字/分钟）
        sorted_by_speed = sorted(valid_sessions, key=lambda s: s.words / s.duration_minutes, reverse=True)
        
        best = sorted_by_speed[0]
        worst = sorted_by_speed[-1]
        
        avg_speed = sum(s.words / s.duration_minutes for s in valid_sessions) / len(valid_sessions)
        
        return {
            "best_session": {
                "date": best.date,
                "words": best.words,
                "speed": round(best.words / best.duration_minutes, 1),
            },
            "worst_session": {
                "date": worst.date,
                "words": worst.words,
                "speed": round(worst.words / worst.duration_minutes, 1),
            },
            "avg_speed": round(avg_speed, 1),
        }
    
    def generate_dashboard_data(self) -> Dict:
        """生成完整的看板数据"""
        return {
            "overview": self.get_overview(),
            "daily_words": self.get_daily_words(30),
            "weekly_trend": self.get_weekly_trend(),
            "efficiency": self.get_efficiency_stats(),
        }


# 全局缓存
_stats_cache: Dict[str, WritingStats] = {}

def get_writing_stats(project_id: str) -> WritingStats:
    """获取写作统计器（带缓存）"""
    if project_id not in _stats_cache:
        _stats_cache[project_id] = WritingStats(project_id)
    return _stats_cache[project_id]
