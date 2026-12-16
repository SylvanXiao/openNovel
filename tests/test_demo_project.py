# -*- coding: utf-8 -*-
"""一键载入示例项目（零门槛体验入口）测试。

使用独立唯一用户 + 独立 projects 目录，避免与其他测试的共享 testuser / 项目目录互相污染。
"""
import json
import os
import secrets
import shutil
import tempfile

import pytest
from fastapi.testclient import TestClient

from src.api.main import app


@pytest.fixture
def demo_env(monkeypatch):
    """唯一测试用户隔离：每次注册全新用户，天然没有旧 demo 项目。

    不改动 OPENNOVEL_PROJECTS_DIR 等环境变量——那会连带改变 auth 的 token 库路径，
    导致跨请求的 token 校验失效。
    """
    import src.core.auth as auth_mod
    from src.core.auth import register_user
    from src.api.deps import project_manager
    monkeypatch.setattr(auth_mod, "REGISTRATION_MODE", "open")
    username = f"demo_{secrets.token_hex(4)}"
    result = register_user(username, "pass12345", f"{username}@example.com")
    assert result.get("success"), f"测试用户注册失败: {result}"
    headers = {"Authorization": f"Bearer {result['token']}"}

    created = []
    # 不用 with：避免 app 单例的 lifespan 在多个测试间反复 startup/shutdown 污染状态
    c = TestClient(app)
    yield c, headers, project_manager, created

    # 清理本测试创建的项目目录
    for pid in created:
        shutil.rmtree(os.path.join(project_manager.projects_root, pid), ignore_errors=True)


def test_load_demo_project_creates_full_content(demo_env):
    """载入后项目带完整章节/设定文件，且标记正确。"""
    client, headers, pm, created = demo_env
    resp = client.post("/projects/demo/load", headers=headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["success"] is True
    assert data.get("reused") is False
    assert data["files"] >= 10

    pid = data["project"]["project_id"]
    created.append(pid)
    pdir = os.path.join(pm.projects_root, pid)

    with open(os.path.join(pdir, "project.json"), encoding="utf-8") as f:
        meta = json.load(f)
    assert meta.get("is_demo") is True

    assert os.path.exists(os.path.join(pdir, "idea.txt"))
    assert os.path.exists(os.path.join(pdir, "设定库", "世界观.md"))
    assert os.path.exists(os.path.join(pdir, "设定库", "伏笔追踪.md"))
    chapter = os.path.join(pdir, "章节", "卷1", "第001章.md")
    assert os.path.exists(chapter), "示例章节必须能被卷号正则识别"
    assert "沈砚" in open(chapter, encoding="utf-8").read()


def test_load_demo_project_is_idempotent(demo_env):
    """同一用户重复调用复用已有示例项目，不重复创建。"""
    client, headers, _, created = demo_env
    first = client.post("/projects/demo/load", headers=headers).json()
    created.append(first["project"]["project_id"])
    second = client.post("/projects/demo/load", headers=headers).json()
    assert second["reused"] is True
    assert second["project"]["project_id"] == first["project"]["project_id"]


def test_demo_project_visible_in_project_list(demo_env):
    """载入后示例项目出现在用户项目列表中。"""
    client, headers, _, created = demo_env
    loaded = client.post("/projects/demo/load", headers=headers).json()
    pid = loaded["project"]["project_id"]
    created.append(pid)
    listing = client.get("/projects", headers=headers).json()
    ids = {p["project_id"] for p in listing["projects"]}
    assert pid in ids
    demo = next(p for p in listing["projects"] if p["project_id"] == pid)
    assert (demo.get("actual_words") or 0) > 0, "示例项目应有真实章节字数"
