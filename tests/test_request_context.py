# -*- coding: utf-8 -*-
"""Agent 记忆与工作流阶段的请求级隔离回归测试。"""
import asyncio
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, relative_path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


base_agent = _load("base_agent_ctx", "src/agents/base_agent.py")
workflow = _load("workflow_ctx", "src/core/workflow_engine.py")


class DummyAgent(base_agent.BaseAgent):
    async def process(self, input_data):
        return None


def test_agent_memory_prefers_request_binding():
    config = base_agent.AgentConfig(role="tester", name="tester", responsibility="test")
    agent = DummyAgent(config, tool_registry=object())
    agent._memory_manager = "legacy"

    assert agent.memory_manager == "legacy"
    base_agent.set_request_memory_manager("request-scoped")
    assert agent.memory_manager == "request-scoped"


def test_workflow_phase_is_not_shared_between_tasks():
    engine = workflow.WorkflowEngine({}, None)

    async def set_phase(phase):
        engine.current_phase = phase
        await asyncio.sleep(0)
        return engine.current_phase

    async def runner():
        return await asyncio.gather(
            set_phase(workflow.Phase.WRITING),
            set_phase(workflow.Phase.REVIEW),
        )

    result = asyncio.run(runner())
    assert result == [workflow.Phase.WRITING, workflow.Phase.REVIEW]
