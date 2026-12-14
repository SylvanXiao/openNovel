# -*- coding: utf-8 -*-
"""进程内端到端冒烟测试（默认 CI 必跑）。

与 tests/test_api.py / test_new_apis.py 的区别：
- 那些是「外部实时脚本」，要求先手动启动后端并准备账号，已被标记 live；
- 本文件用 TestClient 直接驱动 FastAPI app，覆盖 注册 → 项目 → 章节 → 导出
  主链路，不依赖外部服务，也不会让 CI 因为「后端没启动」而全是 skip。
"""
import uuid

import pytest


@pytest.fixture
def smoke_headers(api_client):
    """注册一个一次性用户，返回 Authorization 头。"""
    username = f"smoke_{uuid.uuid4().hex[:12]}"
    response = api_client.post("/auth/register", json={
        "username": username,
        "password": "SmokeTest123!",
        "email": f"{username}@example.com",
    })
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["success"] is True
    assert payload["token"]
    return {"Authorization": f"Bearer {payload['token']}"}


def test_health_metrics_and_auth_guard(api_client):
    health = api_client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"
    assert health.json()["agents_loaded"] == 7
    # X-Trace-Id 由最外层中间件提供，连公开端点也有
    assert health.headers["X-Trace-Id"]

    metrics = api_client.get("/metrics")
    assert metrics.status_code == 200
    assert "opennovel_up 1" in metrics.text

    assert api_client.get("/projects").status_code == 401


def test_register_project_chapters_export_chain(api_client, smoke_headers, monkeypatch):
    # 创建项目会排队生成初始内容；冒烟测试不验证 AI 产物，避免真实模型调用
    async def _no_initial_content(*_args, **_kwargs):
        return None

    monkeypatch.setattr(
        "src.api.routers.projects.generate_initial_content", _no_initial_content
    )

    created = api_client.post("/projects", headers=smoke_headers, json={
        "name": "冒烟测试作品",
        "genre": "科幻",
        "style": "硬核",
        "target_words": 100000,
        "chapter_words": 2000,
        "project_idea": "CI 端到端冒烟",
    })
    assert created.status_code == 200, created.text
    project_id = created.json()["project"]["project_id"]
    assert project_id

    listed = api_client.get("/projects", headers=smoke_headers)
    assert listed.status_code == 200, listed.text
    assert any(p["project_id"] == project_id for p in listed.json()["projects"])

    detail = api_client.get(f"/projects/{project_id}", headers=smoke_headers)
    assert detail.status_code == 200, detail.text

    # /logs 必须是 tracking.py 的实现（含 statistics），不是被移除的 extras 版本
    logs = api_client.get(f"/projects/{project_id}/logs", headers=smoke_headers)
    assert logs.status_code == 200, logs.text
    assert "logs" in logs.json() and "statistics" in logs.json()

    chapters = api_client.get(f"/projects/{project_id}/chapters", headers=smoke_headers)
    assert chapters.status_code == 200, chapters.text
    # 该路径实际命中 writing.py 的实现（chapter_editor.py 同名路由被遮蔽）
    assert chapters.json()["success"] is True
    assert chapters.json()["chapters"] == []

    exported = api_client.post(
        f"/projects/{project_id}/export",
        headers=smoke_headers,
        json={"format": "markdown"},
    )
    assert exported.status_code == 200, exported.text
    assert exported.json()["success"] is True


def test_user_can_list_models_without_credentials(api_client, smoke_headers):
    response = api_client.get("/models/available", headers=smoke_headers)
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["success"] is True
    assert "available_models" in payload
    # 普通用户端点不得泄漏凭证字段
    assert "api_key" not in response.text.lower()
