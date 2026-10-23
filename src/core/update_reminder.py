# -*- coding: utf-8 -*-
"""
更新提醒器
定时提醒更新，防止断更
"""
from typing import Dict, List
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass
class UpdateReminder:
    """更新提醒"""
    id: str                    # 提醒ID
    name: str                  # 提醒名称
    last_update: str            # 上次更新日期
    interval_days: int          # 间隔天数
    next_update: str            # 下次更新日期
    status: str                 # 状态：正常/断更提醒


class UpdateReminderManager:
    """
    更新提醒器
    
    功能：
    1. 设置更新提醒
    2. 计算下次更新时间
    3. 检测是否断更
    """
    
    def __init__(self):
        self.reminders = []
        self.next_id = 1
    
    def add_reminder(self, name: str, interval_days: int = 1) -> Dict:
        """
        添加提醒
        
        Args:
            name: 提醒名称
            interval_days: 更新间隔（天）
            
        Returns:
            提醒记录
        """
        today = datetime.now()
        r = UpdateReminder(
            id=f"R{self.next_id:03d}",
            name=name,
            last_update=today.strftime("%Y-%m-%d"),
            interval_days=interval_days,
            next_update=(today + timedelta(days=interval_days)).strftime("%Y-%m-%d"),
            status="正常",
        )
        self.reminders.append(r)
        self.next_id += 1
        
        return {
            "id": r.id,
            "name": r.name,
            "interval_days": r.interval_days,
            "last_update": r.last_update,
            "next_update": r.next_update,
            "status": r.status,
        }
    
    def mark_updated(self, reminder_id: str) -> Dict:
        """
        标记已更新
        
        Args:
            reminder_id: 提醒ID
            
        Returns:
            更新后的提醒
        """
        for r in self.reminders:
            if r.id == reminder_id:
                today = datetime.now()
                r.last_update = today.strftime("%Y-%m-%d")
                r.next_update = (today + timedelta(days=r.interval_days)).strftime("%Y-%m-%d")
                r.status = "正常"
                return {
                    "id": r.id,
                    "name": r.name,
                    "last_update": r.last_update,
                    "next_update": r.next_update,
                    "status": r.status,
                }
        return {"error": f"未找到提醒: {reminder_id}"}
    
    def check_overdue(self) -> List[Dict]:
        """
        检查逾期提醒
        
        Returns:
            逾期提醒列表
        """
        today = datetime.now().strftime("%Y-%m-%d")
        overdue = []
        
        for r in self.reminders:
            if r.next_update <= today:
                r.status = "断更提醒"
                overdue.append({
                    "id": r.id,
                    "name": r.name,
                    "last_update": r.last_update,
                    "next_update": r.next_update,
                    "status": r.status,
                })
        
        return overdue
