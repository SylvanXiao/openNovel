# -*- coding: utf-8 -*-
"""第四阶段：可观测性、备份恢复、分布式限流。"""
import json
import os
import time
import zipfile
from types import SimpleNamespace

import pytest

from src.core import distributed_rate_limit, metrics


class _Req:
    def __init__(self, user=None, client="127.0.0.1", headers=None):
        self.state = SimpleNamespace(user=user)
        self.client = SimpleNamespace(host=client) if client else None
        self.headers = headers or {}


def test_request_middleware_returns_429_with_headers(monkeypatch):
    from fastapi.testclient import TestClient
    from src.api.main import app
    from src.core import distributed_rate_limit

    monkeypatch.setenv("OPENNOVEL_RATE_LIMIT_ENABLED", "1")
    monkeypatch.setenv("OPENNOVEL_RATE_LIMIT_PER_MINUTE", "2")
    monkeypatch.setenv("OPENNOVEL_AUTH_RATE_LIMIT_PER_MINUTE", "2")
    monkeypatch.delenv("OPENNOVEL_TRUST_PROXY", raising=False)
    monkeypatch.setattr(distributed_rate_limit, "_schema_ready", False)
    # 每个用例绑定固定且唯一的 identity：同一用例内三次请求共用，
    # 不同用例之间隔离，避免 testclient IP 桶计数泄漏
    _fixed_identity = f"pytest-ip:{time.time_ns()}"
    monkeypatch.setattr(
        distributed_rate_limit, "identity_from_request",
        lambda req: _fixed_identity,
    )

    client = TestClient(app)
    first = client.post("/auth/login", json={"username": "nobody", "password": "bad"})
    second = client.post("/auth/login", json={"username": "nobody", "password": "bad"})
    third = client.post("/auth/login", json={"username": "nobody", "password": "bad"})
    assert first.status_code != 429
    assert second.status_code != 429
    assert third.status_code == 429
    assert third.headers["X-RateLimit-Limit"] == "2"
    assert third.headers["X-RateLimit-Remaining"] == "0"
    assert int(third.headers["Retry-After"]) > 0
    assert third.json()["detail"] == "请求过于频繁，请稍后再试"


def test_rate_limit_shared_counter_and_window_reset(monkeypatch):
    monkeypatch.setattr(distributed_rate_limit, "_schema_ready", False)
    key = f"pytest-{time.time_ns()}"
    assert distributed_rate_limit.check(key, limit=2, now=1000)["allowed"] is True
    assert distributed_rate_limit.check(key, limit=2, now=1001)["allowed"] is True
    blocked = distributed_rate_limit.check(key, limit=2, now=1002)
    assert blocked["allowed"] is False
    assert blocked["remaining"] == 0
    assert blocked["retry_after"] == 18  # 窗口 960-1019，1002 时还剩 18 秒
    # 下一分钟窗口重置
    assert distributed_rate_limit.check(key, limit=2, now=1060)["allowed"] is True


def test_rate_limit_identity_prefers_user_and_trusts_proxy_only_when_enabled(monkeypatch):
    user = SimpleNamespace(id="u-1")
    assert distributed_rate_limit.identity_from_request(_Req(user=user)) == "user:u-1"

    monkeypatch.delenv("OPENNOVEL_TRUST_PROXY", raising=False)
    spoofed = _Req(headers={"x-forwarded-for": "1.2.3.4"})
    assert distributed_rate_limit.identity_from_request(spoofed) == "ip:127.0.0.1"

    monkeypatch.setenv("OPENNOVEL_TRUST_PROXY", "1")
    trusted = _Req(headers={"x-forwarded-for": "1.2.3.4, 10.0.0.1"})
    assert distributed_rate_limit.identity_from_request(trusted) == "ip:1.2.3.4"


def test_metrics_prometheus_text_and_label_escaping(tmp_path, monkeypatch):
    status = tmp_path / "backup_status.json"
    status.write_text(json.dumps({
        "ok": True, "finished_at_epoch": int(time.time()) - 60,
        "size_bytes": 1234, "files": 7, "retained": 3,
    }), encoding="utf-8")
    monkeypatch.setenv("BACKUP_STATUS_FILE", str(status))
    stats = {
        "total_requests": 10, "total_duration_ms": 2500.0, "total_errors": 2,
        "slow_requests": 1, "rate_limited": 3,
        "by_method": {"GET": 8, "POST": 2},
        "by_status": {"200": 8, "500": 2},
    }
    text = metrics.render(stats, 99)
    assert "opennovel_up 1" in text
    assert "opennovel_http_request_duration_seconds_sum 2.5" in text
    assert 'opennovel_http_requests_by_method_total{method="GET"} 8' in text
    assert 'opennovel_http_responses_total{status="500"} 2' in text
    assert "opennovel_backup_ok 1" in text
    assert "opennovel_backup_size_bytes 1234" in text
    assert "opennovel_backup_age_seconds" in text
    assert "opennovel_metrics_collect" not in text


