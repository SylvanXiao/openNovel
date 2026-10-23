# -*- coding: utf-8 -*-
"""
敏感词管理后台
用户可以自定义敏感词库，管理敏感词分类
"""
import os
import json
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class SensitiveWord:
    """敏感词条目"""
    word: str
    category: str          # 分类：政治/色情/暴力/广告/自定义
    level: int             # 级别：1-3（3最严重）
    enabled: bool = True
    created_at: str = ""
    updated_at: str = ""
    
    def to_dict(self):
        return asdict(self)


class SensitiveWordManager:
    """
    敏感词管理器
    
    功能：
    1. 系统默认敏感词库
    2. 用户自定义敏感词
    3. 分类管理
    4. 导入导出
    """
    
    # 默认敏感词分类
    DEFAULT_CATEGORIES = ["政治", "色情", "暴力", "广告", "自定义"]
    
    # 默认敏感词库（示例）
    DEFAULT_WORDS = {
        "政治": ["示例政治敏感词1", "示例政治敏感词2"],
        "色情": ["示例色情敏感词1", "示例色情敏感词2"],
        "暴力": ["示例暴力敏感词1", "示例暴力敏感词2"],
        "广告": ["加微信", "加QQ", "扫码", "联系方式"],
    }
    
    def __init__(self, data_dir: str = "./data/sensitive_words"):
        self.data_dir = data_dir
        self.words: Dict[str, SensitiveWord] = {}
        self.categories: List[str] = list(self.DEFAULT_CATEGORIES)
        self._loaded = False
    
    def _ensure_dir(self):
        os.makedirs(self.data_dir, exist_ok=True)
    
    def _load(self):
        """加载敏感词库"""
        if self._loaded:
            return
        
        self._ensure_dir()
        self.words = {}
        
        # 加载默认词库
        for cat, words in self.DEFAULT_WORDS.items():
            for word in words:
                self.words[word] = SensitiveWord(
                    word=word,
                    category=cat,
                    level=2,
                    enabled=True,
                    created_at=datetime.now().isoformat(),
                    updated_at=datetime.now().isoformat(),
                )
        
        # 加载用户自定义词库
        custom_file = os.path.join(self.data_dir, "custom_words.json")
        if os.path.exists(custom_file):
            with open(custom_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                for word_data in data.get("words", []):
                    word = SensitiveWord(**word_data)
                    self.words[word.word] = word
        
        self._loaded = True
    
    def _save_custom(self):
        """保存用户自定义词库"""
        self._ensure_dir()
        custom_file = os.path.join(self.data_dir, "custom_words.json")
        
        # 只保存用户自定义的（不是默认的）
        custom_words = {}
        for word, entry in self.words.items():
            if entry.category == "自定义":
                custom_words[word] = entry.to_dict()
        
        data = {
            "updated_at": datetime.now().isoformat(),
            "words": list(custom_words.values()),
        }
        
        with open(custom_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def add_word(self, word: str, category: str = "自定义",
                 level: int = 2) -> SensitiveWord:
        """添加敏感词"""
        self._load()
        
        if word in self.words:
            return self.words[word]
        
        entry = SensitiveWord(
            word=word,
            category=category,
            level=level,
            enabled=True,
            created_at=datetime.now().isoformat(),
            updated_at=datetime.now().isoformat(),
        )
        
        self.words[word] = entry
        
        if category == "自定义":
            self._save_custom()
        
        return entry
    
    def delete_word(self, word: str) -> bool:
        """删除敏感词"""
        self._load()
        if word in self.words:
            del self.words[word]
            self._save_custom()
            return True
        return False
    
    def update_word(self, word: str, category: str = None,
                    level: int = None, enabled: bool = None) -> Optional[SensitiveWord]:
        """更新敏感词"""
        self._load()
        
        if word not in self.words:
            return None
        
        entry = self.words[word]
        
        if category is not None:
            entry.category = category
        if level is not None:
            entry.level = level
        if enabled is not None:
            entry.enabled = enabled
        
        entry.updated_at = datetime.now().isoformat()
        
        if entry.category == "自定义":
            self._save_custom()
        
        return entry
    
    def list_words(self, category: str = None,
                   enabled_only: bool = True) -> List[SensitiveWord]:
        """列出敏感词"""
        self._load()
        
        words = list(self.words.values())
        
        if category:
            words = [w for w in words if w.category == category]
        
        if enabled_only:
            words = [w for w in words if w.enabled]
        
        return words
    
    def check_text(self, text: str) -> Dict:
        """
        检查文本中的敏感词
        
        Returns:
            {
                "has_sensitive": bool,
                "found_words": [{"word": "xxx", "category": "xxx", "level": 2}],
                "total_count": 5,
                "risk_level": "high/medium/low"
            }
        """
        self._load()
        
        found = []
        for word, entry in self.words.items():
            if not entry.enabled:
                continue
            if word in text:
                found.append({
                    "word": word,
                    "category": entry.category,
                    "level": entry.level,
                })
        
        # 计算风险等级
        risk_level = "low"
        if found:
            max_level = max(w["level"] for w in found)
            if max_level >= 3:
                risk_level = "high"
            elif max_level >= 2:
                risk_level = "medium"
        
        return {
            "has_sensitive": len(found) > 0,
            "found_words": found,
            "total_count": len(found),
            "risk_level": risk_level,
        }
    
    def get_categories(self) -> List[str]:
        """获取所有分类"""
        self._load()
        return self.categories
    
    def add_category(self, category: str):
        """添加分类"""
        self._load()
        if category not in self.categories:
            self.categories.append(category)
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        self._load()
        
        stats = {
            "total": len(self.words),
            "by_category": {},
            "enabled": 0,
        }
        
        for word, entry in self.words.items():
            cat = entry.category
            stats["by_category"][cat] = stats["by_category"].get(cat, 0) + 1
            if entry.enabled:
                stats["enabled"] += 1
        
        return stats
    
    def export_words(self, format: str = "json") -> str:
        """导出敏感词库"""
        self._load()
        
        data = {
            "categories": self.categories,
            "words": [w.to_dict() for w in self.words.values()],
            "exported_at": datetime.now().isoformat(),
        }
        
        return json.dumps(data, ensure_ascii=False, indent=2)
    
    def import_words(self, json_str: str) -> int:
        """导入敏感词库"""
        self._load()
        
        data = json.loads(json_str)
        imported = 0
        
        for word_data in data.get("words", []):
            word = word_data.get("word")
            if word:
                self.add_word(
                    word=word,
                    category=word_data.get("category", "自定义"),
                    level=word_data.get("level", 2),
                )
                imported += 1
        
        return imported


# 全局单例
_manager: Optional[SensitiveWordManager] = None

def get_sensitive_word_manager() -> SensitiveWordManager:
    """获取全局敏感词管理器"""
    global _manager
    if _manager is None:
        _manager = SensitiveWordManager()
    return _manager
