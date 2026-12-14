# -*- coding: utf-8 -*-
import json
import os
import threading
import contextvars
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum
import uuid

# 回收站保留天数：软删项目到期自动清空（彻底删除）
RECYCLE_RETAIN_DAYS = 90

from src.core import storage, usage_scope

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
    deleted: bool = False  # 回收站标记：True = 已删除（软删，保留 90 天）
    deleted_at: Optional[str] = None  # 删除时间 ISO，到期自动清空
    cover: Optional[str] = None  # 封面（本地相对路径 /projects/{id}/cover 或外部 URL；v1.55 封面生成与修改）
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
    """
    项目管理器

    并发安全说明：
    - 使用可重入锁（RLock）保护 current_project 状态与 project.json 读写；
    - update_status / get_progress 支持显式 project_id，直接操作指定项目文件，
      不依赖（也不修改）current_project 全局状态，避免多请求互相覆盖；
    - 文件写入采用 临时文件 + os.replace 的原子替换，防止写一半崩溃损坏数据。
    """
    def __init__(self, projects_root="./projects"):
        self.projects_root = projects_root
        # current_project 改为「请求上下文内」状态：同一个进程内不同请求
        # 各持一份，互不覆盖（原实现是进程级单值，多用户并发会串项目）。
        self._current_var: contextvars.ContextVar = contextvars.ContextVar(
            f"current_project_{id(self)}", default=None
        )
        self.world_settings = {}
        self.characters = []
        self.volumes = []
        self._lock = threading.RLock()
        storage.make_dirs(projects_root)

    @property
    def current_project(self):
        """当前请求上下文里的项目（进程内按请求隔离，非全局共享）"""
        return self._current_var.get()

    @current_project.setter
    def current_project(self, value):
        self._current_var.set(value)
        # P0-6：项目归属同步给模型网关用量上下文（body 传 project_id 的接口也能记账到项目）
        try:
            usage_scope.set_project(getattr(value, "project_id", None) if value else None)
        except Exception:  # noqa: BLE001
            pass

    def set_current_project(self, project_id: Optional[str]) -> Optional["ProjectInfo"]:
        """按 project_id 显式设置上下文项目；传 None 表示清空。返回该项目的 ProjectInfo"""
        if not project_id:
            self._current_var.set(None)
            usage_scope.set_project(None)
            return None
        info = self._read_project(project_id)
        self._current_var.set(info)
        return info

    def clear_current_project(self) -> None:
        self._current_var.set(None)
        usage_scope.set_project(None)

    def create_project(self, name, genre, style, mode="inspiration", target_words=500000, chapter_words=3000):
        project_id = str(uuid.uuid4())[:8]
        now = datetime.now().isoformat()
        # 计算卷数：目标字数 / (每章字数 * 每卷章数)，假设每卷30章
        chapters_per_volume = 30
        volume_count = max(1, target_words // (chapter_words * chapters_per_volume))
        with self._lock:
            self.current_project = ProjectInfo(
                project_id=project_id, name=name, genre=genre, style=style,
                mode=CreationMode(mode), status=ProjectStatus.INIT,
                created_at=now, updated_at=now, target_words=target_words,
                chapter_words=chapter_words, volume_count=volume_count
            )
            project_dir = os.path.join(self.projects_root, project_id)
            storage.make_dirs(project_dir)
            
            # 创建标准目录结构
            self._create_project_directory_structure(project_dir)
            
            self._save_project()
            return self.current_project
    
    def _create_project_directory_structure(self, project_dir: str):
        """创建项目标准目录结构（与实际读写链路保持一致，统一中文目录）"""
        directories = [
            "章节",                    # 章节正文：章节/卷N/第N章.md
            "版本记录",                # 章节版本备份：版本记录/卷N/第N章/v_*.md
            "设定库",                  # 大纲/世界观/角色设定：设定库/大纲.md 等
            "创作资料",                # 角色档案：创作资料/角色档案/*.md
            "创作资料/角色档案",
            "assets",                 # 生成素材
            "assets/illustrations",   # 插图
            "reports",                # 检查报告
            "reports/敏感词检查",
            "reports/综合检查",
            "schedules",              # 定时任务配置
            "conversations",          # 对话记录
        ]
        for dir_name in directories:
            dir_path = os.path.join(project_dir, dir_name)
            storage.make_dirs(dir_path)

    def _save_project(self, project: Optional[ProjectInfo] = None):
        """原子写入项目信息（原子替换由 FileStore 负责）"""
        info = project or self.current_project
        if info:
            project_dir = os.path.join(self.projects_root, info.project_id)
            project_file = os.path.join(project_dir, "project.json")
            storage.write_json(project_file, info.to_dict())

    def _read_project(self, project_id: str) -> Optional[ProjectInfo]:
        """直接读取指定项目的 project.json，不改变 current_project"""
        project_file = os.path.join(self.projects_root, project_id, "project.json")
        if not storage.exists(project_file):
            return None
        data = storage.read_json(project_file, default=None)
        if data is None:
            return None
        return ProjectInfo.from_dict(data)

    def load_project(self, project_id):
        project_file = os.path.join(self.projects_root, project_id, "project.json")
        if not storage.exists(project_file):
            return None
        with self._lock:
            data = storage.read_json(project_file, default=None)
            if data is None:
                return None
            self.current_project = ProjectInfo.from_dict(data)
        return self.current_project

    def update_status(self, status, project_id: Optional[str] = None):
        """
        更新项目状态。

        - 传入 project_id 时：直接更新指定项目，不依赖 current_project（并发安全）；
        - 不传 project_id 时：兼容旧调用，更新 current_project。
        """
        if project_id:
            info = self._read_project(project_id)
            if not info:
                return None
            with self._lock:
                info.status = status
                info.updated_at = datetime.now().isoformat()
                self._save_project(info)
            return info
        with self._lock:
            if self.current_project:
                self.current_project.status = status
                self.current_project.updated_at = datetime.now().isoformat()
                self._save_project()
        return None

    def get_progress(self, project_id: Optional[str] = None):
        """
        获取项目进度。

        - 传入 project_id 时：直接读取指定项目（并发安全）；
        - 不传 project_id 时：兼容旧调用，读取 current_project。
        """
        if project_id:
            target = self._read_project(project_id)
        else:
            target = self.current_project
        if not target:
            return {}

        # 字数以正文实扫为准（与 /dashboard 同源）；发现漂移就对账回写，之后增量继续有效
        try:
            from src.utils.word_stats import scan_chapter_words
            actual_words = scan_chapter_words(
                os.path.join(self.projects_root, target.project_id)
            )["total_words"]
            if actual_words != target.current_words:
                target.current_words = actual_words
                with self._lock:
                    self._save_project(target)
        except Exception:
            # 扫描失败不影响进度接口，保留原值
            pass

        return {
            "project_id": target.project_id,
            "name": target.name,
            "status": target.status.value,
            "current_words": target.current_words,
            "target_words": target.target_words,
            "progress": round(target.current_words / target.target_words * 100, 2)
        }

    def list_projects(self, include_deleted=False):
        projects = []
        if not storage.exists(self.projects_root):
            return projects
        for pid in storage.list_dir(self.projects_root):
            pf = os.path.join(self.projects_root, pid, "project.json")
            if storage.exists(pf):
                try:
                    data = storage.read_json(pf, encoding="utf-8-sig", default=None)
                    if data is None:
                        raise ValueError("project.json 为空或格式错误")
                    # 惰性清理：回收站中已过 90 天的项目彻底删除
                    if data.get("deleted"):
                        self._purge_if_expired(pid, data.get("deleted_at"))
                        if not include_deleted:
                            continue
                    projects.append(data)
                except (ValueError, OSError) as e:
                    print(f"Warning: failed to load {pf}: {e}")
                    continue
        return projects

    def _purge_if_expired(self, project_id, deleted_at):
        """回收站保留 90 天，到期自动清空（彻底删除）"""
        if not deleted_at:
            return False
        try:
            from datetime import datetime, timedelta
            deleted_dt = datetime.fromisoformat(str(deleted_at))
            if datetime.now() - deleted_dt > timedelta(days=RECYCLE_RETAIN_DAYS):
                project_dir = os.path.join(self.projects_root, project_id)
                with self._lock:
                    if storage.exists(project_dir):
                        storage.delete_tree(project_dir)
                print(f"Recycle: project {project_id} auto-purged after {RECYCLE_RETAIN_DAYS} days")
                return True
        except Exception as e:
            print(f"Warning: purge check failed for {project_id}: {e}")
        return False

    def list_recycle(self):
        """回收站：列出已软删项目（含剩余天数）"""
        items = []
        if not storage.exists(self.projects_root):
            return items
        now = datetime.now()
        for pid in storage.list_dir(self.projects_root):
            pf = os.path.join(self.projects_root, pid, "project.json")
            if storage.exists(pf):
                try:
                    data = storage.read_json(pf, encoding="utf-8-sig", default=None)
                    if data is None:
                        raise ValueError("project.json 为空或格式错误")
                    if not data.get("deleted"):
                        continue
                    if self._purge_if_expired(pid, data.get("deleted_at")):
                        continue
                    deleted_at = data.get("deleted_at")
                    remain_days = RECYCLE_RETAIN_DAYS
                    if deleted_at:
                        try:
                            deleted_dt = datetime.fromisoformat(str(deleted_at))
                            remain_days = max(0, RECYCLE_RETAIN_DAYS - int((now - deleted_dt).total_seconds() // 86400))
                        except Exception:
                            pass
                    data["remain_days"] = remain_days
                    items.append(data)
                except (ValueError, OSError) as e:
                    print(f"Warning: failed to load {pf}: {e}")
                    continue
        return items

    def soft_delete_project(self, project_id):
        """删除项目 → 移入回收站（软删，保留 90 天），不删除文件"""
        project_dir = os.path.join(self.projects_root, project_id)
        if not storage.exists(project_dir):
            return False
        with self._lock:
            if self.current_project and self.current_project.project_id == project_id:
                self.current_project = None
            pf = os.path.join(project_dir, "project.json")
            try:
                data = storage.read_json(pf, encoding="utf-8-sig", default=None)
                if data is None:
                    raise ValueError("project.json 为空或格式错误")
                data["deleted"] = True
                data["deleted_at"] = datetime.now().isoformat()
                storage.write_json(pf, data)
                return True
            except (ValueError, OSError) as e:
                print(f"Warning: soft delete failed for {project_id}: {e}")
                return False

    def restore_project(self, project_id):
        """从回收站恢复项目"""
        project_dir = os.path.join(self.projects_root, project_id)
        if not storage.exists(project_dir):
            return False
        pf = os.path.join(project_dir, "project.json")
        with self._lock:
            try:
                data = storage.read_json(pf, encoding="utf-8-sig", default=None)
                if data is None:
                    raise ValueError("project.json 为空或格式错误")
                data["deleted"] = False
                data["deleted_at"] = None
                storage.write_json(pf, data)
                return True
            except (ValueError, OSError) as e:
                print(f"Warning: restore failed for {project_id}: {e}")
                return False

    def permanent_delete_project(self, project_id):
        """彻底删除（回收站内使用，不可恢复）"""
        project_dir = os.path.join(self.projects_root, project_id)
        if not storage.exists(project_dir):
            return False
        with self._lock:
            if self.current_project and self.current_project.project_id == project_id:
                self.current_project = None
            storage.delete_tree(project_dir)
        # 项目已不可恢复：同步清理工作流状态文件与热缓存（软删不清理）
        try:
            from src.core.workflow_engine import purge_project_state
            purge_project_state(project_id)
        except Exception:
            # 清理失败不影响删除结果，日志由 purge_project_state 自己记录
            pass
        return True

    def update_project(self, project_id, **fields):
        """更新项目可编辑字段（白名单：name/genre/style/target_words/chapter_words）"""
        info = self._read_project(project_id)
        if not info:
            return None
        allowed = {"name", "genre", "style", "target_words", "chapter_words"}
        with self._lock:
            changed = False
            for k, v in fields.items():
                if k in allowed and v is not None:
                    if getattr(info, k) != v:
                        setattr(info, k, v)
                        changed = True
            if changed:
                info.updated_at = datetime.now().isoformat()
                self._save_project(info)
        return info

    def import_project(self, info: dict):
        """导入项目：以外部 project.json 字段新建项目（强制新 project_id，避免冲突）

        字段白名单按 ProjectInfo 定义；缺失字段用默认值补齐；mode/status 需为合法枚举值。
        """
        now = datetime.now().isoformat()
        project_id = str(uuid.uuid4())[:8]
        base = {k: v for k, v in info.items() if k in ProjectInfo.__dataclass_fields__}
        base["project_id"] = project_id
        base.setdefault("name", "未命名-导入项目")
        base.setdefault("genre", "都市")
        base.setdefault("style", "热血")
        base.setdefault("mode", "inspiration")
        base.setdefault("status", "init")
        base.setdefault("created_at", now)
        base.setdefault("updated_at", now)
        base.setdefault("target_words", 500000)
        base.setdefault("current_words", 0)
        base.setdefault("chapter_words", 3000)
        base.setdefault("volume_count", 5)
        base.setdefault("deleted", False)
        base.setdefault("deleted_at", None)
        with self._lock:
            p = ProjectInfo.from_dict(base)
            project_dir = os.path.join(self.projects_root, project_id)
            storage.make_dirs(project_dir)
            self._save_project(p)
            return p

    def delete_project(self, project_id):
        """删除项目及其所有文件"""
        project_dir = os.path.join(self.projects_root, project_id)
        if not storage.exists(project_dir):
            return False

        with self._lock:
            if self.current_project and self.current_project.project_id == project_id:
                self.current_project = None
            storage.delete_tree(project_dir)
        return True
