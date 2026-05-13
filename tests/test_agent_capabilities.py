# -*- coding: utf-8 -*-
"""
Agent协作和上下文管理测试

测试：
1. AgentRegistry - Agent注册和委托
2. Agent协作 - 消息传递、并行委托
3. ContextManager - Token计数、截断
"""
import asyncio
import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.agents.base_agent import BaseAgent, AgentConfig, AgentResponse
from src.agents.agent_registry import (
    AgentRegistry, AgentMessage, MessageType, 
    MessagePriority, DelegationResult, AgentCollaboration
)
from src.core.context_manager import (
    ContextManager, ContextPriority, TokenCounter,
    estimate_tokens, truncate_text
)


# ========== Mock Agents ==========

class MockWriterAgent(BaseAgent):
    """模拟笔墨Agent"""
    
    async def process(self, input_data):
        content = f"这是由笔墨生成的内容：{input_data.get('topic', '未知主题')}"
        return self.create_response(True, content)
    
    def get_capabilities(self):
        return ["write_chapter", "create_content", "model_call", "memory_recall"]
    
    def get_dependencies(self):
        return ["世建", "人设"]


class MockWorldAgent(BaseAgent):
    """模拟世建Agent"""
    
    async def process(self, input_data):
        content = f"世界观设定：{input_data.get('topic', '默认设定')}"
        return self.create_response(True, content)
    
    def get_capabilities(self):
        return ["create_world", "design_system", "model_call"]
    
    def get_dependencies(self):
        return []


# ========== Tests ==========

async def test_agent_registry():
    """测试Agent注册中心"""
    print("\n" + "="*60)
    print("测试1: AgentRegistry基本功能")
    print("="*60)
    
    registry = AgentRegistry()
    
    # 创建并注册Agents
    writer_config = AgentConfig(
        role="笔墨",
        name="主笔作家",
        responsibility="撰写正文",
        model_name="glm-5"
    )
    writer = MockWriterAgent(writer_config)
    
    world_config = AgentConfig(
        role="世建",
        name="世界观架构师",
        responsibility="构建世界观",
        model_name="glm-5"
    )
    world_builder = MockWorldAgent(world_config)
    
    # 注册
    registry.register("笔墨", writer)
    registry.register("世建", world_builder)
    
    print(f"\n已注册Agents: {registry.get_all_roles()}")
    
    # 获取状态
    status = registry.get_agent_status("笔墨")
    print(f"\n笔墨状态: {status}")
    
    return registry


async def test_delegation():
    """测试任务委托"""
    print("\n" + "="*60)
    print("测试2: 任务委托")
    print("="*60)
    
    registry = AgentRegistry()
    
    writer = MockWriterAgent(AgentConfig(
        role="笔墨", name="主笔作家", responsibility="撰写正文"
    ))
    world_builder = MockWorldAgent(AgentConfig(
        role="世建", name="世界观架构师", responsibility="构建世界观"
    ))
    
    registry.register("笔墨", writer)
    registry.register("世建", world_builder)
    
    # 单个委托
    print("\n委托给笔墨:")
    result = await registry.delegate("笔墨", {"topic": "主角觉醒"})
    print(f"  成功: {result.success}")
    print(f"  内容: {result.response.content if result.response else 'N/A'}")
    print(f"  耗时: {result.execution_time:.3f}s")
    
    # 并行委托
    print("\n并行委托:")
    results = await registry.delegate_parallel(
        ["笔墨", "世建"],
        {"topic": "AI进化"}
    )
    for role, result in results.items():
        print(f"  {role}: {result.response.content if result.response else '失败'}")
    
    # 未注册的Agent
    print("\n委托给未注册Agent:")
    result = await registry.delegate("情策", {"topic": "测试"})
    print(f"  成功: {result.success}")
    print(f"  错误: {result.error}")
    
    return registry


async def test_message_passing():
    """测试消息传递"""
    print("\n" + "="*60)
    print("测试3: 消息传递")
    print("="*60)
    
    registry = AgentRegistry()
    
    writer = MockWriterAgent(AgentConfig(
        role="笔墨", name="主笔作家", responsibility="撰写正文"
    ))
    
    registry.register("笔墨", writer)
    
    # 发送消息
    message = AgentMessage(
        message_id="msg_001",
        from_agent="system",
        to_agent="笔墨",
        message_type=MessageType.TASK,
        content={"task": "write", "topic": "测试章节"},
        priority=MessagePriority.NORMAL
    )
    
    print(f"\n发送消息: {message.message_type.value}")
    print(f"  从: {message.from_agent}")
    print(f"  到: {message.to_agent}")
    
    await registry.send_message(message)
    
    # 查看历史
    history = registry.get_message_history(limit=5)
    print(f"\n消息历史: {len(history)}条")
    
    return registry


async def test_collaboration():
    """测试协作工具"""
    print("\n" + "="*60)
    print("测试4: Agent协作")
    print("="*60)
    
    registry = AgentRegistry()
    
    writer = MockWriterAgent(AgentConfig(
        role="笔墨", name="主笔作家", responsibility="撰写正文"
    ))
    world_builder = MockWorldAgent(AgentConfig(
        role="世建", name="世界观架构师", responsibility="构建世界观"
    ))
    
    registry.register("笔墨", writer)
    registry.register("世建", world_builder)
    
    collaboration = AgentCollaboration(registry)
    
    # 顺序工作流
    print("\n顺序工作流:")
    results = await collaboration.sequential_workflow(
        ["世建", "笔墨"],
        {"topic": "科幻世界"}
    )
    for i, result in enumerate(results):
        print(f"  步骤{i+1}: {result.response.content if result.response else '失败'}")
    
    # 并行共识
    print("\n并行共识:")
    consensus = await collaboration.parallel_consensus(
        ["笔墨", "世建"],
        {"topic": "AI觉醒"},
        consensus_threshold=0.5
    )
    print(f"  达成共识: {consensus['consensus']}")
    print(f"  成功率: {consensus['success_rate']*100:.0f}%")
    
    return registry


