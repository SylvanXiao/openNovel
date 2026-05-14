# -*- coding: utf-8 -*-
"""
OpenNovel 工具系统

提供Agent可调用的工具：
- 记忆检索工具
- 角色查询工具
- 章节获取工具
- 书名检查工具
- 伏笔管理工具
- 网络搜索工具
- 历史核查工具
- 科学核查工具
"""

from .tool_base import (
    Tool, ToolRegistry, ToolResult, ToolCategory, ToolParameter, ToolChain
)
from .memory_tools import (
    RecallTool, GetCharacterTool, GetWorldTool, 
    GetChapterTool, GetRecentChaptersTool, SearchTool,
    GetAllCharactersTool, GetOutlineTool
)
from .project_tools import (
    CheckBookNameTool, UpdateForeshadowTool, 
    SaveChapterTool, GetForeshadowsTool,
    GetProjectSummaryTool, UpdateCharacterStateTool
)
from .web_tools import (
    WebSearchTool, WebFetchTool, WikipediaSearchTool,
    ScienceFactCheckTool, HistoryFactCheckTool
)

__all__ = [
    # 基类
    'Tool', 'ToolRegistry', 'ToolResult', 'ToolCategory', 'ToolParameter', 'ToolChain',
    # 记忆工具
    'RecallTool', 'GetCharacterTool', 'GetWorldTool',
    'GetChapterTool', 'GetRecentChaptersTool', 'SearchTool',
    'GetAllCharactersTool', 'GetOutlineTool',
    # 项目工具
    'CheckBookNameTool', 'UpdateForeshadowTool',
    'SaveChapterTool', 'GetForeshadowsTool',
    'GetProjectSummaryTool', 'UpdateCharacterStateTool',
    # 网络工具
    'WebSearchTool', 'WebFetchTool', 'WikipediaSearchTool',
    'ScienceFactCheckTool', 'HistoryFactCheckTool'
]