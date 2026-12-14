# -*- coding: utf-8 -*-
"""Agent 记忆请求绑定与工作流跨请求持久化回归测试。"""
import contextvars
import importlib.util
import tempfile
from collections import OrderedDict
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def _isolated_workflow_state():
    """每个 workflow 用例独立磁盘目录 + 清空热缓存，避免用例间文件污染。"""
    old_root = workflow._state_root
    tmp = tempfile.mkdtemp()
    workflow._state_root = tmp
    workflow._workflow_states.clear()
    try:
        yield
    finally:
        workflow._state_root = old_root
        workflow._workflow_states.clear()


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
    with _isolated_workflow_state():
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
    with _isolated_workflow_state():
        pm = SimpleNamespace(current_project=SimpleNamespace(project_id="project-b"))
        engine = workflow.WorkflowEngine({}, pm)
        assert engine.current_phase == workflow.Phase.INIT


def test_workflow_state_survives_restart():
    """P0 回归：服务重启（清空内存 LRU）后状态从磁盘恢复。"""
    import os

    with _isolated_workflow_state():
        pm = SimpleNamespace(current_project=SimpleNamespace(project_id="restart-proj"))
        engine = workflow.WorkflowEngine({}, pm)
        engine.current_phase = workflow.Phase.WRITING
        engine.phase_history.append("confirmed")
        engine.user_confirmations["world"] = True

        state_file = engine._state_file(engine._state_key())
        assert os.path.exists(state_file), "状态文件未落盘"

        # 模拟进程重启：清空热缓存，新引擎实例重新加载
        workflow._workflow_states.clear()
        engine2 = workflow.WorkflowEngine({}, pm)
        assert engine2.current_phase == workflow.Phase.WRITING
        assert list(engine2.phase_history) == ["confirmed"]
        assert dict(engine2.user_confirmations) == {"world": True}


def test_persist_never_breaks_business_on_unserializable_content():
    """P0 回归：脏数据落盘失败必须静默降级，绝不冒泡到创作主流程。"""
    import json

    with _isolated_workflow_state():
        pm = SimpleNamespace(current_project=SimpleNamespace(project_id="dirty-data"))
        engine = workflow.WorkflowEngine({}, pm)
        engine.current_phase = workflow.Phase.WRITING

        class Weird:
            pass

        # 自定义对象无法被 json 序列化；append 走 _flush → _persist_state
        dirty = workflow.PhaseResult(
            phase=workflow.Phase.WRITING,
            success=True,
            content={"leader_output": Weird()},
            timestamp="t",
        )
        engine.phase_history.append(dirty)  # 不应抛异常

        # 内存热缓存仍是权威：阶段与历史都在
        assert engine.current_phase == workflow.Phase.WRITING
        assert len(engine.phase_history) == 1

        # 落盘文件必须 survived 且本身可被 json 解析（脏值降级为字符串）
        state_file = engine._state_file(engine._state_key())
        with open(state_file, encoding="utf-8") as f:
            payload = json.load(f)
        assert payload["current_phase"] == "writing"
        assert len(payload["phase_history"]) == 1
        json.dumps(payload)  # 整份 payload 必须可序列化


def test_corrupt_state_fields_never_crash_and_self_heal():
    """三轮自审 P0 回归：磁盘状态文件字段类型损坏时不得击穿业务，且能自愈。"""
    import json
    import os

    base = {
        "current_phase": "init",
        "phase_history": [],
        "phase_locked": False,
        "user_confirmations": {},
    }
    # fuzz 出的全部击穿值 + 正常值，覆盖两个可变字段
    bad_values = [None, 123, "str", [], {}, [None], {"a": None}, [[1, 2]], True]
    with _isolated_workflow_state():
        pm = SimpleNamespace(current_project=SimpleNamespace(project_id="corrupt-fuzz"))
        probe = workflow.WorkflowEngine({}, pm)
        state_file = probe._state_file(probe._state_key())

        for field in ("phase_history", "user_confirmations"):
            for value in bad_values:
                payload = dict(base)
                payload[field] = value
                with open(state_file, "w", encoding="utf-8") as f:
                    json.dump(payload, f)

                workflow._workflow_states.clear()
                try:
                    engine = workflow.WorkflowEngine({}, pm)
                    # 三个典型业务操作都必须照常工作
                    engine.current_phase = workflow.Phase.WRITING
                    engine.phase_history.append("ok")
                    engine.user_confirmations["k"] = True
                except Exception as ex:
                    raise AssertionError(
                        f"{field}={value!r} 击穿业务: {type(ex).__name__}: {ex}"
                    )
                assert engine.current_phase == workflow.Phase.WRITING
                # 自愈：磁盘文件被重写为合法结构
                with open(state_file, encoding="utf-8") as f:
                    healed = json.load(f)
                assert isinstance(healed["phase_history"], list)
                assert isinstance(healed["user_confirmations"], dict)


def test_deeply_nested_content_never_crashes():
    """三轮自审 P1 回归：深层嵌套 content 不得触发 RecursionError 击穿业务。"""
    import json

    with _isolated_workflow_state():
        pm = SimpleNamespace(current_project=SimpleNamespace(project_id="deepnest"))
        engine = workflow.WorkflowEngine({}, pm)

        deep = {}
        cursor = deep
        for _ in range(3000):
            cursor["x"] = {}
            cursor = cursor["x"]

        result = workflow.PhaseResult(
            phase=workflow.Phase.WRITING,
            success=True,
            content=deep,
            timestamp="t",
        )
        engine.phase_history.append(result)  # 不应抛异常
        assert len(engine.phase_history) == 1

        state_file = engine._state_file(engine._state_key())
        with open(state_file, encoding="utf-8") as f:
            payload = json.load(f)
        json.dumps(payload)  # 整份 payload 必须可序列化（脏值已降级）
        assert len(payload["phase_history"]) == 1


def test_state_file_names_are_unique_for_colliding_keys():
    """三轮自审 P2 回归：过滤后同名的 key 不得碰撞到同一状态文件。"""
    keys = ["project:a/b", "project:a?b", "project:a*b", "project:a|b"]
    paths = [workflow.WorkflowEngine._state_file(k) for k in keys]
    assert len(set(paths)) == len(keys), "不同 key 碰撞到同一状态文件"


def test_memory_manager_token_reset_restores_previous_binding():
    """P1 回归：请求内二次 set 后，reset 仍恢复到绑定前的值。"""
    token = base_agent.set_request_memory_manager("request-a")
    try:
        assert base_agent._request_memory_ctx.get() == "request-a"
        base_agent.set_request_memory_manager("request-b")  # getter 二次绑定
        assert base_agent._request_memory_ctx.get() == "request-b"
    finally:
        base_agent.reset_request_memory_manager(token)
    assert base_agent._request_memory_ctx.get() is None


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
