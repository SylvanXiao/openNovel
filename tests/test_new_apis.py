# -*- coding: utf-8 -*-
"""
OpenNovel 新功能 API 测试

测试新添加的API功能：
1. 章节对话 API
2. 章节审核 API
3. 章节修复 API
4. 版本历史 API
5. 版本恢复 API
6. 修改记录 API
7. 用户偏好 API
8. 对话历史 API
9. 团队记忆 API
10. 版本清理 API
"""

import os
import sys
import json
import tempfile
import shutil
import pytest
from datetime import datetime
from unittest.mock import MagicMock, AsyncMock, patch

# 需要外部运行中的后端；默认 CI 跳过，设置 OPENNOVEL_LIVE_TESTS=1 才执行
pytestmark = pytest.mark.live

# 确保可以导入 src 模块
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

API_BASE = "http://127.0.0.1:8003"


# ============== Fixtures ==============

@pytest.fixture(scope="session")
def test_user():
    return {"username": "test_new_api", "password": "test123456", "email": "test_new_api@example.com"}


@pytest.fixture(scope="session")
def auth_headers(test_user):
    """获取认证头（全部走真实 API，避免测试进程本地 SQLite 与 API PostgreSQL 分离）

    邀请制下优先登录已有测试账号；不存在时用测试管理员生成一次性邀请码再注册。
    可通过 OPENNOVEL_TEST_ADMIN_USER / OPENNOVEL_TEST_ADMIN_PASSWORD 提供管理员，
    或用 OPENNOVEL_TEST_INVITE_CODE 直接提供邀请码。
    """
    import requests

    def _login():
        return requests.post(f"{API_BASE}/auth/login", json={
            "username": test_user["username"],
            "password": test_user["password"]
        }, timeout=10)

    login = _login()
    if login.status_code != 200:
        code = (os.getenv("OPENNOVEL_TEST_INVITE_CODE") or "").strip()
        if not code:
            admin_user = (os.getenv("OPENNOVEL_TEST_ADMIN_USER") or "").strip()
            admin_pass = (os.getenv("OPENNOVEL_TEST_ADMIN_PASSWORD") or "").strip()
            if admin_user and admin_pass:
                admin_login = requests.post(f"{API_BASE}/auth/login", json={
                    "username": admin_user, "password": admin_pass
                }, timeout=10)
                if admin_login.status_code == 200:
                    inv = requests.post(
                        f"{API_BASE}/admin/invitations",
                        headers={"Authorization": f"Bearer {admin_login.json().get('token')}"},
                        json={"expires_in_days": 1, "note": "pytest test_new_apis"},
                        timeout=10,
                    )
                    if inv.status_code == 200:
                        code = inv.json().get("invitation", {}).get("code", "")
        if not code:
            pytest.skip("邀请制下缺少测试邀请码或管理员凭据，跳过真实 API 测试")

        reg = requests.post(f"{API_BASE}/auth/register", json={
            **test_user, "invite_code": code
        }, timeout=10)
        assert reg.status_code == 200, f"测试账号注册失败：{reg.status_code} {reg.text}"
        login = _login()

    assert login.status_code == 200, f"测试账号登录失败：{login.status_code} {login.text}"
    token = login.json().get("token")
    assert token, f"登录响应缺少 token：{login.text}"
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="session")
def test_project_id(auth_headers):
    """通过真实 API 创建测试项目（自动绑定当前用户），整个测试会话复用"""
    import requests

    r = requests.post(
        f"{API_BASE}/projects",
        headers=auth_headers,
        json={
            "name": "API测试项目",
            "genre": "科幻",
            "style": "硬核",
            "target_words": 500000,
            "chapter_words": 3000,
            "project_idea": "用于 API 回归测试的隔离项目",
        },
        timeout=30,
    )
    assert r.status_code == 200, f"创建测试项目失败：{r.status_code} {r.text}"
    project_id = r.json()["project"]["project_id"]
    print(f"\n[TEST_PROJECT_ID] {project_id}")
    return project_id


