# -*- coding: utf-8 -*-
"""
项目管理工具

提供书名检查、伏笔管理、章节保存等功能
"""
from typing import Dict, Any, List, Optional
from .tool_base import Tool, ToolResult, ToolCategory, ToolParameter
import os
import json
import asyncio
from datetime import datetime


class CheckBookNameTool(Tool):
    """
    书名唯一性检查工具
    """
    
    name = "check_book_name"
    description = "检查书名在各大小说平台的唯一性，返回检查结果和建议"
    category = ToolCategory.PROJECT
    parameters = [
        ToolParameter("book_name", "string", "要检查的书名", required=True),
        ToolParameter("platforms", "array", "要检查的平台列表（可选）", required=False, default=None),
    ]
    
    async def execute(self, book_name: str, platforms: List[str] = None) -> ToolResult:
        try:
            # 尝试导入书名检查器
            from ..utils.book_name_checker import check_book_name_unique
            
            result = await check_book_name_unique(book_name)
            
            return ToolResult(
                success=True,
                data={
                    "book_name": result.get("book_name"),
                    "is_unique": result.get("is_unique"),
                    "platforms_checked": result.get("platforms_checked"),
                    "platforms_found": result.get("platforms_found"),
                    "suggestions": result.get("suggestions", [])
                },
                metadata={"book_name": book_name}
            )
        except ImportError:
            return ToolResult(
                success=False,
                error="书名检查模块未安装",
                data={"book_name": book_name, "is_unique": None}
            )
        except Exception as e:
            return ToolResult(success=False, error=str(e))


class UpdateForeshadowTool(Tool):
    """
    伏笔更新工具
    """
    
    name = "update_foreshadow"
    description = "添加新伏笔或更新伏笔状态（埋设/回收）"
    category = ToolCategory.PROJECT
    parameters = [
        ToolParameter("action", "string", "操作类型：add（添加）、resolve（回收）、list（列表）", required=True),
        ToolParameter("foreshadow_id", "string", "伏笔ID（resolve时必需）", required=False, default=None),
        ToolParameter("description", "string", "伏笔描述（add时必需）", required=False, default=None),
        ToolParameter("chapter", "number", "章节号", required=False, default=None),
        ToolParameter("volume", "number", "卷号", required=False, default=None),
    ]
    
    async def execute(
        self, 
        action: str, 
        foreshadow_id: str = None,
        description: str = None,
        chapter: int = None,
        volume: int = None
    ) -> ToolResult:
        tracking_manager = self.context.get("tracking_manager")
        
        if not tracking_manager:
            return ToolResult(
                success=False,
                error="TrackingManager未初始化"
            )
        
        try:
            if action == "add":
                if not description:
                    return ToolResult(
                        success=False,
                        error="添加伏笔需要提供description参数"
                    )
                
                foreshadow = tracking_manager.add_foreshadow(
                    description=description,
                    planted_chapter=chapter or 1,
                    planted_context=f"卷{volume}" if volume else ""
                )
                
                return ToolResult(
                    success=True,
                    data={
                        "id": foreshadow.id,
                        "description": foreshadow.description,
                        "status": foreshadow.status.value
                    },
                    metadata={"action": "add"}
                )
            
            elif action == "resolve":
                if not foreshadow_id:
                    return ToolResult(
                        success=False,
                        error="回收伏笔需要提供foreshadow_id参数"
                    )
                
                foreshadow = tracking_manager.resolve_foreshadow(
                    foreshadow_id,
                    resolved_chapter=chapter or 1
                )
                
                if foreshadow:
                    return ToolResult(
                        success=True,
                        data={
                            "id": foreshadow.id,
                            "description": foreshadow.description,
                            "status": "resolved"
                        },
                        metadata={"action": "resolve"}
                    )
                else:
                    return ToolResult(
                        success=False,
                        error=f"未找到伏笔ID: {foreshadow_id}"
                    )
            
            elif action == "list":
                pending = tracking_manager.get_pending_foreshadows()
                return ToolResult(
                    success=True,
                    data=[{
                        "id": f.id,
                        "description": f.description,
                        "planted_chapter": f.planted_chapter,
                        "status": f.status.value
                    } for f in pending],
                    metadata={"action": "list", "count": len(pending)}
                )
            
            else:
                return ToolResult(
                    success=False,
                    error=f"未知操作类型: {action}"
                )
        
        except Exception as e:
            return ToolResult(success=False, error=str(e))


