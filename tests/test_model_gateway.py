# -*- coding: utf-8 -*-
"""P0-6 模型网关：记账、额度、按用户查询。"""
import pytest

from src.core import db, model_gateway, usage_scope


def _cleanup():
    model_gateway.init_db()
    db.execute("DELETE FROM model_usage_ledger WHERE substr(user_id,1,6)='gwtest'", commit=True)
    db.execute("DELETE FROM model_limits WHERE substr(scope_id,1,6)='gwtest'", commit=True)


def test_record_and_summary_by_user():
    _cleanup()
    model_gateway.record_call(
        provider="openai", model="gw-model", task_type="write",
        status="success", prompt_tokens=1000, completion_tokens=500,
        cost_usd=0.0123, user_id="gwtest_user", project_id="gwtest_proj")
    summary = model_gateway.usage_summary(user_id="gwtest_user")
    assert summary["calls"] == 1
    assert summary["success_calls"] == 1
    assert summary["total_tokens"] == 1500
    assert summary["total_cost_usd"] == pytest.approx(0.0123)
    assert summary["by_model"][0]["model"] == "gw-model"
    assert summary["recent"][0]["project_id"] == "gwtest_proj"


def test_context_is_used_for_attribution():
    _cleanup()
    with usage_scope.scope("gwtest_ctx_user", "gwtest_ctx_proj"):
        model_gateway.record_call(
            provider="openai", model="ctx-model", task_type="chat", status="success",
            prompt_tokens=10, completion_tokens=10)
    summary = model_gateway.usage_summary(project_id="gwtest_ctx_proj")
    assert summary["calls"] == 1
    assert summary["recent"][0]["model"] == "ctx-model"


def test_daily_quota_blocks_and_message_is_explicit():
    _cleanup()
    model_gateway.set_limits("user", "gwtest_quota", daily_calls=1)
    model_gateway.record_call(
        provider="openai", model="q", task_type="t", status="success",
        user_id="gwtest_quota", cost_usd=0.0)
    with pytest.raises(model_gateway.QuotaExceeded) as exc:
        model_gateway.check_quota(user_id="gwtest_quota")
    assert "每日调用次数已用尽" in str(exc.value)
    assert "1/1" in str(exc.value)


def test_budget_quota_blocks():
    _cleanup()
    model_gateway.set_limits("user", "gwtest_budget", monthly_budget_usd=0.01)
    model_gateway.record_call(
        provider="openai", model="b", task_type="t", status="success",
        user_id="gwtest_budget", cost_usd=0.02)
    with pytest.raises(model_gateway.QuotaExceeded) as exc:
        model_gateway.check_quota(user_id="gwtest_budget")
    assert "月度预算已用尽" in str(exc.value)


def test_estimate_cost_uses_config_pricing():
    cost = model_gateway.estimate_cost(
        1_000_000, 1_000_000, input_per_1m=3.0, output_per_1m=6.0)
    assert cost == pytest.approx(9.0)


def test_disabled_limit_is_not_enforced():
    _cleanup()
    model_gateway.set_limits("user", "gwtest_disabled", daily_calls=1, enabled=False)
    model_gateway.record_call(
        provider="openai", model="d", task_type="t", status="success",
        user_id="gwtest_disabled", cost_usd=0.0)
    model_gateway.check_quota(user_id="gwtest_disabled")  # 不抛


@pytest.mark.asyncio
async def test_router_returns_explicit_quota_error():
    _cleanup()
    from src.core.model_router import ModelRouter
    router = ModelRouter(config_path=str(__import__("pathlib").Path("/nonexistent.json")))
    model_gateway.set_limits("user", "gwtest_router_q", daily_calls=1)
    model_gateway.record_call(provider="openai", model="x", task_type="t",
                              status="success", user_id="gwtest_router_q")
    with usage_scope.scope("gwtest_router_q"):
        result = await router.call("hi")
    assert result.success is False
    assert result.error_code == "quota_exceeded"
    assert "每日调用次数已用尽" in result.error


