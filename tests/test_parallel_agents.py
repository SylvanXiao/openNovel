# -*- coding: utf-8 -*-
"""并行 Agent 调用测试 —— 验证 delegate_parallel 真正并发，总耗时≈最慢的那个"""
import asyncio
import time

import pytest

from src.agents.agent_registry import AgentRegistry, DelegationResult
from src.agents.base_agent import AgentResponse


class FakeAgent:
    """模拟一个带固定延迟的 Agent"""

    def __init__(self, role: str, delay: float, content: str = "ok", fail: bool = False):
        self.role = role
        self.delay = delay
        self.content = content
        self.fail = fail
        self.received_task = None
        self.started_at = None
        self.finished_at = None

    async def process(self, task):
        self.received_task = task
        self.started_at = time.monotonic()
        await asyncio.sleep(self.delay)
        self.finished_at = time.monotonic()
        if self.fail:
            return AgentResponse(success=False, content="", error="boom")
        return AgentResponse(success=True, content=self.content)


@pytest.mark.asyncio
async def test_delegate_parallel_runs_concurrently():
    """3 个 Agent 各 sleep 不同时间，总耗时应≈最慢的 0.3s 而非 0.6s 之和"""
    registry = AgentRegistry()
    a = FakeAgent("a", 0.1, "A")
    b = FakeAgent("b", 0.3, "B")
    c = FakeAgent("c", 0.2, "C")
    registry.register("a", a)
    registry.register("b", b)
    registry.register("c", c)

    start = time.monotonic()
    results = await registry.delegate_parallel(["a", "b", "c"], {"task": "x"})
    elapsed = time.monotonic() - start

    assert set(results.keys()) == {"a", "b", "c"}
    assert results["a"].success and results["a"].response.content == "A"
    assert results["b"].success and results["b"].response.content == "B"
    assert results["c"].success and results["c"].response.content == "C"

    # 串行会是 0.1+0.3+0.2=0.6s；并行应接近 max=0.3s，留 0.15s 缓冲
    assert elapsed < 0.45, f"expected ~0.3s, got {elapsed:.3f}s (not parallel?)"

    # 验证三个 Agent 的执行时间窗口有重叠（真并发）
    assert min(a.finished_at, b.finished_at, c.finished_at) > max(
        a.started_at, b.started_at, c.started_at
    ) - 0.01


@pytest.mark.asyncio
async def test_delegate_parallel_individual_failure_isolated():
    """单个 Agent 抛异常不影响其他 Agent 的结果"""
    registry = AgentRegistry()
    ok = FakeAgent("ok", 0.05, "good")
    bad = FakeAgent("bad", 0.05, fail=True)
    registry.register("ok", ok)
    registry.register("bad", bad)

    results = await registry.delegate_parallel(["ok", "bad", "missing"], {"task": "x"})

    assert "missing" not in results  # 未注册的忽略
    assert results["ok"].success and results["ok"].response.content == "good"
    assert not results["bad"].success
    assert "boom" in results["bad"].error


@pytest.mark.asyncio
async def test_delegate_parallel_empty_returns_empty():
    registry = AgentRegistry()
    results = await registry.delegate_parallel(["nonexistent"], {"task": "x"})
    assert results == {}


@pytest.mark.asyncio
async def test_parallel_consensus_threshold():
    """parallel_consensus 正确计算共识率"""
    from src.agents.agent_registry import AgentCollaboration

    registry = AgentRegistry()
    registry.register("a", FakeAgent("a", 0.05, "yes"))
    registry.register("b", FakeAgent("b", 0.05, "yes"))
    registry.register("c", FakeAgent("c", 0.05, fail=True))

    collab = AgentCollaboration(registry)
    out = await collab.parallel_consensus(["a", "b", "c"], {"task": "x"}, consensus_threshold=0.6)

    # 2/3 = 0.667 >= 0.6
    assert out["consensus"] is True
    assert out["successful_count"] == 2
    assert out["total_count"] == 3
