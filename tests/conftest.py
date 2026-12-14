# -*- coding: utf-8 -*-
"""
pytest 共享 fixtures

提供：
- temp_project_dir: 临时项目目录
- mock_model_manager: 模拟的模型管理器
- mock_memory_manager: 模拟的记忆管理器
- api_client: FastAPI TestClient
- auth_token: 已认证用户的 token
"""
import os
import sys
import json
import tempfile
import shutil
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

# 确保 can import src modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Bypass system proxy for localhost
os.environ.setdefault("NO_PROXY", "localhost,127.0.0.1,::1")
os.environ.setdefault("no_proxy", "localhost,127.0.0.1,::1")

# 单测默认开放注册；邀请制专项用例自行 monkeypatch REGISTRATION_MODE
os.environ.setdefault("REGISTRATION_MODE", "open")

# 测试隔离：未显式指定时，把 data/ 与 projects/ 指向临时目录，避免测试污染真实数据库
# （历史上测试直接写生产 data/opennovel.db，累积了上百个 testuser_*/dupuser_* 残留账号）
if not os.getenv("OPENNOVEL_DATA_DIR"):
    _TEST_ROOT = tempfile.mkdtemp(prefix="opennovel_testdata_")
    os.environ["OPENNOVEL_DATA_DIR"] = _TEST_ROOT
    os.environ.setdefault("OPENNOVEL_PROJECTS_DIR", os.path.join(_TEST_ROOT, "projects"))


# live 测试：依赖「已启动的后端」或外部模型 API，不能放进默认 CI。
# 统一用 marker 收口，默认跳过；设置 OPENNOVEL_LIVE_TESTS=1 才执行。
def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "live: 需要运行中的后端或外部 API（OPENNOVEL_LIVE_TESTS=1 才执行）",
    )


def pytest_collection_modifyitems(config, items):
    if os.getenv("OPENNOVEL_LIVE_TESTS", "").lower() in ("1", "true", "yes"):
        return
    skip_live = pytest.mark.skip(
        reason="实时端到端测试：需 OPENNOVEL_LIVE_TESTS=1 与运行中的后端"
    )
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip_live)


@pytest.fixture
def temp_project_dir():
    """创建临时项目目录，测试后自动清理"""
    tmpdir = tempfile.mkdtemp(prefix="opennovel_test_")
    yield tmpdir
    shutil.rmtree(tmpdir, ignore_errors=True)


@pytest.fixture
def mock_model_manager():
    """模拟模型管理器，不实际调用 LLM"""
    manager = MagicMock()
    
    async def mock_call(model_name, prompt, **kwargs):
        return {
            "success": True,
            "response": f"[模拟响应 - 模型: {model_name}]",
            "model": model_name,
            "tokens_used": 100
        }
    
    manager.call_model = mock_call
    manager.role_model_map = {
        "世建": "qwen3-max",
        "情策": "qwen3-max",
        "人设": "qwen3-max",
        "笔墨": "qwen3-max",
        "校审": "qwen3-max",
        "科渊": "deepseek-r1",
        "史料": "deepseek-v3",
    }
    manager.get_available_models = MagicMock(return_value=[
        {"provider": "zhipu", "model": "glm-5", "status": "active"},
        {"provider": "openai", "model": "gpt-4o", "status": "active"},
    ])
    return manager


@pytest.fixture
def mock_memory_manager(temp_project_dir):
    """模拟记忆管理器"""
    from src.core.memory_manager import MemoryManager
    return MemoryManager(temp_project_dir)


@pytest.fixture
def sample_agent_config():
    """示例 Agent 配置"""
    from src.agents.base_agent import AgentConfig
    return AgentConfig(
        role="测试角色",
        name="测试Agent",
        responsibility="测试职责",
        model_name="qwen3-max"
    )


@pytest.fixture
def auth_token():
    """生成测试认证 token"""
    from src.core.auth import register_user, _generate_token, _get_tokens, _get_users
    import secrets
    
    # 注册测试用户
    result = register_user("testuser", "testpass123", "test@example.com")
    if result["success"]:
        return result["token"]
    
    # 如果用户已存在，直接登录
    from src.core.auth import login_user
    result = login_user("testuser", "testpass123")
    return result.get("token", "test-token")


@pytest.fixture
def api_client():
    """创建 FastAPI TestClient"""
    from fastapi.testclient import TestClient
    from src.api.main import app
    return TestClient(app)


@pytest.fixture
def authenticated_headers(auth_token):
    """返回包含认证头的字典"""
    return {"Authorization": f"Bearer {auth_token}"}


@pytest.fixture
def mock_agents(mock_model_manager):
    """模拟所有 Agent"""
    from src.agents.base_agent import AgentResponse
    
    agents = {}
    for role in ["世建", "情策", "人设", "笔墨", "校审", "科渊", "史料"]:
        agent = MagicMock()
        agent.config = MagicMock()
        agent.config.role = role
        agent.process = AsyncMock(return_value=AgentResponse(
            success=True,
            content=f"[{role} 模拟输出]",
            metadata={"model": "qwen3-max"}
        ))
        agents[role] = agent
    
    return agents
