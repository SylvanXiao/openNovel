# -*- coding: utf-8 -*-
import json
import os
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum
import uuid

class ProjectStatus(Enum):
    INIT = "init"
    BOOK_NAME = "book_name"
    WORLD_BUILDING = "world_building"
    CHARACTER_DESIGN = "character_design"
    OUTLINE = "outline"
    WRITING = "writing"
    REVIEW = "review"
    COMPLETED = "completed"

class CreationMode(Enum):
    AUTO = "auto"
    INSPIRATION = "inspiration"

@dataclass
class ProjectInfo:
    project_id: str
    name: str
    genre: str
    style: str
    mode: CreationMode
    status: ProjectStatus
    created_at: str
    updated_at: str
    target_words: int = 500000
    current_words: int = 0
    chapter_words: int = 3000  # 每章字数
    volume_count: int = 5  # 卷数
    def to_dict(self):
        d = asdict(self)
        d["mode"] = self.mode.value
        d["status"] = self.status.value
        return d
    @classmethod
    def from_dict(cls, d):
        d = d.copy()
        d["mode"] = CreationMode(d["mode"])
        d["status"] = ProjectStatus(d["status"])
        return cls(**d)

class ProjectManager:
    def __init__(self, projects_root="./projects"):
        self.projects_root = projects_root
        self.current_project = None
        self.world_settings = {}
        self.characters = []
        self.volumes = []
        os.makedirs(projects_root, exist_ok=True)
    def create_project(self, name, genre, style, mode="inspiration", target_words=500000, chapter_words=3000):
        project_id = str(uuid.uuid4())[:8]
        now = datetime.now().isoformat()
        # 计算卷数：目标字数 / (每章字数 * 每卷章数)，假设每卷30章
        chapters_per_volume = 30
        volume_count = max(1, target_words // (chapter_words * chapters_per_volume))
        self.current_project = ProjectInfo(
            project_id=project_id, name=name, genre=genre, style=style,
            mode=CreationMode(mode), status=ProjectStatus.INIT,
            created_at=now, updated_at=now, target_words=target_words,
            chapter_words=chapter_words, volume_count=volume_count
        )
        project_dir = os.path.join(self.projects_root, project_id)
        os.makedirs(project_dir, exist_ok=True)
        self._save_project()
        return self.current_project
    def _save_project(self):
        if self.current_project:
            project_dir = os.path.join(self.projects_root, self.current_project.project_id)
            project_file = os.path.join(project_dir, "project.json")
            with open(project_file, "w", encoding="utf-8") as fw:
                json.dump(self.current_project.to_dict(), fw, ensure_ascii=False, indent=2)
    def load_project(self, project_id):
        project_file = os.path.join(self.projects_root, project_id, "project.json")
        if not os.path.exists(project_file):
            return None
        with open(project_file, "r", encoding="utf-8") as f:
            self.current_project = ProjectInfo.from_dict(json.load(f))
        return self.current_project
    def update_status(self, status):
        if self.current_project:
            self.current_project.status = status
            self.current_project.updated_at = datetime.now().isoformat()
            self._save_project()
    def get_progress(self):
        if not self.current_project:
            return {}
        return {
            "project_id": self.current_project.project_id,
            "name": self.current_project.name,
            "status": self.current_project.status.value,
            "current_words": self.current_project.current_words,
            "target_words": self.current_project.target_words,
            "progress": round(self.current_project.current_words / self.current_project.target_words * 100, 2)
        }
    def list_projects(self):
        projects = []
        if not os.path.exists(self.projects_root):
            return projects
        for pid in os.listdir(self.projects_root):
            pf = os.path.join(self.projects_root, pid, "project.json")
            if os.path.exists(pf):
                try:
                    with open(pf, "r", encoding="utf-8-sig") as f:
                        projects.append(json.load(f))
                except (json.JSONDecodeError, OSError) as e:
                    print(f"Warning: failed to load {pf}: {e}")
                    continue
        return projects
    
    def delete_project(self, project_id):
        """删除项目及其所有文件"""
        import shutil
        project_dir = os.path.join(self.projects_root, project_id)
        if not os.path.exists(project_dir):
            return False
        
        # 如果删除的是当前项目，清空当前项目引用
        if self.current_project and self.current_project.project_id == project_id:
            self.current_project = None
        
        # 删除整个项目目录
        shutil.rmtree(project_dir)
        return True

