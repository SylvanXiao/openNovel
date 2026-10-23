# -*- coding: utf-8 -*-
"""
知识库系统
借鉴WorkBuddy的知识库，用户可以上传参考资料，AI自动学习并引用
"""
import os
import json
import hashlib
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class KnowledgeEntry:
    """知识条目"""
    id: str
    title: str
    content: str
    category: str          # 分类：reference/note/outline/character
    source: str            # 来源：用户上传/手动添加/自动生成
    tags: List[str]
    created_at: str
    updated_at: str
    
    def to_dict(self):
        return asdict(self)


class KnowledgeBase:
    """
    知识库管理器
    
    功能：
    1. 添加知识条目
    2. 搜索知识条目
    3. 按分类浏览
    4. 对话时自动引用相关知识
    """
    
    def __init__(self, project_id: str, projects_root: str = "./projects"):
        self.project_id = project_id
        self.project_dir = os.path.join(projects_root, project_id)
        self.kb_dir = os.path.join(self.project_dir, "knowledge")
        self.entries: Dict[str, KnowledgeEntry] = {}
        self._loaded = False
    
    def _ensure_dir(self):
        """确保知识库目录存在"""
        os.makedirs(self.kb_dir, exist_ok=True)
    
    def _load(self):
        """加载知识库"""
        if self._loaded:
            return
        
        self._ensure_dir()
        self.entries = {}
        
        kb_file = os.path.join(self.kb_dir, "index.json")
        if os.path.exists(kb_file):
            with open(kb_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                for entry_data in data.get("entries", []):
                    entry = KnowledgeEntry(**entry_data)
                    self.entries[entry.id] = entry
        
        self._loaded = True
    
    def _save(self):
        """保存知识库"""
        self._ensure_dir()
        kb_file = os.path.join(self.kb_dir, "index.json")
        
        data = {
            "project_id": self.project_id,
            "updated_at": datetime.now().isoformat(),
            "entries": [e.to_dict() for e in self.entries.values()],
        }
        
        with open(kb_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def add_entry(self, title: str, content: str, category: str = "reference",
                  source: str = "user", tags: List[str] = None) -> KnowledgeEntry:
        """添加知识条目"""
        self._load()
        
        # 生成ID
        entry_id = hashlib.md5(f"{title}{datetime.now()}".encode()).hexdigest()[:8]
        
        entry = KnowledgeEntry(
            id=entry_id,
            title=title,
            content=content,
            category=category,
            source=source,
            tags=tags or [],
            created_at=datetime.now().isoformat(),
            updated_at=datetime.now().isoformat(),
        )
        
        self.entries[entry_id] = entry
        self._save()
        
        return entry
    
    def search(self, query: str, limit: int = 5) -> List[KnowledgeEntry]:
        """搜索知识条目"""
        self._load()
        
        query_lower = query.lower()
        results = []
        
        for entry in self.entries.values():
            # 简单的关键词匹配
            score = 0
            if query_lower in entry.title.lower():
                score += 10
            if query_lower in entry.content.lower():
                score += 5
            for tag in entry.tags:
                if query_lower in tag.lower():
                    score += 3
            
            if score > 0:
                results.append((score, entry))
        
        # 按相关度排序
        results.sort(key=lambda x: x[0], reverse=True)
        
        return [entry for score, entry in results[:limit]]
    
    def list_by_category(self, category: str = None) -> List[KnowledgeEntry]:
        """按分类列出知识条目"""
        self._load()
        
        if category:
            return [e for e in self.entries.values() if e.category == category]
        return list(self.entries.values())
    
    def get_entry(self, entry_id: str) -> Optional[KnowledgeEntry]:
        """获取单个知识条目"""
        self._load()
        return self.entries.get(entry_id)
    
    def delete_entry(self, entry_id: str) -> bool:
        """删除知识条目"""
        self._load()
        if entry_id in self.entries:
            del self.entries[entry_id]
            self._save()
            return True
        return False
    
    def get_relevant_context(self, query: str, max_length: int = 1000) -> str:
        """
        获取与查询相关的知识上下文（用于对话注入）
        
        Args:
            query: 用户查询
            max_length: 最大长度
            
        Returns:
            相关知识的摘要
        """
        results = self.search(query, limit=3)
        
        if not results:
            return ""
        
        parts = []
        current_length = 0
        
        for entry in results:
            if current_length >= max_length:
                break
            
            part = f"【知识：{entry.title}】\n{entry.content[:300]}"
            parts.append(part)
            current_length += len(part)
        
        return "\n\n---\n\n".join(parts)
    
    def get_stats(self) -> Dict:
        """获取知识库统计"""
        self._load()
        
        categories = {}
        for entry in self.entries.values():
            cat = entry.category
            categories[cat] = categories.get(cat, 0) + 1
        
        return {
            "total": len(self.entries),
            "categories": categories,
        }


# 全局缓存
_kb_cache: Dict[str, KnowledgeBase] = {}

def get_knowledge_base(project_id: str) -> KnowledgeBase:
    """获取知识库（带缓存）"""
    if project_id not in _kb_cache:
        _kb_cache[project_id] = KnowledgeBase(project_id)
    return _kb_cache[project_id]
