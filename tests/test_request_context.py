# -*- coding: utf-8 -*-
"""Agent 记忆请求绑定与工作流跨请求持久化回归测试。"""
import contextvars
import importlib.util
from collections import OrderedDict
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, relative_path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


base_agent = _load("base_agent_ctx", "src/agents/base_agent.py")
workflow = _load("workflow_ctx", "src/core/workflow_engine.py")
request_cache = _load("request_cache_ctx", "src/core/request_cache.py")


class DummyAgent(base_agent.BaseAgent):
    async def process(self, input_data):
        return None


def test_agent_memory_prefers_request_binding_and_resets():
    config = base_agent.AgentConfig(role="tester", name="tester", responsibility="test")
    agent = DummyAgent(config, tool_registry=object())
    agent._memory_manager = "legacy"

    assert agent.memory_manager == "legacy"
    token = base_agent._request_memory_ctx.set("request-scoped")
    try:
        assert agent.memory_manager == "request-scoped"
    finally:
        base_agent._request_memory_ctx.reset(token)
    assert agent.memory_manager == "legacy"


def test_workflow_phase_persists_across_requests_for_same_project():
    pm = SimpleNamespace(current_project=SimpleNamespace(project_id="project-a"))
    engine = workflow.WorkflowEngine({}, pm)

    engine.current_phase = workflow.Phase.WRITING
    engine.phase_history.append("confirmed")

    # 模拟请求结束：当前项目上下文被清空
    pm.current_project = None
    # 模拟同一项目的新请求
    pm.current_project = SimpleNamespace(project_id="project-a")
    assert engine.current_phase == workflow.Phase.WRITING
    assert engine.phase_history == ["confirmed"]


def test_workflow_state_is_isolated_between_projects():
    pm = SimpleNamespace(current_project=SimpleNamespace(project_id="project-b"))
    engine = workflow.WorkflowEngine({}, pm)
    assert engine.current_phase == workflow.Phase.INIT


def test_request_cache_is_isolated_and_resettable():
    token = request_cache.set_request_cache({})
    try:
        cache = request_cache.get_request_cache()
        cache[("memory", "p1")] = "instance-a"
        assert request_cache.get_request_cache()[("memory", "p1")] == "instance-a"

        # 新请求（全新 Context）里默认是空的，不串台
        fresh = contextvars.Context()
        assert fresh.run(lambda: dict(request_cache.get_request_cache())) == {}
    finally:
        request_cache.reset_request_cache(token)

    inner = request_cache.set_request_cache({("memory", "p2"): "instance-b"})
    try:
        assert request_cache.get_request_cache()[("memory", "p2")] == "instance-b"
    finally:
        request_cache.reset_request_cache(inner)
    assert ("memory", "p2") not in request_cache.get_request_cache()


def test_get_or_create_survives_global_lru_eviction():
    """同一请求内，全局 LRU 淘汰当前 manager 后仍返回同一实例。"""
    global_cache = OrderedDict()
    counter = {"n": 0}

    def factory():
        counter["n"] += 1
        return f"instance-{counter['n']}"

    token = request_cache.set_request_cache({})
    try:
        first = request_cache.get_or_create(
            ("memory", "p1"), global_cache, "p1", factory, max_entries=1
        )
        assert first == "instance-1"

        # 另一个项目把 p1 从全局 LRU 中挤出去
        request_cache.get_or_create(
            ("memory", "p2"), global_cache, "p2", factory, max_entries=1
        )
        assert "p1" not in global_cache

        # 同一请求再次取 p1：必须仍是同一实例，且不新建
        again = request_cache.get_or_create(
            ("memory", "p1"), global_cache, "p1", factory, max_entries=1
        )
        assert again is first
        assert counter["n"] == 2
    finally:
        request_cache.reset_request_cache(token)