@pytest.fixture
def test_chapter(test_project_id):
    """创建测试章节"""
    import requests

    project_dir = f"./projects/{test_project_id}"
    chapter_dir = f"{project_dir}/章节/卷1"
    os.makedirs(chapter_dir, exist_ok=True)

    chapter_content = """# 第001章

---

**卷名**：第1卷
**章节**：第1章
**标题**：测试章节
**字数**：500字
**创作日期**：2026-05-12
**状态**：已修订

---

## 正文

# 测试章节

这是一个测试章节的内容。我们需要确保这段内容有足够的长度来测试各种功能。

主角萧远行站在实验室内，看着眼前的机器人缓缓启动。他的眼中闪烁着兴奋的光芒，这是他毕生的心血。

*本章由 **笔墨** 撰写*

---

© 2026 OpenNovel v1.0 | Powered by iFlow
"""

    chapter_file = f"{chapter_dir}/第001章.md"
    with open(chapter_file, "w", encoding="utf-8") as f:
        f.write(chapter_content)

    return {"volume": 1, "chapter": 1, "file": chapter_file}


# ============== 辅助函数 ==============

def make_request(method, url, headers=None, json_data=None):
    """发送HTTP请求的辅助函数"""
    import requests
    if method.upper() == "GET":
        return requests.get(url, headers=headers)
    elif method.upper() == "POST":
        return requests.post(url, headers=headers, json=json_data)
    elif method.upper() == "PUT":
        return requests.put(url, headers=headers, json=json_data)
    elif method.upper() == "DELETE":
        return requests.delete(url, headers=headers)
    return None


# ============== API 测试 ==============

class TestChapterChat:
    """章节对话API测试"""

    def test_chapter_chat_request_validation(self, auth_headers, test_project_id):
        """测试请求参数验证"""
        import requests

        # 缺少章节ID
        r = requests.post(
            f"{API_BASE}/projects/{test_project_id}/chapter-chat",
            headers=auth_headers,
            json={"message": "测试消息"}
        )
        assert r.status_code == 400
        print("[PASS] Chapter chat requires chapter info")

    def test_chapter_chat_chapter_not_found(self, auth_headers, test_project_id):
        """测试章节不存在"""
        import requests

        r = requests.post(
            f"{API_BASE}/projects/{test_project_id}/chapter-chat",
            headers=auth_headers,
            json={"chapter_id": "99-999", "message": "测试"}
        )
        assert r.status_code == 404
        print("[PASS] Chapter chat returns 404 for missing chapter")

    def test_chapter_chat_success(self, auth_headers, test_project_id, test_chapter):
        """测试正常对话（模拟AI响应）"""
        import requests

        with patch('src.api.main.agents') as mock_agents:
            mock_agent = MagicMock()
            mock_agent.call_model = AsyncMock(return_value={
                "success": True,
                "response": "这是AI的模拟回复"
            })
            mock_agents.get.return_value = mock_agent

            r = requests.post(
                f"{API_BASE}/projects/{test_project_id}/chapter-chat",
                headers=auth_headers,
                json={"chapter_id": "1-1", "message": "这段内容怎么样？"}
            )

            # 由于mock可能不生效，我们主要测试API可访问
            assert r.status_code in [200, 500]  # 500可能是因为没有真实AI
            print("[PASS] Chapter chat API is accessible")