@pytest.mark.asyncio
async def test_router_records_fallback_attempts():
    _cleanup()
    from src.core.model_router import ModelInfo, ModelRouter
    router = ModelRouter(config_path=str(__import__("pathlib").Path("/nonexistent.json")))
    router.models["gwtest_m1"] = ModelInfo(
        name="gwtest_m1", provider="openai", api_key="k", base_url="http://x",
        cost_tier=5)
    router.models["gwtest_m2"] = ModelInfo(
        name="gwtest_m2", provider="openai", api_key="k", base_url="http://x",
        cost_tier=5)
    router.max_fallback_attempts = 2
    names = iter(["gwtest_m1", "gwtest_m2"])
    router.select_model = lambda **kwargs: next(names)

    async def fake_call(model_name, prompt, max_tokens, messages=None, **kwargs):
        if model_name == "gwtest_m1":
            return {"success": False, "error": "HTTP 429 rate limit"}
        return {"success": True, "content": "ok", "prompt_tokens": 100,
                "completion_tokens": 50}

    router._call_model = fake_call
    with usage_scope.scope("gwtest_fallback_user", "gwtest_fallback_proj"):
        result = await router.call("hi")
    assert result.success and result.model_used == "gwtest_m2"
    summary = model_gateway.usage_summary(user_id="gwtest_fallback_user")
    assert summary["calls"] == 4
    assert summary["success_calls"] == 1
    statuses = [r["status"] for r in summary["recent"]]
    assert statuses.count("rate_limited") == 3
    assert any(r["fallback"] and r["model"] == "gwtest_m2" for r in summary["recent"])


@pytest.mark.asyncio
async def test_stream_records_usage_and_quota_blocks():
    _cleanup()
    from src.core.model_router import ModelInfo, ModelRouter
    router = ModelRouter(config_path=str(__import__("pathlib").Path("/nonexistent.json")))
    router.models["gwtest_stream"] = ModelInfo(
        name="gwtest_stream", provider="openai", api_key="k", base_url="http://x",
        cost_tier=5)
    router.select_model = lambda **kwargs: "gwtest_stream"

    async def fake_stream(model_name, prompt, max_tokens, messages=None, **kwargs):
        yield {"type": "delta", "content": "你好"}
        yield {"type": "delta", "content": "世界"}

    router._call_model_stream = fake_stream
    with usage_scope.scope("gwtest_stream_user", "gwtest_stream_proj"):
        events = [e async for e in router.call_stream("hi")]
    assert any(e.get("type") == "done" for e in events)
    summary = model_gateway.usage_summary(user_id="gwtest_stream_user")
    assert summary["calls"] == 1
    assert summary["success_calls"] == 1
    assert summary["total_tokens"] > 0

    model_gateway.set_limits("user", "gwtest_stream_q", daily_calls=1)
    model_gateway.record_call(provider="openai", model="x", task_type="t",
                              status="success", user_id="gwtest_stream_q")
    with usage_scope.scope("gwtest_stream_q"):
        events = [e async for e in router.call_stream("hi")]
    assert events[0]["type"] == "error"
    assert events[0]["error_code"] == "quota_exceeded"


def test_usage_api_and_admin_guard(api_client, authenticated_headers):
    r = api_client.get("/model-gateway/usage", headers=authenticated_headers)
    assert r.status_code == 200
    assert "total_cost_usd" in r.json()
    r = api_client.get("/model-gateway/limits", headers=authenticated_headers)
    assert r.status_code == 200
    # 普通用户不能查别人的用量，也不能自行改额度
    r = api_client.get("/model-gateway/usage?user_id=someone-else",
                       headers=authenticated_headers)
    assert r.status_code == 403
    r = api_client.put("/model-gateway/limits", headers=authenticated_headers,
                       json={"scope": "user", "scope_id": "me", "daily_calls": 999})
    assert r.status_code == 403


def test_admin_can_set_limits_and_query_others(api_client):
    from src.core.auth import register_user, login_user
    register_user("gwtest_admin", "GwTest2026!", "gwtest_admin@example.com")
    db.execute("UPDATE users SET role='admin' WHERE username='gwtest_admin'", commit=True)
    token = login_user("gwtest_admin", "GwTest2026!")["token"]
    headers = {"Authorization": f"Bearer {token}"}
    r = api_client.put("/model-gateway/limits", headers=headers,
                       json={"scope": "user", "scope_id": "gwtest_admin_target",
                             "daily_calls": 5})
    assert r.status_code == 200
    assert r.json()["daily_calls"] == 5
    r = api_client.get("/model-gateway/limits?user_id=gwtest_admin_target", headers=headers)
    assert r.status_code == 200
    r = api_client.get("/model-gateway/usage?user_id=gwtest_admin_target", headers=headers)
    assert r.status_code == 200
