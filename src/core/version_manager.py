# -*- coding: utf-8 -*-
"""
章节版本管理器
自动保存章节历史版本，支持查看和回滚
"""
import os
import json
import shutil
from datetime import datetime
from typing import Optional, List, Dict

from src.core import storage


class VersionManager:
    """章节版本管理器"""
    
    def __init__(self, projects_root: str):
        self.projects_root = projects_root
    
    def _get_versions_dir(self, project_id: str) -> str:
        """获取项目版本目录"""
        return os.path.join(self.projects_root, project_id, "版本历史")
    
    def _get_chapter_version_dir(self, project_id: str, volume: int, chapter: int) -> str:
        """获取某章节的版本目录"""
        return os.path.join(self._get_versions_dir(project_id), f"卷{volume}_第{chapter:03d}章")
    
    def save_version(self, project_id: str, volume: int, chapter: int, 
                     title: str, content: str, note: str = "") -> Dict:
        """
        保存章节版本快照
        
        Args:
            project_id: 项目ID
            volume: 卷号
            chapter: 章节号
            title: 章节标题
            content: 章节内容
            note: 版本备注
        
        Returns:
            版本信息
        """
        version_dir = self._get_chapter_version_dir(project_id, volume, chapter)
        storage.make_dirs(version_dir)
        
        # 获取当前版本号
        versions = self.list_versions(project_id, volume, chapter)
        version_num = len(versions) + 1
        
        # 保存版本文件
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        version_file = os.path.join(version_dir, f"v{version_num:03d}_{timestamp}.md")
        meta_file = os.path.join(version_dir, f"v{version_num:03d}_{timestamp}.json")
        
        # 保存内容
        storage.write_text(version_file, content)

        # 保存元数据
        meta = {
            "version": version_num,
            "timestamp": timestamp,
            "datetime": datetime.now().isoformat(),
            "title": title,
            "word_count": len(content),
            "note": note or "自动保存",
        }
        storage.write_json(meta_file, meta)
        
        return meta
    
    def list_versions(self, project_id: str, volume: int, chapter: int) -> List[Dict]:
        """
        列出章节所有版本
        
        Returns:
            版本列表（按版本号倒序）
        """
        version_dir = self._get_chapter_version_dir(project_id, volume, chapter)
        if not os.path.exists(version_dir):
            return []
        
        versions = []
        for filename in storage.list_dir(version_dir):
            if filename.endswith('.json'):
                filepath = os.path.join(version_dir, filename)
                try:
                    meta = storage.read_json(filepath, default=None)
                    if isinstance(meta, dict):
                        versions.append(meta)
                except:
                    pass
        
        # 按版本号倒序
        versions.sort(key=lambda x: x.get("version", 0), reverse=True)
        return versions
    
    def get_version(self, project_id: str, volume: int, chapter: int, 
                    version: int) -> Optional[Dict]:
        """
        获取指定版本的内容
        
        Returns:
            版本信息和内容，不存在返回None
        """
        version_dir = self._get_chapter_version_dir(project_id, volume, chapter)
        if not os.path.exists(version_dir):
            return None
        
        # 查找对应版本的文件
        for filename in storage.list_dir(version_dir):
            if filename.startswith(f"v{version:03d}_") and filename.endswith('.json'):
                meta_file = os.path.join(version_dir, filename)
                md_filename = filename.replace('.json', '.md')
                md_file = os.path.join(version_dir, md_filename)
                
                try:
                    meta = storage.read_json(meta_file, default=None)
                    if not isinstance(meta, dict):
                        continue

                    content = ""
                    if storage.exists(md_file):
                        content = storage.read_text(md_file, default="") or ""

                    meta["content"] = content
                    return meta
                except:
                    pass
        
        return None
    
    def rollback(self, project_id: str, volume: int, chapter: int, 
                 version: int) -> Optional[Dict]:
        """
        回滚到指定版本
        
        Args:
            project_id: 项目ID
            volume: 卷号
            chapter: 章节号
            version: 要回滚到的版本号
        
        Returns:
            回滚后的版本信息，失败返回None
        """
        # 先获取要回滚的版本
        target = self.get_version(project_id, volume, chapter, version)
        if not target:
            return None
        
        # 读取当前章节内容（作为新版本保存）
        chapter_dir = os.path.join(self.projects_root, project_id, "章节", f"卷{volume}")
        current_content = ""
        current_title = target.get("title", "")
        
        if storage.exists(chapter_dir):
            for filename in storage.list_dir(chapter_dir):
                if filename.endswith('.md'):
                    # 查找对应章节
                    import re
                    match = re.match(rf'第{chapter:03d}章', filename)
                    if match:
                        filepath = os.path.join(chapter_dir, filename)
                        current_content = storage.read_text(filepath, default="") or ""
                        # 提取标题
                        lines = current_content.strip().split('\n')
                        if lines and lines[0].startswith('#'):
                            current_title = lines[0].lstrip('#').strip()
                        break
        
        # 先把当前版本保存为新版本
        self.save_version(
            project_id, volume, chapter,
            current_title, current_content,
            note=f"回滚前自动保存"
        )
        
        # 写入回滚内容
        if storage.exists(chapter_dir):
            for filename in storage.list_dir(chapter_dir):
                if filename.endswith('.md'):
                    import re
                    match = re.match(rf'第{chapter:03d}章', filename)
                    if match:
                        filepath = os.path.join(chapter_dir, filename)
                        storage.write_text(filepath, target["content"])
                        break
        
        return {
            "success": True,
            "rolled_back_to": version,
            "title": target.get("title", ""),
            "word_count": target.get("word_count", 0),
        }
    
    def cleanup_old_versions(self, project_id: str, volume: int, chapter: int,
                           keep_count: int = 20):
        """
        清理旧版本，只保留最近N个
        
        Args:
            keep_count: 保留的版本数量
        """
        versions = self.list_versions(project_id, volume, chapter)
        if len(versions) <= keep_count:
            return
        
        version_dir = self._get_chapter_version_dir(project_id, volume, chapter)
        
        # 删除旧版本
        for v in versions[keep_count:]:
            version_num = v.get("version")
            timestamp = v.get("timestamp")
            if version_num and timestamp:
                md_file = os.path.join(version_dir, f"v{version_num:03d}_{timestamp}.md")
                json_file = os.path.join(version_dir, f"v{version_num:03d}_{timestamp}.json")
                
                if storage.exists(md_file):
                    storage.delete(md_file)
                if storage.exists(json_file):
                    storage.delete(json_file)