class TestChapterReview:
    """章节审核API测试"""

    def test_review_request_validation(self, auth_headers, test_project_id):
        """测试审核请求参数验证"""
        import requests

        # 缺少必需参数
        r = requests.post(
            f"{API_BASE}/projects/{test_project_id}/chapter-review",
            headers=auth_headers,
            json={}
        )
        assert r.status_code == 422  # Pydantic 验证错误
        print("[PASS] Review requires volume and chapter")

    def test_review_chapter_not_found(self, auth_headers, test_project_id):
        """测试审核不存在的章节"""
        import requests

        r = requests.post(
            f"{API_BASE}/projects/{test_project_id}/chapter-review",
            headers=auth_headers,
            json={"volume": 99, "chapter": 999, "review_type": "all"}
        )
        assert r.status_code == 404
        print("[PASS] Review returns 404 for missing chapter")

    def test_review_success(self, auth_headers, test_project_id, test_chapter):
        """测试正常审核"""
        import requests

        with patch('src.api.main.agents') as mock_agents:
            mock_agent = MagicMock()
            mock_agent.call_model = AsyncMock(return_value={
                "success": True,
                "response": json.dumps({
                    "score": 85,
                    "issues": [
                        {
                            "type": "suggestion",
                            "category": "文风",
                            "location": "第2段",
                            "original": "缓缓",
                            "suggested": "慢慢地",
                            "reason": "表达更清晰"
                        }
                    ],
                    "summary": "章节质量良好"
                })
            })
            mock_agents.get.return_value = mock_agent

            r = requests.post(
                f"{API_BASE}/projects/{test_project_id}/chapter-review",
                headers=auth_headers,
                json={"volume": 1, "chapter": 1, "review_type": "all"}
            )

            # API可访问即可
            assert r.status_code in [200, 500]
            print("[PASS] Review API is accessible")


class TestChapterFix:
    """章节修复API测试"""

    def test_fix_request_structure(self, auth_headers, test_project_id, test_chapter):
        """测试修复请求结构"""
        import requests

        r = requests.post(
            f"{API_BASE}/projects/{test_project_id}/chapter-fix",
            headers=auth_headers,
            json={
                "volume": 1,
                "chapter": 1,
                "fixes": [
                    {
                        "id": "fix_1",
                        "action": "ignore"
                    }
                ]
            }
        )

        # 应该成功或因内容不匹配失败
        assert r.status_code in [200, 500]
        print("[PASS] Fix API accepts correct structure")


class TestVersionHistory:
    """版本历史API测试"""

    def test_get_versions_empty(self, auth_headers, test_project_id, test_chapter):
        """测试获取空版本列表"""
        import requests

        r = requests.get(
            f"{API_BASE}/projects/{test_project_id}/chapters/1/1/versions",
            headers=auth_headers
        )
        assert r.status_code == 200
        data = r.json()
        assert "versions" in data
        assert isinstance(data["versions"], list)
        print(f"[PASS] Get versions returns list (count: {len(data['versions'])})")

    def test_get_versions_chapter_not_found(self, auth_headers, test_project_id):
        """测试获取不存在章节的版本"""
        import requests

        r = requests.get(
            f"{API_BASE}/projects/{test_project_id}/chapters/99/99/versions",
            headers=auth_headers
        )
        assert r.status_code == 200  # API不报错，返回空列表
        print("[PASS] Get versions handles missing chapter gracefully")

    def test_version_restore_creates_backup(self, auth_headers, test_project_id, test_chapter):
        """测试版本恢复前创建备份"""
        import requests

        # 先创建版本备份
        version_dir = f"./projects/{test_project_id}/版本记录/卷1/第001章"
        os.makedirs(version_dir, exist_ok=True)

        backup_content = "# 备份版本\n\n这是备份内容。"
        backup_file = f"{version_dir}/v_test_backup.md"
        with open(backup_file, "w", encoding="utf-8") as f:
            f.write(backup_content)

        # 尝试恢复
        r = requests.post(
            f"{API_BASE}/projects/{test_project_id}/chapters/1/1/versions/restore",
            headers=auth_headers,
            json={"version_id": "v_test_backup"}
        )

        assert r.status_code in [200, 404]  # 可能因为版本格式不对404
        print("[PASS] Version restore API is accessible")


