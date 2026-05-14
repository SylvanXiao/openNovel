# -*- coding: utf-8 -*-
"""
工具基类和工具注册中心

定义工具的标准接口和注册管理机制
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, field
from enum import Enum
import asyncio


class ToolCategory(Enum):
    """工具类别"""
    MEMORY = "memory"         # 记忆检索
    PROJECT = "project"       # 项目管理
    WEB = "web"               # 网络搜索
    ANALYSIS = "analysis"     # 分析工具
    OUTPUT = "output"         # 输出工具


@dataclass
class ToolParameter:
    """工具参数定义"""
    name: str
    type: str  # string, number, boolean, array, object
    description: str
    required: bool = True
    default: Any = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "type": self.type,
            "description": self.description,
            "required": self.required,
            "default": self.default
        }


@dataclass
class ToolResult:
    """工具执行结果"""
    success: bool
    data: Any = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "data": self.data,
            "error": self.error,
            "metadata": self.metadata
        }


class Tool(ABC):
    """
    工具基类
    
    所有Agent可调用的工具都需要继承此类。
    
    实现要求：
    1. 定义 name, description, category
    2. 定义 parameters
    3. 实现 execute() 方法
    """
    
    name: str = "base_tool"
    description: str = "基础工具"
    category: ToolCategory = ToolCategory.ANALYSIS
    parameters: List[ToolParameter] = []
    
    def __init__(self, context: Dict[str, Any] = None):
        """
        初始化工具
        
        Args:
            context: 工具执行上下文（如memory_manager, project_dir等）
        """
        self.context = context or {}
    
    @abstractmethod
    async def execute(self, **kwargs) -> ToolResult:
        """
        执行工具
        
        Args:
            **kwargs: 工具参数
            
        Returns:
            ToolResult: 执行结果
        """
        pass
    
    def validate_parameters(self, kwargs: Dict[str, Any]) -> List[str]:
        """
        验证参数
        
        Args:
            kwargs: 提供的参数
            
        Returns:
            缺失的必需参数列表
        """
        missing = []
        for param in self.parameters:
            if param.required and param.name not in kwargs:
                if param.default is None:
                    missing.append(param.name)
        return missing
    
    def get_schema(self) -> Dict[str, Any]:
        """
        获取工具的JSON Schema
        
        用于API文档和Agent决策
        """
        return {
            "name": self.name,
            "description": self.description,
            "category": self.category.value,
            "parameters": [p.to_dict() for p in self.parameters]
        }
    
    async def __call__(self, **kwargs) -> ToolResult:
        """使工具可调用"""
        # 验证参数
        missing = self.validate_parameters(kwargs)
        if missing:
            return ToolResult(
                success=False,
                error=f"缺少必需参数: {', '.join(missing)}"
            )
        
        # 设置默认值
        for param in self.parameters:
            if param.name not in kwargs and param.default is not None:
                kwargs[param.name] = param.default
        
        return await self.execute(**kwargs)


class ToolRegistry:
    """
    工具注册中心
    
    管理所有可用工具，提供统一的调用接口。
    
    使用方式：
    ```python
    registry = ToolRegistry()
    registry.register(RecallTool(memory_manager=mm))
    
    # 调用工具
    result = await registry.call("recall", query="萧远行的性格")
    ```
    """
    
    def __init__(self):
        self._tools: Dict[str, Tool] = {}
    
    def register(self, tool: Tool) -> None:
        """
        注册工具
        
        Args:
            tool: 工具实例
        """
        self._tools[tool.name] = tool
    
    def unregister(self, name: str) -> bool:
        """
        注销工具
        
        Args:
            name: 工具名称
            
        Returns:
            是否成功注销
        """
        if name in self._tools:
            del self._tools[name]
            return True
        return False
    
    def get(self, name: str) -> Optional[Tool]:
        """获取工具"""
        return self._tools.get(name)
    
    def list_tools(self, category: ToolCategory = None) -> List[Dict[str, Any]]:
        """
        列出所有工具
        
        Args:
            category: 可选，筛选特定类别
            
        Returns:
            工具列表
        """
        tools = []
        for tool in self._tools.values():
            if category is None or tool.category == category:
                tools.append(tool.get_schema())
        return tools
    
    async def call(self, tool_name: str, **kwargs) -> ToolResult:
        """
        调用工具
        
        Args:
            tool_name: 工具名称
            **kwargs: 工具参数
            
        Returns:
            ToolResult: 执行结果
        """
        tool = self._tools.get(tool_name)
        if not tool:
            return ToolResult(
                success=False,
                error=f"工具 '{tool_name}' 未注册"
            )
        
        return await tool(**kwargs)
    
    def register_defaults(self, context: Dict[str, Any] = None) -> None:
        """
        注册默认工具集
        
        Args:
            context: 工具上下文（memory_manager等）
        """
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
        
        # 记忆工具
        self.register(RecallTool(context))
        self.register(GetCharacterTool(context))
        self.register(GetWorldTool(context))
        self.register(GetChapterTool(context))
        self.register(GetRecentChaptersTool(context))
        self.register(SearchTool(context))
        self.register(GetAllCharactersTool(context))
        self.register(GetOutlineTool(context))
        
        # 项目工具
        self.register(CheckBookNameTool(context))
        self.register(UpdateForeshadowTool(context))
        self.register(SaveChapterTool(context))
        self.register(GetForeshadowsTool(context))
        self.register(GetProjectSummaryTool(context))
        self.register(UpdateCharacterStateTool(context))
        
        # 网络工具
        self.register(WebSearchTool(context))
        self.register(WebFetchTool(context))
        self.register(WikipediaSearchTool(context))
        self.register(ScienceFactCheckTool(context))
        self.register(HistoryFactCheckTool(context))
    
    def has_tool(self, name: str) -> bool:
        """检查工具是否已注册"""
        return name in self._tools


class ToolChain:
    """
    工具链 - 按顺序执行多个工具
    
    使用场景：
    - 写章节前需要：get_character + get_world + get_recent_chapters
    - 确定书名时需要：check_book_name + save_book_name
    """
    
    def __init__(self, registry: ToolRegistry):
        self.registry = registry
        self._chain: List[tuple] = []  # [(tool_name, params), ...]
    
    def add(self, tool_name: str, params: Dict[str, Any] = None) -> 'ToolChain':
        """
        添加工具到链
        
        Args:
            tool_name: 工具名称
            params: 固定参数（运行时参数可通过execute传入）
            
        Returns:
            self，支持链式调用
        """
        self._chain.append((tool_name, params or {}))
        return self
    
    async def execute(self, runtime_params: Dict[str, Dict[str, Any]] = None) -> List[ToolResult]:
        """
        执行工具链
        
        Args:
            runtime_params: 运行时参数 {tool_name: {param: value}}
            
        Returns:
            各工具的执行结果列表
        """
        runtime_params = runtime_params or {}
        results = []
        
        for tool_name, fixed_params in self._chain:
            # 合并固定参数和运行时参数
            params = {**fixed_params}
            if tool_name in runtime_params:
                params.update(runtime_params[tool_name])
            
            result = await self.registry.call(tool_name, **params)
            results.append(result)
            
            # 如果某个工具失败，可以选择中断或继续
            if not result.success:
                # 默认继续执行，但记录错误
                pass
        
        return results
    
    def clear(self) -> None:
        """清空工具链"""
        self._chain.clear()
