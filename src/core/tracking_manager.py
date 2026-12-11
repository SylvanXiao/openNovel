# -*- coding: utf-8 -*-
"""
追踪表管理器 - 管理伏笔、角色状态、创作日志
"""
import json
import os
from src.core import storage
from src.utils.atomic_io import atomic_write_json
from datetime import datetime
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict, field
from enum import Enum

class ForeshadowStatus(Enum):
    """伏笔状态"""
    PLANTED = "planted"      # 已埋设
    RESOLVED = "resolved"    # 已回收
    PENDING = "pending"      # 待回收

@dataclass
class Foreshadow:
    """伏笔记录"""
    id: str
    description: str
    planted_chapter: int
    planted_context: str = ""
    resolved_chapter: Optional[int] = None
    resolved_context: str = ""
    status: ForeshadowStatus = ForeshadowStatus.PLANTED
    importance: str = "medium"  # high, medium, low
    expected_chapter: Optional[int] = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self):
        d = asdict(self)
        d["status"] = self.status.value
        return d
    
    @classmethod
    def from_dict(cls, d):
        d = d.copy()
        d["status"] = ForeshadowStatus(d.get("status", "planted"))
        return cls(**d)

@dataclass
class CharacterState:
    """角色状态"""
    name: str
    current_chapter: int = 0
    location: str = ""
    abilities: List[str] = field(default_factory=list)
    relationships: Dict[str, str] = field(default_factory=dict)
    development_stage: str = ""
    growth_milestones: List[Dict[str, Any]] = field(default_factory=list)
    last_updated: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self):
        return asdict(self)
    
    @classmethod
    def from_dict(cls, d):
        return cls(**d)

@dataclass
class CreationLog:
    """创作日志"""
    timestamp: str
    phase: str
    action: str
    chapter: str = ""
    word_count: int = 0
    primary_agent: str = ""
    model_used: str = ""
    review_status: str = ""
    user_feedback: str = ""
    
    def to_dict(self):
        return asdict(self)

