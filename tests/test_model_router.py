# -*- coding: utf-8 -*-
"""测试模型路由功能"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.core import ModelManager, ModelRouter, TaskComplexity


class Colors:
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    CYAN = '\033[96m'
    END = '\033[0m'
    BOLD = '\033[1m'


def print_success(msg):
    print(f"{Colors.GREEN}✓ {msg}{Colors.END}")


def print_info(msg):
    print(f"{Colors.CYAN}  {msg}{Colors.END}")


def print_header(title):
    print(f"\n{Colors.CYAN}{'='*60}{Colors.END}")
    print(f"{Colors.BOLD}  {title}{Colors.END}")
    print(f"{Colors.CYAN}{'='*60}{Colors.END}\n")


async def test_router():
    """测试模型路由"""
    print_header("模型路由测试")
    
    # 初始化路由器
    router = ModelRouter(config_path="config/agent-config.json")
    
    print_info(f"已加载模型: {list(router.models.keys())}")
    
    # 1. 测试健康检查
    print("\n--- 测试1: 健康检查 ---")
    health = await router.health_check()
    for model, status in health.items():
        status_icon = "✅" if "healthy" in status.value else "❌"
        print(f"  {status_icon} {model}: {status.value}")
    
    # 2. 测试模型选择
    print("\n--- 测试2: 智能模型选择 ---")
    
    # 简单任务
    model = router.select_model(task_type="simple_chat")
    print_info(f"简单聊天 -> {model}")
    
    # 复杂任务
    model = router.select_model(task_type="write_chapter")
    print_info(f"章节撰写 -> {model}")
    
    # 推理任务
    model = router.select_model(task_type="fact_check")
    print_info(f"事实核查 -> {model}")
    
    # 指定角色
    model = router.select_model(role="科渊")
    print_info(f"科渊角色 -> {model}")
    
    # 3. 测试调用（自动路由）
    print("\n--- 测试3: 自动路由调用 ---")
    
    result = await router.call(
        prompt="用一句话介绍你自己",
        task_type="simple_chat",
        max_tokens=50
    )
    
    if result.success:
        print_success(f"调用成功! 使用模型: {result.model_used}")
        print_info(f"响应: {result.content[:100]}")
        if result.fallback_used:
            print_info(f"⚠️ 使用了故障转移 (原模型: {result.original_model})")
    else:
        print(f"  ❌ 调用失败: {result.error}")
    
    # 4. 测试故障转移
    print("\n--- 测试4: 故障转移 ---")
    
    # 故意使用不存在的模型名，测试自动转移
    result = await router.call(
        prompt="你好",
        preferred_model="non-existent-model",
        max_tokens=20
    )
    
    if result.success:
        print_success(f"故障转移成功! 使用模型: {result.model_used}")
        print_info(f"原模型不存在，自动切换到可用模型")
    else:
        print(f"  ❌ 故障转移失败: {result.error}")
    
    # 5. 显示统计
    print("\n--- 测试5: 路由统计 ---")
    stats = router.get_stats()
    print_info(f"总模型数: {stats['total_models']}")
    print_info(f"健康模型数: {stats['healthy_models']}")
    print_info(f"总调用次数: {stats['total_calls']}")
    print_info(f"总体成功率: {stats['overall_success_rate']:.1%}")
    
    print("\n各模型详情:")
    for name, info in stats['models'].items():
        if info['total_calls'] > 0:
            print(f"  {name}:")
            print(f"    调用: {info['total_calls']}, 成功率: {info['success_rate']:.1%}")
            print(f"    平均响应: {info['avg_response_time']:.2f}s")


async def test_model_manager():
    """测试ModelManager集成"""
    print_header("ModelManager集成测试")
    
    manager = ModelManager(config_path="config/agent-config.json", enable_router=True)
    
    # 测试带路由的调用
    print("\n--- 测试: 智能路由调用 ---")
    
    result = await manager.call_with_routing(
        prompt="你好，请用一句话回答",
        role="笔墨",
        max_tokens=30
    )
    
    if result.success:
        print_success(f"调用成功! 模型: {result.model_used}")
        print_info(f"响应: {result.content}")
    else:
        print(f"  ❌ 调用失败: {result.error}")
    
    # 获取统计
    stats = manager.get_routing_stats()
    print_info(f"\n路由统计: {stats.get('total_calls', 0)} 次调用")


async def main():
    print("=" * 60)
    print(f"{Colors.BOLD}  OpenNovel 模型路由系统测试{Colors.END}")
    print("=" * 60)
    
    await test_router()
    await test_model_manager()
    
    print("\n" + "=" * 60)
    print(f"{Colors.GREEN}  测试完成!{Colors.END}")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