class GetForeshadowsTool(Tool):
    """
    获取伏笔列表工具
    """
    
    name = "get_foreshadows"
    description = "获取待回收的伏笔列表，或获取与特定章节相关的伏笔"
    category = ToolCategory.PROJECT
    parameters = [
        ToolParameter("status", "string", "伏笔状态：pending（待回收）、all（全部）", required=False, default="pending"),
        ToolParameter("chapter", "number", "筛选与指定章节相关的伏笔", required=False, default=None),
    ]
    
    async def execute(self, status: str = "pending", chapter: int = None) -> ToolResult:
        tracking_manager = self.context.get("tracking_manager")
        memory_manager = self.context.get("memory_manager")
        
        try:
            if memory_manager:
                foreshadows = memory_manager.get_pending_foreshadows()
            elif tracking_manager:
                foreshadows = tracking_manager.get_pending_foreshadows()
            else:
                return ToolResult(
                    success=False,
                    error="未初始化追踪管理器"
                )
            
            return ToolResult(
                success=True,
                data=[{
                    "id": f.id if hasattr(f, 'id') else f.metadata.get('id'),
                    "description": f.content if hasattr(f, 'content') else f.description,
                    "chapter": f.metadata.get('chapter') if hasattr(f, 'metadata') else f.planted_chapter
                } for f in foreshadows],
                metadata={"count": len(foreshadows)}
            )
        except Exception as e:
            return ToolResult(success=False, error=str(e))


class SaveChapterTool(Tool):
    """
    保存章节工具
    """
    
    name = "save_chapter"
    description = "保存章节内容到项目目录"
    category = ToolCategory.OUTPUT
    parameters = [
        ToolParameter("volume", "number", "卷号", required=True),
        ToolParameter("chapter", "number", "章节号", required=True),
        ToolParameter("content", "string", "章节内容", required=True),
        ToolParameter("title", "string", "章节标题（可选）", required=False, default=None),
    ]
    
    async def execute(
        self, 
        volume: int, 
        chapter: int, 
        content: str,
        title: str = None
    ) -> ToolResult:
        project_dir = self.context.get("project_dir")
        
        if not project_dir:
            return ToolResult(
                success=False,
                error="项目目录未指定"
            )
        
        try:
            # 创建章节目录
            chapters_dir = os.path.join(project_dir, "章节", f"卷{volume}")
            os.makedirs(chapters_dir, exist_ok=True)
            
            # 生成章节文件
            title = title or f"第{chapter}章"
            filename = f"第{chapter:03d}章.md"
            
            # 添加元信息
            content_with_meta = f"""# {title}

---

**卷名**：卷{volume}  
**章节**：第{chapter:03d}章  
**字数**：{len(content)}字  
**创作日期**：{datetime.now().strftime('%Y-%m-%d')}  
**状态**：待审核

---

## 正文

{content}

---

*本章由 OpenNovel 创作*

*生成时间：{datetime.now().isoformat()}*

---

© 2026 OpenNovel | Powered by iFlow
"""
            
            file_path = os.path.join(chapters_dir, filename)
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content_with_meta)
            
            return ToolResult(
                success=True,
                data={
                    "file_path": file_path,
                    "volume": volume,
                    "chapter": chapter,
                    "word_count": len(content)
                },
                metadata={"volume": volume, "chapter": chapter}
            )
        
        except Exception as e:
            return ToolResult(success=False, error=str(e))


class GetProjectSummaryTool(Tool):
    """
    获取项目摘要工具
    """
    
    name = "get_project_summary"
    description = "获取项目的整体状态摘要，包括字数、章节、角色、伏笔统计"
    category = ToolCategory.PROJECT
    parameters = []
    
    async def execute(self) -> ToolResult:
        memory_manager = self.context.get("memory_manager")
        
        if not memory_manager:
            return ToolResult(
                success=False,
                error="MemoryManager未初始化"
            )
        
        try:
            summary = memory_manager.get_project_summary()
            
            return ToolResult(
                success=True,
                data=summary,
                metadata={}
            )
        except Exception as e:
            return ToolResult(success=False, error=str(e))


class UpdateCharacterStateTool(Tool):
    """
    更新角色状态工具
    """
    
    name = "update_character_state"
    description = "更新角色在故事中的当前状态（位置、能力、关系等）"
    category = ToolCategory.PROJECT
    parameters = [
        ToolParameter("name", "string", "角色名称", required=True),
        ToolParameter("location", "string", "当前位置", required=False, default=None),
        ToolParameter("abilities", "array", "能力列表", required=False, default=None),
        ToolParameter("development_stage", "string", "发展阶段", required=False, default=None),
        ToolParameter("milestone", "string", "成长里程碑事件", required=False, default=None),
    ]
    
    async def execute(
        self,
        name: str,
        location: str = None,
        abilities: List[str] = None,
        development_stage: str = None,
        milestone: str = None
    ) -> ToolResult:
        tracking_manager = self.context.get("tracking_manager")
        
        if not tracking_manager:
            return ToolResult(
                success=False,
                error="TrackingManager未初始化"
            )
        
        try:
            # 更新角色状态
            update_data = {}
            if location:
                update_data["location"] = location
            if abilities:
                update_data["abilities"] = abilities
            if development_stage:
                update_data["development_stage"] = development_stage
            
            if update_data:
                tracking_manager.update_character(name, **update_data)
            
            # 添加里程碑
            if milestone:
                chapter = self.context.get("current_chapter", 1)
                tracking_manager.add_milestone(name, chapter, milestone)
            
            return ToolResult(
                success=True,
                data={"name": name, "updated": True},
                metadata={}
            )
        
        except Exception as e:
            return ToolResult(success=False, error=str(e))
