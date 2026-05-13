# -*- coding: utf-8 -*-
"""OpenNovel 系统测试脚本"""
import sys
import asyncio
import tempfile
import os
import shutil

sys.path.insert(0, '.')

from src.tools.tool_base import ToolRegistry
from src.core.memory_manager import MemoryManager
from src.core.project_manager import ProjectManager
from src.core.model_manager import ModelManager

async def test_tools():
    """测试工具系统"""
    print("\n" + "="*60)
    print("测试工具系统")
    print("="*60)
    
    # 创建临时项目目录
    temp_dir = tempfile.mkdtemp()
    try:
        os.makedirs(os.path.join(temp_dir, '创作资料'), exist_ok=True)
        os.makedirs(os.path.join(temp_dir, '大纲'), exist_ok=True)
        os.makedirs(os.path.join(temp_dir, '章节'), exist_ok=True)
        
        memory_manager = MemoryManager(temp_dir)
        
        registry = ToolRegistry()
        context = {
            'memory_manager': memory_manager,
            'project_dir': temp_dir,
        }
        registry.register_defaults(context)
        
        tools = registry.list_tools()
        print(f"\n已注册 {len(tools)} 个工具:")
        for t in tools:
            print(f"  - {t['name']}")
        
        print("\n测试工具调用:")
        
        results = []
        
        # 测试 recall
        result = await registry.call('recall', query='测试查询')
        results.append(('recall', result.success, result.error))
        
        # 测试 get_character (空项目预期失败)
        result = await registry.call('get_character', name='测试角色')
        # 预期失败：空项目没有角色
        expected_fail = not result.success and '未找到' in (result.error or '')
        results.append(('get_character', result.success or expected_fail, result.error if not expected_fail else '(预期)空项目无数据'))
        
        # 测试 get_world (空项目预期失败)
        result = await registry.call('get_world')
        expected_fail = not result.success and '未找到' in (result.error or '')
        results.append(('get_world', result.success or expected_fail, result.error if not expected_fail else '(预期)空项目无数据'))
        
        # 测试 save_chapter
        result = await registry.call('save_chapter', volume=1, chapter=1, content='测试内容')
        results.append(('save_chapter', result.success, result.error))
        
        # 测试 get_project_summary
        result = await registry.call('get_project_summary')
        results.append(('get_project_summary', result.success, result.error))
        
        passed = sum(1 for r in results if r[1])
        print(f"\n结果: {passed}/{len(results)} 通过")
        
        for name, success, error in results:
            status = "OK" if success else "FAIL"
            print(f"  {name}: [{status}] {error or ''}")
        
        return passed == len(results)
        
    finally:
        shutil.rmtree(temp_dir)


def test_project_manager():
    """测试项目管理"""
    print("\n" + "="*60)
    print("测试项目管理")
    print("="*60)
    
    temp_dir = tempfile.mkdtemp()
    try:
        pm = ProjectManager(projects_root=temp_dir)
        
        # 测试创建项目
        print("\n1. 创建项目...")
        project = pm.create_project(
            name="测试小说",
            genre="科幻",
            style="硬核科幻",
            mode="inspiration",
            target_words=100000
        )
        print(f"   项目ID: {project.project_id}")
        print(f"   项目名: {project.name}")
        
        # 测试列出项目
        print("\n2. 列出项目...")
        projects = pm.list_projects()
        print(f"   找到 {len(projects)} 个项目")
        
        # 测试加载项目
        print("\n3. 加载项目...")
        loaded = pm.load_project(project.project_id)
        print(f"   加载成功: {loaded.name}")
        
        # 测试更新项目
        print("\n4. 更新项目...")
        loaded.current_words = 5000
        pm._save_project()
        
        return True
        
    except Exception as e:
        print(f"   错误: {e}")
        return False
    finally:
        shutil.rmtree(temp_dir)


async def test_model_call():
    """测试模型调用"""
    print("\n" + "="*60)
    print("测试模型调用")
    print("="*60)
    
    try:
        mm = ModelManager(config_path='config/agent-config.json')
        
        models = list(mm.credentials.keys())
        print(f"\n可用模型: {models}")
        
        # 测试第一个模型
        model = models[0]
        print(f"\n测试模型: {model}")
        print("发送测试请求...")
        
        result = await mm.call_model(
            model,
            "请回复：OpenNovel测试成功",
            max_tokens=50
        )
        
        if result.get('success'):
            response = result.get('response', '')
            print(f"响应: {response[:100]}...")
            return True
        else:
            print(f"失败: {result.get('error')}")
            return False
            
    except Exception as e:
        print(f"错误: {e}")
        return False


def test_agent_workflow():
    """测试Agent工作流"""
    print("\n" + "="*60)
    print("测试Agent工作流")
    print("="*60)
    
    try:
        from src.agents import ShijianAgent
        
        mm = ModelManager(config_path='config/agent-config.json')
        agent = ShijianAgent(model_manager=mm)
        
        print(f"\nAgent: {agent.config.name}")
        print(f"模型: {agent.config.model_name}")
        print(f"工具数: {len(agent.get_available_tools())}")
        
        # 测试process方法是否存在
        assert hasattr(agent, 'process'), "缺少process方法"
        
        return True
        
    except Exception as e:
        print(f"错误: {e}")
        return False


async def main():
    """主测试函数"""
    print("\n" + "="*60)
    print("OpenNovel 系统测试")
    print("="*60)
    
    results = {}
    
    # 运行测试
    results['工具系统'] = await test_tools()
    results['项目管理'] = test_project_manager()
    results['模型调用'] = await test_model_call()
    results['Agent工作流'] = test_agent_workflow()
    
    # 汇总结果
    print("\n" + "="*60)
    print("测试结果汇总")
    print("="*60)
    
    for name, passed in results.items():
        status = "通过" if passed else "失败"
        print(f"  {name}: {status}")
    
    total = len(results)
    passed = sum(1 for v in results.values() if v)
    print(f"\n总计: {passed}/{total} 通过")
    
    return passed == total


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