class TrackingManager:
    """追踪表管理器"""
    
    def __init__(self, project_dir: str):
        self.project_dir = project_dir
        self.tracking_dir = os.path.join(project_dir, "tracking")
        self.foreshadows: Dict[str, Foreshadow] = {}
        self.characters: Dict[str, CharacterState] = {}
        self.logs: List[CreationLog] = []
        
        self._ensure_dirs()
        self._load_data()
    
    def _ensure_dirs(self):
        """确保目录存在"""
        os.makedirs(self.tracking_dir, exist_ok=True)
    
    def _load_data(self):
        """加载追踪数据"""
        # 加载伏笔
        foreshadow_file = os.path.join(self.tracking_dir, "伏笔追踪.json")
        data = storage.read_json(foreshadow_file, default=None)
        if isinstance(data, dict):
            self.foreshadows = {
                k: Foreshadow.from_dict(v) for k, v in data.get("foreshadows", {}).items()
            }

        # 加载角色状态
        character_file = os.path.join(self.tracking_dir, "角色状态.json")
        data = storage.read_json(character_file, default=None)
        if isinstance(data, dict):
            self.characters = {
                k: CharacterState.from_dict(v) for k, v in data.get("characters", {}).items()
            }

        # 加载创作日志
        log_file = os.path.join(self.tracking_dir, "创作日志.json")
        data = storage.read_json(log_file, default=None)
        if isinstance(data, dict):
            self.logs = [CreationLog(**log) for log in data.get("logs", [])]
    
    def _save_foreshadows(self):
        """保存伏笔数据"""
        foreshadow_file = os.path.join(self.tracking_dir, "伏笔追踪.json")
        data = {
            "project": os.path.basename(self.project_dir),
            "foreshadows": {k: v.to_dict() for k, v in self.foreshadows.items()},
            "statistics": self._get_foreshadow_stats()
        }
        atomic_write_json(foreshadow_file, data)
    
    def _save_characters(self):
        """保存角色状态"""
        character_file = os.path.join(self.tracking_dir, "角色状态.json")
        data = {
            "project": os.path.basename(self.project_dir),
            "characters": {k: v.to_dict() for k, v in self.characters.items()},
            "updated_at": datetime.now().isoformat()
        }
        atomic_write_json(character_file, data)
    
    def _save_logs(self):
        """保存创作日志"""
        log_file = os.path.join(self.tracking_dir, "创作日志.json")
        stats = self._get_log_stats()
        data = {
            "project": os.path.basename(self.project_dir),
            "logs": [log.to_dict() for log in self.logs],
            "statistics": stats
        }
        atomic_write_json(log_file, data)
    
    # ========== 伏笔管理 ==========
    
    def add_foreshadow(
        self,
        description: str,
        planted_chapter: int,
        planted_context: str = "",
        importance: str = "medium",
        expected_chapter: int = None
    ) -> Foreshadow:
        """添加伏笔"""
        fid = f"f{len(self.foreshadows) + 1:03d}"
        foreshadow = Foreshadow(
            id=fid,
            description=description,
            planted_chapter=planted_chapter,
            planted_context=planted_context,
            importance=importance,
            expected_chapter=expected_chapter
        )
        self.foreshadows[fid] = foreshadow
        self._save_foreshadows()
        return foreshadow
    
    def resolve_foreshadow(
        self,
        fid: str,
        resolved_chapter: int,
        resolved_context: str = ""
    ) -> Optional[Foreshadow]:
        """回收伏笔"""
        if fid not in self.foreshadows:
            return None
        
        foreshadow = self.foreshadows[fid]
        foreshadow.resolved_chapter = resolved_chapter
        foreshadow.resolved_context = resolved_context
        foreshadow.status = ForeshadowStatus.RESOLVED
        self._save_foreshadows()
        return foreshadow
    
    def get_pending_foreshadows(self) -> List[Foreshadow]:
        """获取待回收的伏笔"""
        return [f for f in self.foreshadows.values() if f.status == ForeshadowStatus.PENDING]
    
    def get_foreshadows_for_chapter(self, chapter: int) -> Dict[str, List[Foreshadow]]:
        """获取与指定章节相关的伏笔"""
        return {
            "planted": [f for f in self.foreshadows.values() if f.planted_chapter == chapter],
            "resolved": [f for f in self.foreshadows.values() if f.resolved_chapter == chapter],
            "expected": [f for f in self.foreshadows.values() 
                        if f.expected_chapter == chapter and f.status != ForeshadowStatus.RESOLVED]
        }
    
    def _get_foreshadow_stats(self) -> Dict[str, Any]:
        """获取伏笔统计"""
        total = len(self.foreshadows)
        planted = len([f for f in self.foreshadows.values() if f.status == ForeshadowStatus.PLANTED])
        resolved = len([f for f in self.foreshadows.values() if f.status == ForeshadowStatus.RESOLVED])
        pending = len([f for f in self.foreshadows.values() if f.status == ForeshadowStatus.PENDING])
        
        return {
            "total": total,
            "planted": planted,
            "resolved": resolved,
            "pending": pending,
            "resolution_rate": round(resolved / total * 100, 1) if total > 0 else 0
        }
    
    # ========== 角色状态管理 ==========
    
    def init_character(self, name: str, **kwargs) -> CharacterState:
        """初始化角色状态"""
        char = CharacterState(name=name, **kwargs)
        self.characters[name] = char
        self._save_characters()
        return char
    
    def update_character(self, name: str, **kwargs) -> Optional[CharacterState]:
        """更新角色状态"""
        if name not in self.characters:
            return None
        
        char = self.characters[name]
        for key, value in kwargs.items():
            if hasattr(char, key):
                setattr(char, key, value)
        char.last_updated = datetime.now().isoformat()
        self._save_characters()
        return char
    
    def add_milestone(self, name: str, chapter: int, event: str) -> Optional[CharacterState]:
        """添加角色成长里程碑"""
        if name not in self.characters:
            return None
        
        char = self.characters[name]
        char.growth_milestones.append({
            "chapter": chapter,
            "event": event,
            "timestamp": datetime.now().isoformat()
        })
        self._save_characters()
        return char
    
    def update_relationship(self, name: str, target: str, relationship: str) -> Optional[CharacterState]:
        """更新角色关系"""
        if name not in self.characters:
            return None
        
        char = self.characters[name]
        char.relationships[target] = relationship
        self._save_characters()
        return char
    
    # ========== 创作日志管理 ==========
    
    def add_log(
        self,
        phase: str,
        action: str,
        chapter: str = "",
        word_count: int = 0,
        primary_agent: str = "",
        model_used: str = "",
        review_status: str = "",
        user_feedback: str = ""
    ) -> CreationLog:
        """添加创作日志"""
        log = CreationLog(
            timestamp=datetime.now().isoformat(),
            phase=phase,
            action=action,
            chapter=chapter,
            word_count=word_count,
            primary_agent=primary_agent,
            model_used=model_used,
            review_status=review_status,
            user_feedback=user_feedback
        )
        self.logs.append(log)
        self._save_logs()
        return log
    
    def _get_log_stats(self) -> Dict[str, Any]:
        """获取日志统计"""
        total_words = sum(log.word_count for log in self.logs)
        
        return {
            "total_entries": len(self.logs),
            "total_words": total_words,
            "phases": list(set(log.phase for log in self.logs)),
            "last_updated": self.logs[-1].timestamp if self.logs else None
        }
    
    # ========== 综合查询 ==========
    
    def get_project_status(self) -> Dict[str, Any]:
        """获取项目整体状态"""
        return {
            "foreshadows": self._get_foreshadow_stats(),
            "characters": {
                "total": len(self.characters),
                "names": list(self.characters.keys())
            },
            "logs": self._get_log_stats()
        }
    
    def export_summary(self) -> str:
        """导出追踪摘要"""
        stats = self.get_project_status()
        
        summary = f"""# 项目追踪摘要

## 伏笔统计
- 总数: {stats['foreshadows']['total']}
- 已埋设: {stats['foreshadows']['planted']}
- 已回收: {stats['foreshadows']['resolved']}
- 待回收: {stats['foreshadows']['pending']}
- 回收率: {stats['foreshadows']['resolution_rate']}%

## 角色状态
- 角色总数: {stats['characters']['total']}
- 角色: {', '.join(stats['characters']['names'])}

## 创作进度
- 日志条目: {stats['logs']['total_entries']}
- 总字数: {stats['logs']['total_words']:,}

---
生成时间: {datetime.now().isoformat()}
"""
        return summary


