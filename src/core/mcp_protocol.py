# -*- coding: utf-8 -*-
"""
MCP标准化接入协议
借鉴OpenWork的MCP（Model Context Protocol），统一工具接入标准
"""
import json
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class MCPTool:
    """MCP工具定义"""
    name: str                    # 工具名称
    display_name: str            # 显示名称
    description: str             # 工具描述
    category: str                 # 分类：writing/checking/generation
    version: str                 # 版本号
    parameters: List[Dict]       # 参数定义
    returns: Dict                # 返回值定义
    handler: Optional[Callable] = None  # 实际处理函数
    
    def to_dict(self):
        return {
            "name": self.name,
            "display_name": self.display_name,
            "description": self.description,
            "category": self.category,
            "version": self.version,
            "parameters": self.parameters,
            "returns": self.returns,
        }


@dataclass
class MCPRequest:
    """MCP请求"""
    tool: str                    # 要调用的工具名
    parameters: Dict[str, Any]   # 参数
    context: Dict[str, Any]      # 上下文（项目ID、用户信息等）
    request_id: str = ""         # 请求ID
    
    def to_dict(self):
        return asdict(self)


@dataclass
class MCPResponse:
    """MCP响应"""
    success: bool
    data: Any = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = None
    
    def to_dict(self):
        return asdict(self)


class MCPServer:
    """
    MCP服务器
    
    统一管理所有工具：
    1. 注册工具
    2. 调用工具
    3. 列出可用工具
    """
    
    def __init__(self):
        self.tools: Dict[str, MCPTool] = {}
    
    def register_tool(self, tool: MCPTool):
        """注册工具"""
        self.tools[tool.name] = tool
    
    def get_tool(self, name: str) -> Optional[MCPTool]:
        """获取工具"""
        return self.tools.get(name)
    
    def list_tools(self, category: str = None) -> List[Dict]:
        """列出可用工具"""
        tools = list(self.tools.values())
        if category:
            tools = [t for t in tools if t.category == category]
        return [t.to_dict() for t in tools]
    
    async def call_tool(self, request: MCPRequest) -> MCPResponse:
        """调用工具"""
        tool = self.tools.get(request.tool)
        if not tool:
            return MCPResponse(
                success=False,
                error=f"工具不存在: {request.tool}",
            )
        
        if not tool.handler:
            return MCPResponse(
                success=False,
                error=f"工具未实现: {request.tool}",
            )
        
        try:
            result = await tool.handler(request.parameters, request.context)
            return MCPResponse(
                success=True,
                data=result,
            )
        except Exception as e:
            return MCPResponse(
                success=False,
                error=str(e),
            )


# 全局MCP服务器实例
_mcp_server: Optional[MCPServer] = None

def get_mcp_server() -> MCPServer:
    """获取全局MCP服务器"""
    global _mcp_server
    if _mcp_server is None:
        _mcp_server = MCPServer()
        _register_default_tools()
    return _mcp_server


def _register_default_tools():
    """注册默认工具（示例）"""
    server = get_mcp_server()
    
    # 工具1：敏感词检查
    server.register_tool(MCPTool(
        name="sensitive_check",
        display_name="敏感词检查",
        description="检查文本中的敏感词和违规内容",
        category="checking",
        version="1.0.0",
        parameters=[
            {"name": "text", "type": "string", "required": True, "description": "要检查的文本"},
            {"name": "level", "type": "string", "required": False, "default": "normal", "description": "检查级别：strict/normal/loose"},
        ],
        returns={
            "type": "object",
            "properties": {
                "sensitive_count": {"type": "number"},
                "sensitive_words": {"type": "array"},
                "risk_level": {"type": "string"},
            },
        },
    ))
    
    # 工具2：章节写作
    server.register_tool(MCPTool(
        name="write_chapter",
        display_name="写章节",
        description="AI辅助写新章节",
        category="writing",
        version="1.0.0",
        parameters=[
            {"name": "chapter_num", "type": "number", "required": True, "description": "章节号"},
            {"name": "plot_point", "type": "string", "required": False, "description": "本章要点"},
            {"name": "words", "type": "number", "required": False, "default": 3000, "description": "目标字数"},
        ],
        returns={
            "type": "object",
            "properties": {
                "content": {"type": "string"},
                "word_count": {"type": "number"},
            },
        },
    ))
    
    # 工具3：生成封面
    server.register_tool(MCPTool(
        name="generate_cover",
        display_name="生成封面",
        description="AI生成小说封面",
        category="generation",
        version="1.0.0",
        parameters=[
            {"name": "genre", "type": "string", "required": True, "description": "小说类型"},
            {"name": "style", "type": "string", "required": False, "description": "封面风格"},
        ],
        returns={
            "type": "object",
            "properties": {
                "image_url": {"type": "string"},
                "preview": {"type": "string"},
            },
        },
    ))
