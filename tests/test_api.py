"""
OpenNovel API 测试
测试后端核心功能
"""

import requests
import sys
import os
import pytest

# 配置
API_BASE = "http://127.0.0.1:8003"
TEST_USER = "test"
TEST_PASSWORD = "test123"


@pytest.fixture
def token():
    """登录获取 token"""
    r = requests.post(
        f"{API_BASE}/auth/login",
        json={"username": TEST_USER, "password": TEST_PASSWORD}
    )
    if r.status_code != 200:
        pytest.skip("Backend not running or login failed")
    return r.json()["token"]


@pytest.fixture
def project_id(token):
    """获取第一个项目 ID"""
    r = requests.get(
        f"{API_BASE}/projects",
        headers={"Authorization": f"Bearer {token}"}
    )
    if r.status_code != 200:
        pytest.skip("Projects API not available")
    data = r.json()
    projects = data.get("projects", data) if isinstance(data, dict) else data
    if not projects:
        pytest.skip("No projects to test")
    return projects[0]["project_id"]


def test_health():
    """测试健康检查"""
    r = requests.get(f"{API_BASE}/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "healthy"
    assert data["agents_loaded"] == 7
    print("[PASS] Health check")


def test_login():
    """测试登录"""
    r = requests.post(
        f"{API_BASE}/auth/login",
        json={"username": TEST_USER, "password": TEST_PASSWORD}
    )
    assert r.status_code == 200
    data = r.json()
    assert "token" in data
    print("[PASS] Login")
    return data["token"]


def test_projects(token):
    """测试项目列表"""
    r = requests.get(
        f"{API_BASE}/projects",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert r.status_code == 200
    data = r.json()
    # 支持 projects 或直接是列表
    projects = data.get("projects", data) if isinstance(data, dict) else data
    assert projects is not None
    print(f"[PASS] Projects API ({len(projects)} projects)")


def test_chapters(token, project_id):
    """Test chapters API"""
    r = requests.get(
        f"{API_BASE}/projects/{project_id}/chapters",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert r.status_code == 200
    data = r.json()
    assert "total_chapters" in data or "chapters" in data
    total = data.get("total_chapters", len(data.get("chapters", [])))
    print(f"[PASS] Chapters API ({total} chapters)")


def test_export(token, project_id):
    """测试导出"""
    r = requests.post(
        f"{API_BASE}/projects/{project_id}/export",
        headers={"Authorization": f"Bearer {token}"},
        json={"format": "markdown"}
    )
    assert r.status_code == 200
    data = r.json()
    assert data.get("success") == True
    print("[PASS] Export")


def main():
    print("="*40)
    print("OpenNovel API Tests")
    print("="*40)
    
    try:
        # 1. Health check
        test_health()
        
        # 2. Login
        token = test_login()
        
        # 3. Projects list
        test_projects(token)
        
        # 4. Get project ID
        r = requests.get(
            f"{API_BASE}/projects",
            headers={"Authorization": f"Bearer {token}"}
        )
        projects = r.json()["projects"]
        if not projects:
            print("No projects to test")
            return
        
        project_id = projects[0]["project_id"]
        
        # 5. Chapters
        test_chapters(token, project_id)
        
        # 6. Export
        test_export(token, project_id)
        
        print("="*40)
        print("All tests passed!")
        print("="*40)
        
    except AssertionError as e:
        print(f"[FAIL] Test failed: {e}")
        sys.exit(1)
    except requests.exceptions.ConnectionError:
        print("[FAIL] Cannot connect to API. Is backend running?")
        sys.exit(1)


if __name__ == "__main__":
    main()