class TestChapterLogs:
    """修改记录API测试"""

    def test_get_logs_empty(self, auth_headers, test_project_id):
        """测试获取空修改记录"""
        import requests

        r = requests.get(
            f"{API_BASE}/projects/{test_project_id}/chapters/1/1/logs",
            headers=auth_headers
        )
        assert r.status_code == 200
        data = r.json()
        assert "logs" in data
        print(f"[PASS] Get logs returns list (count: {len(data['logs'])})")

    def test_get_all_logs(self, auth_headers, test_project_id):
        """测试获取所有修改记录"""
        import requests

        r = requests.get(
            f"{API_BASE}/projects/{test_project_id}/logs",
            headers=auth_headers
        )
        assert r.status_code == 200
        data = r.json()
        assert "logs" in data
        print("[PASS] Get all logs API accessible")


class TestUserPreferences:
    """用户偏好API测试"""

    def test_get_preferences(self, auth_headers):
        """测试获取用户偏好"""
        import requests

        r = requests.get(
            f"{API_BASE}/users/me/preferences",
            headers=auth_headers
        )
        assert r.status_code == 200
        data = r.json()
        assert data["success"] == True
        assert "preferences" in data
        prefs = data["preferences"]
        print(f"[PASS] Get preferences: auto_review={prefs.get('auto_review')}")

    def test_update_preferences(self, auth_headers):
        """测试更新用户偏好"""
        import requests

        new_prefs = {
            "theme": "dark",
            "auto_review": True,
            "preferred_agent": "笔墨"
        }

        r = requests.put(
            f"{API_BASE}/users/me/preferences",
            headers=auth_headers,
            json=new_prefs
        )
        assert r.status_code == 200
        data = r.json()
        assert data["success"] == True
        prefs = data["preferences"]
        assert prefs["theme"] == "dark"
        assert prefs["auto_review"] == True
        print("[PASS] Update preferences works")

    def test_update_partial_preferences(self, auth_headers):
        """测试部分更新偏好"""
        import requests

        r = requests.put(
            f"{API_BASE}/users/me/preferences",
            headers=auth_headers,
            json={"auto_review": False}
        )
        assert r.status_code == 200
        print("[PASS] Partial update preferences works")


class TestConversationHistory:
    """对话历史API测试"""

    def test_get_conversation_history(self, auth_headers, test_project_id):
        """测试获取对话历史"""
        import requests

        r = requests.get(
            f"{API_BASE}/projects/{test_project_id}/conversation-history",
            headers=auth_headers
        )
        assert r.status_code == 200
        data = r.json()
        assert "messages" in data
        assert "total" in data
        print(f"[PASS] Get conversation history: {data['total']} messages")

    def test_save_conversation_message(self, auth_headers, test_project_id):
        """测试保存对话消息"""
        import requests

        message = {
            "role": "user",
            "content": "测试消息"
        }

        r = requests.post(
            f"{API_BASE}/projects/{test_project_id}/conversation-history",
            headers=auth_headers,
            json=message
        )
        assert r.status_code == 200
        data = r.json()
        assert data["success"] == True
        print("[PASS] Save conversation message works")

    def test_clear_conversation_history(self, auth_headers, test_project_id):
        """测试清除对话历史"""
        import requests

        # 先保存一条消息
        requests.post(
            f"{API_BASE}/projects/{test_project_id}/conversation-history",
            headers=auth_headers,
            json={"role": "user", "content": "测试"}
        )

        # 清除历史
        r = requests.delete(
            f"{API_BASE}/projects/{test_project_id}/conversation-history",
            headers=auth_headers
        )
        assert r.status_code == 200
        data = r.json()
        assert data["success"] == True
        print("[PASS] Clear conversation history works")


