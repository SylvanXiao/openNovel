# -*- coding: utf-8 -*-
"""
伏笔追踪增强版
自动从章节提取伏笔，追踪伏笔状态（已埋/已收/未收）
"""
import os
import json
import re
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class Foreshadowing:
    """伏笔条目"""
    id: str
    description: str           # 伏笔描述
    planted_chapter: str       # 埋设章节
    planted_date: str          # 埋设日期
    payoff_chapter: str = ""   # 回收章节
    payoff_date: str = ""      # 回收日期
    status: str = "planted"    # 状态：planted(已埋)/payoff(已收)/pending(未收)
    importance: int = 2        # 重要性 1-3
    notes: str = ""            # 备注


class ForeshadowingTracker:
    """
    伏笔追踪器
    
    功能：
    1. 自动从章节提取伏笔
    2. 追踪伏笔状态
    3. 统计未回收伏笔
    4. 提醒作者回收伏笔
    """
    
    # 伏笔关键词模式
    FORESHADOWING_PATTERNS = [
        # 悬念类
        r"[^。！？]*(似乎|好像|仿佛|似乎在暗示|隐隐)[^。！？]*[。！？]",
        # 未来类
        r"[^。！？]*(不久之后|后来|多年以后|未来|将来)[^。！？]*[。！？]",
        # 疑问类
        r"[^。！？]*(难道|莫非|难道说)[^。！？]*[？]",
        # 隐藏类
        r"[^。！？]*(秘密|隐藏|暗藏|暗中)[^。！？]*[。！？]",
        # 预兆类
        r"[^。！？]*(预兆|征兆|异象|异常)[^。！？]*[。！？]",
    ]
    
    def __init__(self, project_id: str, projects_root: str = "./projects"):
        self.project_id = project_id
        self.project_dir = os.path.join(projects_root, project_id)
        self.fs_dir = os.path.join(self.project_dir, "foreshadowing")
        self.items: List[Foreshadowing] = []
        self._loaded = False
    
    def _ensure_dir(self):
        os.makedirs(self.fs_dir, exist_ok=True)
    
    def _load(self):
        """加载伏笔记录"""
        if self._loaded:
            return
        
        self._ensure_dir()
        self.items = []
        
        fs_file = os.path.join(self.fs_dir, "foreshadowings.json")
        if os.path.exists(fs_file):
            with open(fs_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                for item_data in data.get("items", []):
                    item = Foreshadowing(**item_data)
                    self.items.append(item)
        
        self._loaded = True
    
    def _save(self):
        """保存伏笔记录"""
        self._ensure_dir()
        fs_file = os.path.join(self.fs_dir, "foreshadowings.json")
        
        data = {
            "project_id": self.project_id,
            "updated_at": datetime.now().isoformat(),
            "items": [asdict(item) for item in self.items],
        }
        
        with open(fs_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def extract_from_text(self, text: str, chapter: str) -> List[Foreshadowing]:
        """
        从章节文本中提取伏笔
        
        Args:
            text: 章节文本
            chapter: 章节名
            
        Returns:
            提取到的伏笔列表
        """
        self._load()
        
        found = []
        
        for pattern in self.FORESHADOWING_PATTERNS:
            for match in re.finditer(pattern, text):
                sentence = match.group(0).strip()
                
                # 过滤太短的句子
                if len(sentence) < 10:
                    continue
                
                # 生成ID
                fs_id = f"fs_{len(self.items) + len(found) + 1:04d}"
                
                # 检查是否已存在
                if any(item.description == sentence for item in self.items + found):
                    continue
                
                item = Foreshadowing(
                    id=fs_id,
                    description=sentence[:200],  # 限制长度
                    planted_chapter=chapter,
                    planted_date=datetime.now().isoformat(),
                    status="planted",
                    importance=2,
                )
                
                found.append(item)
        
        # 保存新提取的伏笔
        self.items.extend(found)
        self._save()
        
        return found
    
    def mark_payoff(self, fs_id: str, chapter: str) -> Optional[Foreshadowing]:
        """标记伏笔已回收"""
        self._load()
        
        for item in self.items:
            if item.id == fs_id:
                item.status = "payoff"
                item.payoff_chapter = chapter
                item.payoff_date = datetime.now().isoformat()
                self._save()
                return item
        
        return None
    
    def list_by_status(self, status: str = None) -> List[Foreshadowing]:
        """按状态列出伏笔"""
        self._load()
        
        if status:
            return [item for item in self.items if item.status == status]
        return self.items
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        self._load()
        
        stats = {
            "total": len(self.items),
            "planted": 0,
            "payoff": 0,
            "pending": 0,
        }
        
        for item in self.items:
            if item.status == "planted":
                stats["planted"] += 1
            elif item.status == "payoff":
                stats["payoff"] += 1

        # pending 此前从未赋值，恒为 0；未回收 = 已埋未收，与 /tracking/status 口径一致
        stats["pending"] = stats["planted"]
        
        # 计算回收率
        if stats["total"] > 0:
            stats["payoff_rate"] = round(stats["payoff"] / stats["total"] * 100, 1)
        else:
            stats["payoff_rate"] = 0
        
        return stats
    
    def get_long_unresolved(self, min_chapters: int = 10) -> List[Foreshadowing]:
        """
        获取长期未回收的伏笔（提醒作者）
        
        Args:
            min_chapters: 最少多少章未回收就算"长期"
        """
        self._load()
        
        # 简化版：返回所有已埋未收的
        unresolved = [item for item in self.items if item.status == "planted"]
        
        # 按重要性排序
        unresolved.sort(key=lambda x: x.importance, reverse=True)
        
        return unresolved[:min_chapters]
    
    def add_manual(self, description: str, chapter: str,
                   importance: int = 2) -> Foreshadowing:
        """手动添加伏笔"""
        self._load()
        
        fs_id = f"fs_{len(self.items) + 1:04d}"
        
        item = Foreshadowing(
            id=fs_id,
            description=description,
            planted_chapter=chapter,
            planted_date=datetime.now().isoformat(),
            status="planted",
            importance=importance,
        )
        
        self.items.append(item)
        self._save()
        
        return item


# 全局缓存
_fs_cache: Dict[str, ForeshadowingTracker] = {}

def get_foreshadowing_tracker(project_id: str) -> ForeshadowingTracker:
    """获取伏笔追踪器（带缓存）"""
    if project_id not in _fs_cache:
        _fs_cache[project_id] = ForeshadowingTracker(project_id)
    return _fs_cache[project_id]