def test_backup_sqlite_zip_contains_manifest_and_skips_backups(tmp_path, monkeypatch):
    from scripts.backup import backup, BACKUP_PREFIX

    root = tmp_path / "project"
    (root / "data" / "backups").mkdir(parents=True)
    (root / "data" / "backups" / "old.zip").write_bytes(b"old")
    (root / "data" / "opennovel.db").write_bytes(b"sqlite")
    (root / "data" / "notes.txt").write_text("hello", encoding="utf-8")
    (root / "projects" / "p1").mkdir(parents=True)
    (root / "projects" / "p1" / "chapter.md").write_text("正文", encoding="utf-8")

    monkeypatch.setattr("src.core.db.dialect", lambda: "sqlite")
    out = tmp_path / "out"
    dest = backup(str(root), str(out), keep=10)
    assert os.path.basename(dest).startswith(BACKUP_PREFIX)
    with zipfile.ZipFile(dest) as zf:
        names = zf.namelist()
        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
    assert manifest["dialect"] == "sqlite"
    assert manifest["files"] >= 3
    assert "data/notes.txt" in names
    assert "projects/p1/chapter.md" in names
    assert "data/backups/old.zip" not in names
    status = json.loads((out / "backup_status.json").read_text(encoding="utf-8"))
    assert status["ok"] is True
    assert status["size_bytes"] == os.path.getsize(dest)


def test_restore_rejects_path_traversal(tmp_path):
    from scripts.restore import _safe_extract

    evil = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil, "w") as zf:
        zf.writestr("data/../escape.txt", "x")
        zf.writestr("data/ok.txt", "ok")
    target = tmp_path / "target"
    target.mkdir()
    with pytest.raises(RuntimeError, match="越界"):
        _safe_extract(str(evil), str(target))
    assert not (tmp_path / "escape.txt").exists()
    assert not (target / "escape.txt").exists()


def test_restore_drill_end_to_end():
    from scripts.drill_restore import main as drill

    assert drill([]) == 0


def test_auth_rate_limit_default_is_ten(monkeypatch):
    monkeypatch.delenv("OPENNOVEL_AUTH_RATE_LIMIT_PER_MINUTE", raising=False)
    assert distributed_rate_limit.auth_limit_per_minute() == 10
    monkeypatch.setenv("OPENNOVEL_AUTH_RATE_LIMIT_PER_MINUTE", "3")
    assert distributed_rate_limit.auth_limit_per_minute() == 3
    monkeypatch.setenv("OPENNOVEL_AUTH_RATE_LIMIT_PER_MINUTE", "bad")
    assert distributed_rate_limit.auth_limit_per_minute() == 10


def test_auth_and_global_buckets_are_isolated(monkeypatch):
    monkeypatch.setattr(distributed_rate_limit, "_schema_ready", False)
    key = f"iso-{time.time_ns()}"
    # 同一 identity：global 桶与 auth 桶互不影响
    for _ in range(3):
        assert distributed_rate_limit.check(key, limit=3, namespace="auth")["allowed"] is True
    assert distributed_rate_limit.check(key, limit=3, namespace="auth")["allowed"] is False
    assert distributed_rate_limit.check(key, limit=3, namespace="global")["allowed"] is True


def test_login_uses_auth_bucket_stricter_than_global(monkeypatch):
    from fastapi.testclient import TestClient
    from src.api.main import app

    monkeypatch.setenv("OPENNOVEL_RATE_LIMIT_ENABLED", "1")
    monkeypatch.setenv("OPENNOVEL_RATE_LIMIT_PER_MINUTE", "100")
    monkeypatch.setenv("OPENNOVEL_AUTH_RATE_LIMIT_PER_MINUTE", "2")
    monkeypatch.delenv("OPENNOVEL_TRUST_PROXY", raising=False)
    monkeypatch.setattr(distributed_rate_limit, "_schema_ready", False)
    _fixed_identity = f"pytest-ip:{time.time_ns()}"
    monkeypatch.setattr(
        distributed_rate_limit, "identity_from_request",
        lambda req: _fixed_identity,
    )

    client = TestClient(app)
    # 登录两次成功后第三次被独立桶拦截（与全局 100 无关）
    codes = [
        client.post("/auth/login", json={"username": "nobody", "password": "bad"}).status_code
        for _ in range(3)
    ]
    assert codes[0] != 429 and codes[1] != 429
    assert codes[2] == 429
    resp = client.post("/auth/login", json={"username": "nobody", "password": "bad"})
    assert resp.headers["X-RateLimit-Limit"] == "2"