# ==================== 真相文件系统扩展 ====================

@dataclass
class ChapterSummary:
    """章节摘要"""
    chapter: int
    volume: int = 1
    title: str = ""
    characters_appeared: List[str] = field(default_factory=list)
    key_events: List[str] = field(default_factory=list)
    state_changes: List[Dict[str, Any]] = field(default_factory=list)
    hooks_planted: List[str] = field(default_factory=list)
    hooks_resolved: List[str] = field(default_factory=list)
    word_count: int = 0
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    # 正文被手工改写后，摘要（及由它派生的角色/事件记忆）已与正文不一致。
    # 置 stale 而不是立刻重跑模型：保存是高频动作，重建要几十秒。
    stale: bool = False
    stale_at: str = ""
    stale_reason: str = ""
    
    def to_dict(self):
        return asdict(self)
    
    @classmethod
    def from_dict(cls, d):
        return cls(**d)


@dataclass
class WorldState:
    """世界当前状态"""
    current_chapter: int = 0
    current_volume: int = 1
    world_time: str = ""
    world_location: str = ""
    major_events: List[str] = field(default_factory=list)
    characters: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    items: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    last_updated: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self):
        return asdict(self)
    
    @classmethod
    def from_dict(cls, d):
        return cls(**d)


@dataclass
class ResourceLedger:
    """资源账本条目"""
    id: str
    name: str
    resource_type: str  # money, item, ability, information
    owner: str
    quantity: int = 1
    unit: str = ""
    changes: List[Dict[str, Any]] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self):
        return asdict(self)
    
    @classmethod
    def from_dict(cls, d):
        return cls(**d)


@dataclass
class CharacterInteraction:
    """角色交互记录"""
    id: str
    characters: List[str]
    interaction_type: str  # meet, talk, fight, cooperate, conflict
    chapter: int
    volume: int = 1
    context: str = ""
    outcome: str = ""
    information_exchanged: List[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self):
        return asdict(self)
    
    @classmethod
    def from_dict(cls, d):
        return cls(**d)


@dataclass
class EmotionalArc:
    """情感弧线记录"""
    id: str
    character: str
    chapter: int
    volume: int = 1
    emotion: str = ""
    intensity: int = 5  # 1-10
    trigger: str = ""
    expression: str = ""
    impact: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self):
        return asdict(self)
    
    @classmethod
    def from_dict(cls, d):
        return cls(**d)