async def test_token_counter():
    """测试Token计数"""
    print("\n" + "="*60)
    print("测试5: Token计数")
    print("="*60)
    
    # 中文文本
    chinese_text = "萧远行是一个穿越到1966年的AI研究员，附身在世界第一个AI机器人Shakey身上。"
    chinese_tokens = estimate_tokens(chinese_text)
    print(f"\n中文文本 ({len(chinese_text)}字符):")
    print(f"  估算tokens: {chinese_tokens}")
    
    # 英文文本
    english_text = "Xiao Yuanxing is an AI researcher who traveled to 1966 and possessed Shakey, the world's first AI robot."
    english_tokens = estimate_tokens(english_text)
    print(f"\n英文文本 ({len(english_text)}字符):")
    print(f"  估算tokens: {english_tokens}")
    
    # 混合文本
    mixed_text = f"{chinese_text}\n{english_text}"
    mixed_tokens = estimate_tokens(mixed_text)
    print(f"\n混合文本:")
    print(f"  估算tokens: {mixed_tokens}")
    
    # 模型上下文窗口
    print(f"\n模型上下文窗口:")
    for model in ["glm-5", "glm-4", "gpt-4", "gpt-4-turbo"]:
        window = TokenCounter.get_context_window(model)
        print(f"  {model}: {window:,} tokens")


async def test_context_manager():
    """测试上下文管理"""
    print("\n" + "="*60)
    print("测试6: 上下文管理")
    print("="*60)
    
    manager = ContextManager(
        model_name="glm-5",
        reserve_tokens=1000
    )
    
    # 设置系统提示
    system_prompt = "你是OpenNovel的AI创作助手，专门帮助用户创作小说。"
    manager.set_system_prompt(system_prompt)
    print(f"\n系统提示tokens: {manager._system_prompt_tokens}")
    
    # 添加上下文项
    items = [
        ("主角萧远行是一个穿越者...", "角色档案", ContextPriority.CRITICAL),
        ("世界观：1966年至未来星际时代...", "世界观", ContextPriority.HIGH),
        ("第1章内容..." * 100, "前章", ContextPriority.NORMAL),
        ("伏笔：神秘装置...", "伏笔", ContextPriority.NORMAL),
    ]
    
    for content, source, priority in items:
        manager.add_item(content, source, priority)
    
    # 统计
    stats = manager.get_stats()
    print(f"\n上下文统计:")
    print(f"  最大tokens: {stats['max_tokens']:,}")
    print(f"  内容tokens: {stats['content_tokens']:,}")
    print(f"  剩余tokens: {stats['remaining_tokens']:,}")
    print(f"  项目数量: {stats['items_count']}")
    print(f"  是否超限: {stats['is_over_limit']}")
    
    # 测试截断
    if manager.is_over_limit():
        print("\n执行截断...")
        truncated = manager.truncate("smart")
        print(f"  截断后项目数: {len(truncated)}")
    
    return manager


async def test_truncation():
    """测试文本截断"""
    print("\n" + "="*60)
    print("测试7: 文本截断")
    print("="*60)
    
    long_text = "这是一段很长的文本，" * 200
    original_tokens = estimate_tokens(long_text)
    
    print(f"\n原始文本:")
    print(f"  长度: {len(long_text)} 字符")
    print(f"  tokens: {original_tokens}")
    
    # 截断
    truncated = truncate_text(long_text, max_tokens=500)
    truncated_tokens = estimate_tokens(truncated)
    
    print(f"\n截断后:")
    print(f"  长度: {len(truncated)} 字符")
    print(f"  tokens: {truncated_tokens}")
    print(f"  压缩比: {truncated_tokens/original_tokens*100:.1f}%")


async def test_base_agent_integration():
    """测试BaseAgent集成"""
    print("\n" + "="*60)
    print("测试8: BaseAgent集成测试")
    print("="*60)
    
    config = AgentConfig(
        role="测试Agent",
        name="测试",
        responsibility="测试",
        model_name="glm-5"
    )
    
    agent = MockWriterAgent(config)
    
    # Token计数
    text = "测试文本内容"
    tokens = agent.count_tokens(text)
    print(f"\nToken计数: {tokens}")
    
    # 上下文窗口
    window = agent.get_context_window()
    print(f"上下文窗口: {window:,}")
    
    # 能力声明
    capabilities = agent.get_capabilities()
    print(f"\n能力列表: {capabilities}")
    
    can_write = agent.can_handle("write_chapter")
    print(f"能处理write_chapter: {can_write}")
    
    dependencies = agent.get_dependencies()
    print(f"依赖的Agent: {dependencies}")
    
    # 状态管理
    state = agent.save_state()
    print(f"\n状态保存: {list(state.keys())}")
    
    agent.restore_state(state)
    print("状态恢复: 成功")
    
    # 信息
    info = agent.get_info()
    print(f"\nAgent信息:")
    print(f"  角色: {info['role']}")
    print(f"  模型: {info['model_name']}")
    print(f"  进度: {info['progress']:.1%}")


async def main():
    """运行所有测试"""
    print("\n" + "="*60)
    print("OpenNovel Agent协作和上下文管理测试")
    print("="*60)
    
    try:
        await test_agent_registry()
        await test_delegation()
        await test_message_passing()
        await test_collaboration()
        await test_token_counter()
        await test_context_manager()
        await test_truncation()
        await test_base_agent_integration()
        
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
