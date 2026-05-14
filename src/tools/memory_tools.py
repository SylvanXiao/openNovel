# -*- coding: utf-8 -*-
"""
记忆检索工具

提供对MemoryManager的封装，让Agent可以通过工具调用访问项目知识
"""
from typing import Dict, Any, List, Optional
from .tool_base import Tool, ToolResult, ToolCategory, ToolParameter
import os


class RecallTool(Tool):
    """
    智能记忆检索工具
    
    根据查询自动检索相关的角色、世界观、章节等内容
    """
    
    name = "recall"
    description = "智能检索项目知识库，返回与查询相关的角色、世界观、章节等内容"
    category = ToolCategory.MEMORY
    parameters = [
        ToolParameter("query", "string", "检索查询，描述你想找的内容", required=True),
        ToolParameter("max_results", "number", "最大返回结果数", required=False, default=5),
    ]
    
    async def execute(self, query: str, max_results: int = 5) -> ToolResult:
        memory_manager = self.context.get("memory_manager")
        
        if not memory_manager:
            return ToolResult(
                success=False,
                error="MemoryManager未初始化"
            )
        
        try:
            results = memory_manager.recall(query)[:max_results]
            return ToolResult(
                success=True,
                data=[{
                    "source": r.source,
                    "content": r.content[:1000],  # 截断过长内容
                    "relevance": r.relevance
                } for r in results],
                metadata={"query": query, "count": len(results)}
            )
        except Exception as e:
            return ToolResult(success=False, error=str(e))


class GetCharacterTool(Tool):
    """
    获取角色档案工具
    """
    
    name = "get_character"
    description = "获取指定角色的完整档案，包括性格、背景、能力、关系等"
    category = ToolCategory.MEMORY
    parameters = [
        ToolParameter("name", "string", "角色名称", required=True),
    ]
    
    async def execute(self, name: str) -> ToolResult:
        memory_manager = self.context.get("memory_manager")
        
        if not memory_manager:
            return ToolResult(
                success=False,
                error="MemoryManager未初始化"
            )
        
        try:
            character = memory_manager.get_character(name)
            
            if character:
                return ToolResult(
                    success=True,
                    data={
                        "source": character.source,
                        "content": character.content,
                        "metadata": character.metadata
                    },
                    metadata={"character_name": name}
                )
            else:
                return ToolResult(
                    success=False,
                    error=f"未找到角色「{name}」的档案",
                    data=None
                )
        except Exception as e:
            return ToolResult(success=False, error=str(e))


class GetWorldTool(Tool):
    """
    获取世界观设定工具
    """
    
    name = "get_world"
    description = "获取世界观设定，可指定特定主题（如力量体系、势力架构等）"
    category = ToolCategory.MEMORY
    parameters = [
        ToolParameter("topic", "string", "世界观主题（可选），如'力量体系'、'势力'", required=False, default=None),
    ]
    
    async def execute(self, topic: str = None) -> ToolResult:
        memory_manager = self.context.get("memory_manager")
        
        if not memory_manager:
            return ToolResult(
                success=False,
                error="MemoryManager未初始化"
            )
        
        try:
            world = memory_manager.get_world_setting(topic)
            
            if world:
                return ToolResult(
                    success=True,
                    data={
                        "source": world.source,
                        "content": world.content,
                        "topic": topic
                    },
                    metadata={"topic": topic}
                )
            else:
                return ToolResult(
                    success=False,
                    error="未找到世界观设定",
                    data=None
                )
        except Exception as e:
            return ToolResult(success=False, error=str(e))


class GetChapterTool(Tool):
    """
    获取指定章节工具
    """
    
    name = "get_chapter"
    description = "获取指定卷和章节的完整内容"
    category = ToolCategory.MEMORY
    parameters = [
        ToolParameter("volume", "number", "卷号", required=True),
        ToolParameter("chapter", "number", "章节号", required=True),
    ]
    
    async def execute(self, volume: int, chapter: int) -> ToolResult:
        memory_manager = self.context.get("memory_manager")
        
        if not memory_manager:
            return ToolResult(
                success=False,
                error="MemoryManager未初始化"
            )
        
        try:
            chapter_data = memory_manager.get_chapter(volume, chapter)
            
            if chapter_data:
                return ToolResult(
                    success=True,
                    data={
                        "source": chapter_data.source,
                        "content": chapter_data.content,
                        "volume": volume,
                        "chapter": chapter
                    },
                    metadata={"volume": volume, "chapter": chapter}
                )
            else:
                return ToolResult(
                    success=False,
                    error=f"未找到第{volume}卷第{chapter}章",
                    data=None
                )
        except Exception as e:
            return ToolResult(success=False, error=str(e))


