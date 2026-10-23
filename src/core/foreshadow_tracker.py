# -*- coding: utf-8 -*-
"""
伏笔回收统计
统计伏笔埋设和回收情况，避免烂尾
"""
from typing import Dict, List
from dataclasses import dataclass
from datetime import datetime


@dataclass
class Foreshadow:
    """伏笔记录"""
    id: str                    # 伏笔ID
    description: str            # 伏笔描述
    planted_chapter: int        # 埋设章节
    planted_date: str          # 埋设日期
    resolved_chapter: int       # 回收章节（0=未回收）
    resolved_date: str          # 回收日期
    status: str                 # 状态：未回收/已回收


class ForeshadowTracker:
    """
    伏笔回收统计
    
    功能：
    1. 记录伏笔埋设
    2. 记录伏笔回收
    3. 统计伏笔回收率
    4. 提醒未回收的伏笔
    """
    
    def __init__(self):
        self.foreshadows = []
        self.next_id = 1
    
    def plant(self, description: str, chapter: int) -> Dict:
        """
        埋设伏笔
        
        Args:
            description: 伏笔描述
            chapter: 埋设章节
            
        Returns:
            伏笔记录
        """
        f = Foreshadow(
            id=f"F{self.next_id:03d}",
            description=description,
            planted_chapter=chapter,
            planted_date=datetime.now().strftime("%Y-%m-%d"),
            resolved_chapter=0,
            resolved_date="",
            status="未回收",
        )
        self.foreshadows.append(f)
        self.next_id += 1
        
        return {
            "id": f.id,
            "description": f.description,
            "planted_chapter": f.planted_chapter,
            "status": f.status,
        }
    
    def resolve(self, foreshadow_id: str, chapter: int) -> Dict:
        """
        回收伏笔
        
        Args:
            foreshadow_id: 伏笔ID
            chapter: 回收章节
            
        Returns:
            更新后的伏笔
        """
        for f in self.foreshadows:
            if f.id == foreshadow_id:
                f.resolved_chapter = chapter
                f.resolved_date = datetime.now().strftime("%Y-%m-%d")
                f.status = "已回收"
                return {
                    "id": f.id,
                    "description": f.description,
                    "planted_chapter": f.planted_chapter,
                    "resolved_chapter": f.resolved_chapter,
                    "status": f.status,
                }
        return {"error": f"未找到伏笔: {foreshadow_id}"}
    
    def get_stats(self) -> Dict:
        """
        获取统计
        
        Returns:
            伏笔统计
        """
        total = len(self.foreshadows)
        resolved = sum(1 for f in self.foreshadows if f.status == "已回收")
        unresolved = total - resolved
        rate = round(resolved / total * 100, 1) if total > 0 else 0
        
        unresolved_list = [
            {"id": f.id, "description": f.description, "planted_chapter": f.planted_chapter}
            for f in self.foreshadows if f.status == "未回收"
        ]
        
        return {
            "total": total,
            "resolved": resolved,
            "unresolved": unresolved,
            "recovery_rate": rate,
            "unresolved_list": unresolved_list,
        }