class TruthFileManager:
    """真相文件管理器 - 完整的7文件系统"""
    
    def __init__(self, project_dir: str):
        self.project_dir = project_dir
        self.tracking_dir = os.path.join(project_dir, "tracking")
        self.snapshots_dir = os.path.join(self.tracking_dir, "snapshots")
        
        # 真相文件数据
        self.world_state: WorldState = WorldState()
        self.chapter_summaries: List[ChapterSummary] = []
        self.resources: Dict[str, ResourceLedger] = {}
        self.interactions: List[CharacterInteraction] = []
        self.emotional_arcs: List[EmotionalArc] = []
        
        self._ensure_dirs()
        self._load_all()
    
    def _ensure_dirs(self):
        """确保目录存在"""
        os.makedirs(self.tracking_dir, exist_ok=True)
        os.makedirs(self.snapshots_dir, exist_ok=True)
    
    def _load_all(self):
        """加载所有真相文件"""
        # 加载世界状态
        state_file = os.path.join(self.tracking_dir, "current_state.json")
        data = storage.read_json(state_file, default=None)
        if isinstance(data, dict):
            self.world_state = WorldState.from_dict(data)

        # 加载章节摘要
        summary_file = os.path.join(self.tracking_dir, "chapter_summaries.json")
        data = storage.read_json(summary_file, default=None)
        if isinstance(data, dict):
            self.chapter_summaries = [
                ChapterSummary.from_dict(s) for s in data.get("summaries", [])
            ]

        # 加载资源账本
        resource_file = os.path.join(self.tracking_dir, "particle_ledger.json")
        data = storage.read_json(resource_file, default=None)
        if isinstance(data, dict):
            self.resources = {
                k: ResourceLedger.from_dict(v) for k, v in data.get("resources", {}).items()
            }

        # 加载角色交互矩阵
        matrix_file = os.path.join(self.tracking_dir, "character_matrix.json")
        data = storage.read_json(matrix_file, default=None)
        if isinstance(data, dict):
            self.interactions = [
                CharacterInteraction.from_dict(i) for i in data.get("interactions", [])
            ]

        # 加载情感弧线
        arc_file = os.path.join(self.tracking_dir, "emotional_arcs.json")
        data = storage.read_json(arc_file, default=None)
        if isinstance(data, dict):
            self.emotional_arcs = [
                EmotionalArc.from_dict(a) for a in data.get("arcs", [])
            ]
    
    # ========== 世界状态 ==========
    
    def update_world_state(self, **kwargs) -> WorldState:
        """更新世界状态"""
        for key, value in kwargs.items():
            if hasattr(self.world_state, key):
                setattr(self.world_state, key, value)
        self.world_state.last_updated = datetime.now().isoformat()
        self._save_world_state()
        return self.world_state
    
    def update_character_state(self, name: str, **kwargs) -> Dict[str, Any]:
        """更新角色在世界中的状态

        写入前先做实体名归一：泛称/群体/占位/带括注的写法不会直接成形为新角色，
        别名（创作资料/角色别名.json）会映射到规范名。命中非实体时丢弃并记 warn。
        """
        from src.utils.character_entities import resolve_character_name
        normalized = resolve_character_name(name, getattr(self, "project_dir", ""))
        if not normalized:
            import logging
            logging.getLogger(__name__).warning(
                "update_character_state: 丢弃非实体名 %r", name
            )
            return {}
        name = normalized

        if name not in self.world_state.characters:
            self.world_state.characters[name] = {
                "location": "",
                "status": "正常",
                "known_info": [],
                "inventory": [],
                "relationships": {},
                "abilities": []
            }
        
        for key, value in kwargs.items():
            self.world_state.characters[name][key] = value
        
        self.world_state.last_updated = datetime.now().isoformat()
        self._save_world_state()
        return self.world_state.characters[name]
    
    def _save_world_state(self):
        """保存世界状态"""
        state_file = os.path.join(self.tracking_dir, "current_state.json")
        atomic_write_json(state_file, self.world_state.to_dict())
    
    # ========== 章节摘要 ==========
    
    def add_chapter_summary(self, summary: ChapterSummary) -> ChapterSummary:
        """添加章节摘要"""
        # 检查是否已存在
        existing = next(
            (s for s in self.chapter_summaries 
             if s.chapter == summary.chapter and s.volume == summary.volume), 
            None
        )
        if existing:
            self.chapter_summaries.remove(existing)
        
        self.chapter_summaries.append(summary)
        self.chapter_summaries.sort(key=lambda s: (s.volume, s.chapter))
        self._save_summaries()
        
        # 更新世界状态
        self.world_state.current_chapter = summary.chapter
        self.world_state.current_volume = summary.volume
        self._save_world_state()
        
        return summary
    
    def get_chapter_summary(self, volume: int, chapter: int) -> Optional[ChapterSummary]:
        """获取指定章节摘要"""
        return next(
            (s for s in self.chapter_summaries 
             if s.chapter == chapter and s.volume == volume),
            None
        )

    def mark_summary_stale(self, volume: int, chapter: int, reason: str = "manual_save") -> bool:
        """正文被改写后标记该章摘要失效；摘要不存在时返回 False（不凭空造摘要）。"""
        summary = self.get_chapter_summary(volume, chapter)
        if summary is None:
            return False
        summary.stale = True
        summary.stale_at = datetime.now().isoformat()
        summary.stale_reason = reason
        self._save_summaries()
        return True

    def list_stale_summaries(self) -> List[ChapterSummary]:
        """返回所有已失效的章节摘要，供写作前重建。"""
        return [s for s in self.chapter_summaries if getattr(s, "stale", False)]
    
    def _save_summaries(self):
        """保存章节摘要"""
        summary_file = os.path.join(self.tracking_dir, "chapter_summaries.json")
        data = {
            "project": os.path.basename(self.project_dir),
            "summaries": [s.to_dict() for s in self.chapter_summaries],
            "statistics": {
                "total_chapters": len(self.chapter_summaries),
                "total_words": sum(s.word_count for s in self.chapter_summaries)
            }
        }
        atomic_write_json(summary_file, data)
    
    # ========== 资源账本 ==========
    
    def add_resource(
        self, name: str, resource_type: str, owner: str,
        quantity: int = 1, unit: str = ""
    ) -> ResourceLedger:
        """添加资源"""
        rid = f"res_{len(self.resources) + 1:03d}"
        resource = ResourceLedger(
            id=rid,
            name=name,
            resource_type=resource_type,
            owner=owner,
            quantity=quantity,
            unit=unit
        )
        self.resources[rid] = resource
        self._save_resources()
        return resource
    
    def update_resource(
        self, rid: str, change: int, chapter: int, reason: str
    ) -> Optional[ResourceLedger]:
        """更新资源数量"""
        if rid not in self.resources:
            return None
        
        resource = self.resources[rid]
        old_qty = resource.quantity
        resource.quantity += change
        resource.changes.append({
            "chapter": chapter,
            "change": change,
            "old_quantity": old_qty,
            "new_quantity": resource.quantity,
            "reason": reason,
            "timestamp": datetime.now().isoformat()
        })
        self._save_resources()
        return resource
    
    def _save_resources(self):
        """保存资源账本"""
        resource_file = os.path.join(self.tracking_dir, "particle_ledger.json")
        data = {
            "project": os.path.basename(self.project_dir),
            "resources": {k: v.to_dict() for k, v in self.resources.items()},
            "statistics": {
                "total_resources": len(self.resources),
                "by_type": self._count_resources_by_type(),
                "by_owner": self._count_resources_by_owner()
            }
        }
        atomic_write_json(resource_file, data)
    
    def _count_resources_by_type(self) -> Dict[str, int]:
        types = {}
        for r in self.resources.values():
            types[r.resource_type] = types.get(r.resource_type, 0) + 1
        return types
    
    def _count_resources_by_owner(self) -> Dict[str, int]:
        owners = {}
        for r in self.resources.values():
            owners[r.owner] = owners.get(r.owner, 0) + 1
        return owners
    
    # ========== 角色交互矩阵 ==========
    
    def add_interaction(
        self, characters: List[str], interaction_type: str,
        chapter: int, volume: int = 1, context: str = "",
        outcome: str = "", information_exchanged: List[str] = None
    ) -> CharacterInteraction:
        """添加角色交互记录"""
        iid = f"int_{len(self.interactions) + 1:04d}"
        interaction = CharacterInteraction(
            id=iid,
            characters=characters,
            interaction_type=interaction_type,
            chapter=chapter,
            volume=volume,
            context=context,
            outcome=outcome,
            information_exchanged=information_exchanged or []
        )
        self.interactions.append(interaction)
        self._save_interactions()
        return interaction
    
    def get_interactions_for_character(self, name: str) -> List[CharacterInteraction]:
        """获取角色的所有交互"""
        return [i for i in self.interactions if name in i.characters]
    
    def get_interactions_between(
        self, char1: str, char2: str
    ) -> List[CharacterInteraction]:
        """获取两个角色之间的交互"""
        return [
            i for i in self.interactions 
            if char1 in i.characters and char2 in i.characters
        ]
    
    def _save_interactions(self):
        """保存角色交互矩阵"""
        matrix_file = os.path.join(self.tracking_dir, "character_matrix.json")
        data = {
            "project": os.path.basename(self.project_dir),
            "interactions": [i.to_dict() for i in self.interactions],
            "matrix": self._build_interaction_matrix()
        }
        atomic_write_json(matrix_file, data)
    
    def _build_interaction_matrix(self) -> Dict[str, Dict[str, int]]:
        """构建交互计数矩阵"""
        matrix: Dict[str, Dict[str, int]] = {}
        for interaction in self.interactions:
            chars = interaction.characters
            for i, c1 in enumerate(chars):
                if c1 not in matrix:
                    matrix[c1] = {}
                for c2 in chars[i+1:]:
                    matrix[c1][c2] = matrix[c1].get(c2, 0) + 1
                    if c2 not in matrix:
                        matrix[c2] = {}
                    matrix[c2][c1] = matrix[c2].get(c1, 0) + 1
        return matrix
    
    # ========== 情感弧线 ==========
    
    def add_emotional_arc(
        self, character: str, chapter: int, emotion: str,
        intensity: int = 5, trigger: str = "", expression: str = "",
        impact: str = "", volume: int = 1
    ) -> EmotionalArc:
        """添加情感弧线记录"""
        eid = f"emo_{len(self.emotional_arcs) + 1:04d}"
        arc = EmotionalArc(
            id=eid,
            character=character,
            chapter=chapter,
            volume=volume,
            emotion=emotion,
            intensity=intensity,
            trigger=trigger,
            expression=expression,
            impact=impact
        )
        self.emotional_arcs.append(arc)
        self._save_emotional_arcs()
        return arc
    
    def get_emotional_arcs_for_character(self, name: str) -> List[EmotionalArc]:
        """获取角色的情感弧线"""
        return [a for a in self.emotional_arcs if a.character == name]
    
    def _save_emotional_arcs(self):
        """保存情感弧线"""
        arc_file = os.path.join(self.tracking_dir, "emotional_arcs.json")
        data = {
            "project": os.path.basename(self.project_dir),
            "arcs": [a.to_dict() for a in self.emotional_arcs],
            "statistics": self._get_emotion_stats()
        }
        atomic_write_json(arc_file, data)
    
    def _get_emotion_stats(self) -> Dict[str, Any]:
        """获取情感统计"""
        by_character: Dict[str, List[EmotionalArc]] = {}
        for arc in self.emotional_arcs:
            if arc.character not in by_character:
                by_character[arc.character] = []
            by_character[arc.character].append(arc)
        
        return {
            "total_arcs": len(self.emotional_arcs),
            "by_character": {k: len(v) for k, v in by_character.items()}
        }
    
    # ========== 状态快照 ==========
    
    def _load_foreshadow_snapshot(self) -> Dict[str, Any]:
        """从共享的 tracking 目录读取伏笔账本，纳入真相快照。"""
        path = os.path.join(self.tracking_dir, "伏笔追踪.json")
        data = storage.read_json(path, default=None)
        if isinstance(data, dict):
            return data.get("foreshadows", {})
        return {}

    def _write_foreshadow_snapshot(self, foreshadows: Dict[str, Any]) -> None:
        """回滚时把伏笔账本写回共享的 tracking 目录。"""
        path = os.path.join(self.tracking_dir, "伏笔追踪.json")
        data = storage.read_json(path, default=None)
        if not isinstance(data, dict):
            data = {"project": os.path.basename(self.project_dir)}
        data["foreshadows"] = foreshadows
        atomic_write_json(path, data)

    def create_snapshot(self, chapter: int, volume: int = 1) -> str:
        """创建章节完成后的状态快照（含伏笔账本，保证可整体回滚）。"""
        snapshot = {
            "chapter": chapter,
            "volume": volume,
            "created_at": datetime.now().isoformat(),
            "world_state": self.world_state.to_dict(),
            "chapter_summaries": [s.to_dict() for s in self.chapter_summaries],
            "resources": {k: v.to_dict() for k, v in self.resources.items()},
            "interactions": [i.to_dict() for i in self.interactions],
            "emotional_arcs": [a.to_dict() for a in self.emotional_arcs],
            "foreshadows": self._load_foreshadow_snapshot(),
        }
        
        snapshot_file = os.path.join(
            self.snapshots_dir, 
            f"chapter_{volume:02d}_{chapter:03d}.json"
        )
        atomic_write_json(snapshot_file, snapshot)
        
        return snapshot_file
    
    def load_snapshot(self, chapter: int, volume: int = 1) -> Optional[Dict[str, Any]]:
        """加载指定章节的快照"""
        snapshot_file = os.path.join(
            self.snapshots_dir,
            f"chapter_{volume:02d}_{chapter:03d}.json"
        )
        if not storage.exists(snapshot_file):
            return None

        return storage.read_json(snapshot_file, default=None)
    
    def restore_from_snapshot(self, chapter: int, volume: int = 1) -> bool:
        """从快照恢复状态（含伏笔账本，回滚到同一时间点）。"""
        snapshot = self.load_snapshot(chapter, volume)
        if not snapshot:
            return False
        
        self.world_state = WorldState.from_dict(snapshot["world_state"])
        self.chapter_summaries = [
            ChapterSummary.from_dict(s) for s in snapshot["chapter_summaries"]
        ]
        self.resources = {
            k: ResourceLedger.from_dict(v) for k, v in snapshot["resources"].items()
        }
        self.interactions = [
            CharacterInteraction.from_dict(i) for i in snapshot["interactions"]
        ]
        self.emotional_arcs = [
            EmotionalArc.from_dict(a) for a in snapshot["emotional_arcs"]
        ]

        # 伏笔账本回写：与真相状态回滚到同一时间点。
        # 直接写共享的伏笔文件，TrackingManager 下次加载即读到回滚后的账本；
        # 旧快照无 foreshadows 字段时跳过，保持向后兼容。
        if "foreshadows" in snapshot:
            try:
                self._write_foreshadow_snapshot(snapshot["foreshadows"])
            except (TypeError, ValueError, OSError):
                pass

        # 保存所有文件
        self._save_world_state()
        self._save_summaries()
        self._save_resources()
        self._save_interactions()
        self._save_emotional_arcs()

        return True
    
    def list_snapshots(self) -> List[Dict[str, Any]]:
        """列出所有快照"""
        snapshots = []
        for filename in storage.list_dir(self.snapshots_dir):
            if filename.startswith("chapter_") and filename.endswith(".json"):
                filepath = os.path.join(self.snapshots_dir, filename)
                data = storage.read_json(filepath, default=None)
                if not isinstance(data, dict):
                    continue
                snapshots.append({
                    "file": filename,
                    "chapter": data.get("chapter"),
                    "volume": data.get("volume"),
                    "created_at": data.get("created_at")
                })
        return sorted(snapshots, key=lambda s: (s["volume"], s["chapter"]))
    
    # ========== 综合查询 ==========
    
    def get_full_status(self) -> Dict[str, Any]:
        """获取完整的真相文件状态"""
        return {
            "world_state": self.world_state.to_dict(),
            "summaries": {
                "total": len(self.chapter_summaries),
                "latest": self.chapter_summaries[-1].to_dict() if self.chapter_summaries else None
            },
            "resources": {
                "total": len(self.resources),
                "by_type": self._count_resources_by_type()
            },
            "interactions": {
                "total": len(self.interactions),
                "matrix": self._build_interaction_matrix()
            },
            "emotional_arcs": {
                "total": len(self.emotional_arcs),
                "by_character": self._get_emotion_stats()["by_character"]
            },
            "snapshots": {
                "total": len(self.list_snapshots()),
                "latest": self.list_snapshots()[-1] if self.list_snapshots() else None
            }
        }