class GetRecentChaptersTool(Tool):
    """
    获取最近章节工具
    """
    
    name = "get_recent_chapters"
    description = "获取最近的若干章节，用于保持情节连贯性"
    category = ToolCategory.MEMORY
    parameters = [
        ToolParameter("count", "number", "获取的章节数", required=False, default=3),
        ToolParameter("before_volume", "number", "截止卷号（可选）", required=False, default=None),
        ToolParameter("before_chapter", "number", "截止章节号（可选）", required=False, default=None),
    ]
    
    async def execute(
        self, 
        count: int = 3, 
        before_volume: int = None, 
        before_chapter: int = None
    ) -> ToolResult:
        memory_manager = self.context.get("memory_manager")
        
        if not memory_manager:
            return ToolResult(
                success=False,
                error="MemoryManager未初始化"
            )
        
        try:
            chapters = memory_manager.get_recent_chapters(
                count, before_volume, before_chapter
            )
            
            return ToolResult(
                success=True,
                data=[{
                    "source": ch.source,
                    "content": ch.content[:2000],  # 截断
                    "volume": ch.metadata.get("volume"),
                    "chapter": ch.metadata.get("chapter")
                } for ch in chapters],
                metadata={"count": len(chapters)}
            )
        except Exception as e:
            return ToolResult(success=False, error=str(e))


class SearchTool(Tool):
    """
    关键词搜索工具
    """
    
    name = "search"
    description = "在项目知识库中进行关键词搜索，返回匹配的所有内容"
    category = ToolCategory.MEMORY
    parameters = [
        ToolParameter("query", "string", "搜索关键词", required=True),
        ToolParameter("max_results", "number", "最大返回结果数", required=False, default=10),
    ]
    
    async def execute(self, query: str, max_results: int = 10) -> ToolResult:
        memory_manager = self.context.get("memory_manager")
        
        if not memory_manager:
            return ToolResult(
                success=False,
                error="MemoryManager未初始化"
            )
        
        try:
            results = memory_manager.search(query, max_results)
            
            return ToolResult(
                success=True,
                data=[{
                    "source": r.source,
                    "content": r.content[:500],
                    "relevance": r.relevance
                } for r in results],
                metadata={"query": query, "count": len(results)}
            )
        except Exception as e:
            return ToolResult(success=False, error=str(e))


class GetAllCharactersTool(Tool):
    """
    获取所有角色列表工具
    """
    
    name = "get_all_characters"
    description = "获取项目中所有角色的列表和简介"
    category = ToolCategory.MEMORY
    parameters = []
    
    async def execute(self) -> ToolResult:
        memory_manager = self.context.get("memory_manager")
        
        if not memory_manager:
            return ToolResult(
                success=False,
                error="MemoryManager未初始化"
            )
        
        try:
            characters = memory_manager.get_all_characters()
            
            return ToolResult(
                success=True,
                data=[{
                    "name": ch.metadata.get("character_name", ch.source),
                    "source": ch.source,
                    "summary": ch.content[:200]
                } for ch in characters],
                metadata={"count": len(characters)}
            )
        except Exception as e:
            return ToolResult(success=False, error=str(e))


class GetOutlineTool(Tool):
    """
    获取大纲工具
    """
    
    name = "get_outline"
    description = "获取小说大纲，可指定卷号"
    category = ToolCategory.MEMORY
    parameters = [
        ToolParameter("volume", "number", "卷号（可选，不指定则返回总大纲）", required=False, default=None),
    ]
    
    async def execute(self, volume: int = None) -> ToolResult:
        memory_manager = self.context.get("memory_manager")
        
        if not memory_manager:
            return ToolResult(
                success=False,
                error="MemoryManager未初始化"
            )
        
        try:
            outline = memory_manager.get_outline(volume)
            
            if outline:
                return ToolResult(
                    success=True,
                    data={
                        "source": outline.source,
                        "content": outline.content,
                        "volume": volume
                    },
                    metadata={"volume": volume}
                )
            else:
                return ToolResult(
                    success=False,
                    error="未找到大纲" + (f"（第{volume}卷）" if volume else ""),
                    data=None
                )
        except Exception as e:
            return ToolResult(success=False, error=str(e))
