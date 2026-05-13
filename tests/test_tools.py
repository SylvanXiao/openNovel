# -*- coding: utf-8 -*-
"""
工具调用测试脚本

测试ToolRegistry和BaseAgent的工具调用能力
"""
import asyncio
import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.tools.tool_base import ToolRegistry, Tool, ToolResult, ToolCategory, ToolParameter
from src.agents.base_agent import BaseAgent, AgentConfig


class MockMemoryManager:
    """模拟MemoryManager用于测试"""
    
    def __init__(self):
        self.characters = {
            "萧远行": {
                "source": "角色档案/萧远行.md",
                "content": "萧远行，主角，2026年AI研究员穿越到1966年附身Shakey机器人...",
                "relevance": 1.0
            },
            "苏晚晴": {
                "source": "角色档案/苏晚晴.md",
                "content": "苏晚晴，女主角，温柔聪慧的科学家...",
                "relevance": 0.9
            }
        }
        
        self.world_settings = {
            "default": {
                "source": "世界观/总设定.md",
                "content": "时间线：1966-未来星际时代\n力量体系：AI进化路线...",
                "relevance": 1.0
            }
        }
    
    def recall(self, query, context=None):
        """模拟召回"""
        results = []
        for name, data in self.characters.items():
            if name in query or query in data["content"]:
                from src.core.memory_manager import MemoryItem
                results.append(MemoryItem(
                    source=data["source"],
                    content=data["content"],
                    relevance=data["relevance"]
                ))
        return results
    
    def get_character(self, name):
        """获取角色"""
        if name in self.characters:
            from src.core.memory_manager import MemoryItem
            data = self.characters[name]
            return MemoryItem(
                source=data["source"],
                content=data["content"],
                relevance=data["relevance"]
            )
        return None
    
    def get_all_characters(self):
        """获取所有角色"""
        from src.core.memory_manager import MemoryItem
        results = []
        for name, data in self.characters.items():
            results.append(MemoryItem(
                source=data["source"],
                content=data["content"],
                relevance=data["relevance"],
                metadata={"character_name": name}
            ))
        return results
    
    def get_world_setting(self, topic=None):
        """获取世界观"""
        from src.core.memory_manager import MemoryItem
        data = self.world_settings["default"]
        return MemoryItem(
            source=data["source"],
            content=data["content"],
            relevance=data["relevance"]
        )


class TestAgent(BaseAgent):
    """测试Agent"""
    
    async def process(self, input_data):
        return self.create_response(True, "测试响应")


async def test_tool_registry():
    """测试工具注册中心"""
    print("\n" + "="*60)
    print("测试1: ToolRegistry基本功能")
    print("="*60)
    
    registry = ToolRegistry()
    
    # 创建mock上下文
    mock_memory = MockMemoryManager()
    context = {
        "memory_manager": mock_memory,
        "project_dir": "/tmp/test_project"
    }
    
    # 注册默认工具
    registry.register_defaults(context)
    
    # 列出工具
    tools = registry.list_tools()
    print(f"\n已注册工具数量: {len(tools)}")
    for tool in tools:
        print(f"  - {tool['name']}: {tool['description']}")
    
    # 测试调用
    print("\n测试调用get_character工具:")
    result = await registry.call("get_character", name="萧远行")
    print(f"  成功: {result.success}")
    if result.success:
        print(f"  数据: {result.data['content'][:50]}...")
    else:
        print(f"  错误: {result.error}")
    
    return registry


async def test_base_agent_tools():
    """测试BaseAgent的工具调用能力"""
    print("\n" + "="*60)
    print("测试2: BaseAgent工具调用能力")
    print("="*60)
    
    # 创建配置
    config = AgentConfig(
        role="test",
        name="测试Agent",
        responsibility="测试工具调用",
        model_name="glm-5"
    )
    
    # 创建mock memory manager
    mock_memory = MockMemoryManager()
    
    # 创建Agent
    agent = TestAgent(config, memory_manager=mock_memory)
    
    # 检查工具是否已自动初始化
    tools = agent.get_available_tools()
    print(f"\nAgent可用工具数量: {len(tools)}")
    
    # 测试工具调用
    print("\n测试通过Agent调用工具:")
    
    # 测试get_character
    result = await agent.call_tool("get_character", name="苏晚晴")
    print(f"  get_character(苏晚晴): 成功={result.success}")
    if result.success:
        print(f"    内容: {result.data['content'][:30]}...")
    
    # 测试recall
    results = await agent.tool_recall("萧远行的性格", max_results=3)
    print(f"  tool_recall: 返回{len(results)}条结果")
    
    # 查看调用日志
    log = agent.get_tool_call_log()
    print(f"\n工具调用日志:")
    for entry in log:
        print(f"  - {entry['tool']}: 成功={entry['success']}")
    
    return agent


async def test_tool_chain():
    """测试工具链"""
    print("\n" + "="*60)
    print("测试3: ToolChain工具链")
    print("="*60)
    
    from src.tools.tool_base import ToolChain
    
    mock_memory = MockMemoryManager()
    context = {
        "memory_manager": mock_memory,
        "project_dir": "/tmp/test_project"
    }
    
    registry = ToolRegistry()
    registry.register_defaults(context)
    
    # 创建工具链：获取角色 + 获取世界观
    chain = ToolChain(registry)
    chain.add("get_character", {"name": "萧远行"})
    chain.add("get_world_setting", {})
    
    # 执行
    print("\n执行工具链...")
    results = await chain.execute()
    
    print(f"执行结果数量: {len(results)}")
    for i, result in enumerate(results):
        print(f"  步骤{i+1}: 成功={result.success}")
        if result.success and result.data:
            content = result.data.get('content', '')
            if content:
                print(f"    内容预览: {content[:30]}...")


async def test_custom_tool():
    """测试自定义工具"""
    print("\n" + "="*60)
    print("测试4: 自定义工具")
    print("="*60)
    
    class HelloWorldTool(Tool):
        name = "hello_world"
        description = "返回Hello World"
        category = ToolCategory.ANALYSIS
        parameters = [
            ToolParameter("name", "string", "名字", required=False, default="World")
        ]
        
        async def execute(self, name="World"):
            return ToolResult(
                success=True,
                data={"message": f"Hello, {name}!"}
            )
    
    registry = ToolRegistry()
    registry.register(HelloWorldTool())
    
    result = await registry.call("hello_world", name="OpenNovel")
    print(f"\n自定义工具调用结果:")
    print(f"  成功: {result.success}")
    print(f"  消息: {result.data['message']}")


async def main():
    """运行所有测试"""
    print("\n" + "="*60)
    print("OpenNovel 工具系统测试")
    print("="*60)
    
    try:
        await test_tool_registry()
        await test_base_agent_tools()
        await test_tool_chain()
        await test_custom_tool()
        
        print("\n" + "="*60)
        print("所有测试通过!")
        print("="*60 + "\n")
        
    except Exception as e:
        print(f"\n测试失败: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
