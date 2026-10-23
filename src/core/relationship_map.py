# -*- coding: utf-8 -*-
"""
角色关系图谱
可视化角色之间的关系：师徒、父子、敌对、恋人等
"""
import os
import json
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class Character:
    """角色"""
    name: str
    role: str            # 角色定位：主角/配角/反派/路人
    description: str = ""
    avatar_color: str = "#4A90D9"  # 头像颜色


@dataclass
class Relationship:
    """角色关系"""
    id: str
    from_character: str    # 源角色
    to_character: str       # 目标角色
    relation_type: str     # 关系类型：师徒/父子/敌对/恋人/朋友/兄弟/姐妹/上下级
    description: str = ""
    strength: int = 2      # 关系强度 1-3


class CharacterRelationshipMap:
    """
    角色关系图谱
    
    功能：
    1. 管理角色列表
    2. 管理角色之间的关系
    3. 生成图谱数据
    4. 关系可视化
    """
    
    # 关系类型定义
    RELATION_TYPES = {
        "师徒": {"color": "#FF6B6B", "icon": "🎓"},
        "父子": {"color": "#4ECDC4", "icon": "👨‍👦"},
        "母子": {"color": "#95E1D3", "icon": "👩‍👦"},
        "兄弟": {"color": "#F38181", "icon": "👬"},
        "姐妹": {"color": "#AA96DA", "icon": "👭"},
        "恋人": {"color": "#FCBAD3", "icon": "💕"},
        "夫妻": {"color": "#FFB6B9", "icon": "💑"},
        "敌对": {"color": "#FF4757", "icon": "⚔️"},
        "朋友": {"color": "#2ED573", "icon": "🤝"},
        "上下级": {"color": "#70A1FF", "icon": "👔"},
        "同门": {"color": "#5352ED", "icon": "🏯"},
    }
    
    def __init__(self, project_id: str, projects_root: str = "./projects"):
        self.project_id = project_id
        self.project_dir = os.path.join(projects_root, project_id)
        self.rm_dir = os.path.join(self.project_dir, "relationships")
        self.characters: Dict[str, Character] = {}
        self.relationships: List[Relationship] = []
        self._loaded = False
    
    def _ensure_dir(self):
        os.makedirs(self.rm_dir, exist_ok=True)
    
    def _load(self):
        """加载数据"""
        if self._loaded:
            return
        
        self._ensure_dir()
        self.characters = {}
        self.relationships = []
        
        # 加载角色
        char_file = os.path.join(self.rm_dir, "characters.json")
        if os.path.exists(char_file):
            with open(char_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                for char_data in data.get("characters", []):
                    char = Character(**char_data)
                    self.characters[char.name] = char
        
        # 加载关系
        rel_file = os.path.join(self.rm_dir, "relationships.json")
        if os.path.exists(rel_file):
            with open(rel_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                for rel_data in data.get("relationships", []):
                    rel = Relationship(**rel_data)
                    self.relationships.append(rel)
        
        self._loaded = True
    
    def _save(self):
        """保存数据"""
        self._ensure_dir()
        
        # 保存角色
        char_file = os.path.join(self.rm_dir, "characters.json")
        char_data = {
            "project_id": self.project_id,
            "updated_at": datetime.now().isoformat(),
            "characters": [asdict(c) for c in self.characters.values()],
        }
        with open(char_file, "w", encoding="utf-8") as f:
            json.dump(char_data, f, ensure_ascii=False, indent=2)
        
        # 保存关系
        rel_file = os.path.join(self.rm_dir, "relationships.json")
        rel_data = {
            "project_id": self.project_id,
            "updated_at": datetime.now().isoformat(),
            "relationships": [asdict(r) for r in self.relationships],
        }
        with open(rel_file, "w", encoding="utf-8") as f:
            json.dump(rel_data, f, ensure_ascii=False, indent=2)
    
    def add_character(self, name: str, role: str = "配角",
                      description: str = "") -> Character:
        """添加角色"""
        self._load()
        
        char = Character(
            name=name,
            role=role,
            description=description,
        )
        
        self.characters[name] = char
        self._save()
        
        return char
    
    def add_relationship(self, from_char: str, to_char: str,
                         relation_type: str, description: str = "",
                         strength: int = 2) -> Relationship:
        """添加角色关系"""
        self._load()
        
        # 确保角色存在
        if from_char not in self.characters:
            self.add_character(from_char)
        if to_char not in self.characters:
            self.add_character(to_char)
        
        rel_id = f"rel_{len(self.relationships) + 1:04d}"
        
        rel = Relationship(
            id=rel_id,
            from_character=from_char,
            to_character=to_char,
            relation_type=relation_type,
            description=description,
            strength=strength,
        )
        
        self.relationships.append(rel)
        self._save()
        
        return rel
    
    def get_character_relations(self, character_name: str) -> List[Relationship]:
        """获取某角色的所有关系"""
        self._load()
        
        return [r for r in self.relationships
                if r.from_character == character_name or r.to_character == character_name]
    
    def get_graph_data(self) -> Dict:
        """
        获取图谱数据（用于可视化）
        
        Returns:
            {
                "nodes": [{"id": "李明", "label": "李明", "role": "主角"}],
                "edges": [{"from": "李明", "to": "王老头", "relation": "师徒"}]
            }
        """
        self._load()
        
        nodes = []
        for char in self.characters.values():
            nodes.append({
                "id": char.name,
                "label": char.name,
                "role": char.role,
                "color": char.avatar_color,
            })
        
        edges = []
        for rel in self.relationships:
            edges.append({
                "from": rel.from_character,
                "to": rel.to_character,
                "relation": rel.relation_type,
                "description": rel.description,
                "strength": rel.strength,
            })
        
        return {
            "nodes": nodes,
            "edges": edges,
            "relation_types": self.RELATION_TYPES,
        }
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        self._load()
        
        # 按关系类型统计
        rel_types = {}
        for rel in self.relationships:
            rt = rel.relation_type
            rel_types[rt] = rel_types.get(rt, 0) + 1
        
        return {
            "total_characters": len(self.characters),
            "total_relationships": len(self.relationships),
            "by_type": rel_types,
        }
    
    def list_characters(self) -> List[Character]:
        """列出所有角色"""
        self._load()
        return list(self.characters.values())


# 全局缓存
_rm_cache: Dict[str, CharacterRelationshipMap] = {}

def get_relationship_map(project_id: str) -> CharacterRelationshipMap:
    """获取角色关系图谱（带缓存）"""
    if project_id not in _rm_cache:
        _rm_cache[project_id] = CharacterRelationshipMap(project_id)
    return _rm_cache[project_id]