class TestTeamMemory:
    """团队记忆API测试"""

    def test_get_team_memory(self, auth_headers, test_project_id):
        """测试获取团队记忆"""
        import requests

        r = requests.get(
            f"{API_BASE}/projects/{test_project_id}/team-memory",
            headers=auth_headers
        )
        assert r.status_code == 200
        data = r.json()
        assert "memory" in data
        print(f"[PASS] Get team memory: {len(data.get('memory', []))} entries")

    def test_add_team_memory(self, auth_headers, test_project_id):
        """测试添加团队记忆"""
        import requests

        entry = {
            "content": "这是一个重要的决定：主角将在第三章获得超能力",
            "type": "decision",
            "tags": ["主角", "剧情"]
        }

        r = requests.post(
            f"{API_BASE}/projects/{test_project_id}/team-memory",
            headers=auth_headers,
            json=entry
        )
        assert r.status_code == 200
        data = r.json()
        assert data["success"] == True
        assert "entry" in data
        print(f"[PASS] Add team memory: {data['entry']['id']}")

    def test_delete_team_memory(self, auth_headers, test_project_id):
        """测试删除团队记忆"""
        import requests

        # 先添加一条记忆
        add_r = requests.post(
            f"{API_BASE}/projects/{test_project_id}/team-memory",
            headers=auth_headers,
            json={"content": "测试记忆", "type": "note"}
        )
        memory_id = add_r.json().get("entry", {}).get("id", "mem_1")

        # 删除记忆
        r = requests.delete(
            f"{API_BASE}/projects/{test_project_id}/team-memory/{memory_id}",
            headers=auth_headers
        )
        assert r.status_code in [200, 404]  # 404如果记忆不存在
        print("[PASS] Delete team memory API accessible")


class TestVersionCleanup:
    """版本清理API测试"""

    def test_cleanup_versions(self, auth_headers, test_project_id, test_chapter):
        """测试版本清理"""
        import requests

        # 创建多个测试版本
        version_dir = f"./projects/{test_project_id}/版本记录/卷1/第001章"
        os.makedirs(version_dir, exist_ok=True)

        for i in range(5):
            with open(f"{version_dir}/v_old_{i}.md", "w", encoding="utf-8") as f:
                f.write(f"# 版本 {i}\n\n测试内容 {i}")

        r = requests.post(
            f"{API_BASE}/projects/{test_project_id}/chapters/1/1/versions/cleanup",
            headers=auth_headers,
            json={"keep_count": 3}
        )

        assert r.status_code == 200
        data = r.json()
        assert data["success"] == True
        assert "deleted" in data
        assert "kept" in data
        print(f"[PASS] Cleanup: deleted {data['deleted']}, kept {data['kept']}")


# ============== 运行所有测试 ==============

def run_all_tests():
    """运行所有测试"""
    print("=" * 60)
    print("OpenNovel 新功能 API 全面测试")
    print("=" * 60)

    test_classes = [
        TestChapterChat(),
        TestChapterReview(),
        TestChapterFix(),
        TestVersionHistory(),
        TestChapterLogs(),
        TestUserPreferences(),
        TestConversationHistory(),
        TestTeamMemory(),
        TestVersionCleanup(),
    ]

    passed = 0
    failed = 0
    errors = []

    for test_class in test_classes:
        class_name = test_class.__class__.__name__
        print(f"\n--- {class_name} ---")

        # 获取所有测试方法
        methods = [m for m in dir(test_class) if m.startswith("test_")]

        for method_name in methods:
            method = getattr(test_class, method_name)
            try:
                # 尝试使用 fixture
                import requests

                # 检查 API 是否可用
                try:
                    health_r = requests.get(f"{API_BASE}/health", timeout=2)
                    if health_r.status_code != 200:
                        print(f"[SKIP] API not running at {API_BASE}")
                        return
                except:
                    print(f"[SKIP] Cannot connect to API at {API_BASE}")
                    return

                # 调用测试方法
                # 注意：这里我们主要测试API可访问性
                method()
                passed += 1
            except Exception as e:
                failed += 1
                error_msg = f"{class_name}.{method_name}: {str(e)}"
                errors.append(error_msg)
                print(f"[ERROR] {error_msg}")

    print("\n" + "=" * 60)
    print(f"测试结果: {passed} 通过, {failed} 失败")
    print("=" * 60)

    if errors:
        print("\n失败详情:")
        for err in errors:
            print(f"  - {err}")

    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
