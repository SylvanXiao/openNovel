# -*- coding: utf-8 -*-
"""P0-3 持久化队列核心语义测试（SQLite 临时库）"""
import pytest


@pytest.fixture
def q(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENNOVEL_SQLITE_PATH", str(tmp_path / "jobs.db"))
    monkeypatch.delenv("OPENNOVEL_DB_URL", raising=False)
    from src.core import db, jobs
    db.close()
    jobs._schema_ready = False
    jobs.init_db()
    yield jobs
    db.close()
    jobs._schema_ready = False


def test_idempotency_key_only_once(q):
    j1, created1 = q.enqueue("demo", {"n": 1}, idempotency_key="slot-1")
    j2, created2 = q.enqueue("demo", {"n": 2}, idempotency_key="slot-1")
    assert created1 is True
    assert created2 is False
    assert j1["id"] == j2["id"]
    assert j2["payload"]["n"] == 1


def test_active_key_dedupes_until_terminal(q):
    j1, _ = q.enqueue("demo", {}, active_key="manual:S1")
    j2, created = q.enqueue("demo", {}, active_key="manual:S1")
    assert created is False and j1["id"] == j2["id"]
    q.complete(j1["id"], {"ok": True})
    j3, created = q.enqueue("demo", {}, active_key="manual:S1")
    assert created is True and j3["id"] != j1["id"]


def test_claim_is_exclusive(q):
    j, _ = q.enqueue("demo", {})
    a = q.claim("w1")
    b = q.claim("w2")
    assert a and a["id"] == j["id"] and a["status"] == "running"
    assert a["attempts"] == 1
    assert b is None


def test_retry_then_fail(q):
    j, _ = q.enqueue("demo", {}, max_attempts=2)
    q.claim("w1")
    q.fail(j["id"], "boom", retryable=True)
    mid = q.get(j["id"])
    assert mid["status"] == "queued" and mid["attempts"] == 1

    # 退避期未到，先手动把 available_at 拉到当下再认领
    from src.core import db
    db.execute("UPDATE job_queue SET available_at=? WHERE id=?", (q.now_iso(), j["id"]))
    q.claim("w1")
    q.fail(j["id"], "boom2", retryable=True)
    final = q.get(j["id"])
    assert final["status"] == "failed"
    assert final["attempts"] == 2
    assert "boom2" in final["error"]
    assert final["active_key"] is None


def test_recover_stale_requeues_and_fails(q):
    j, _ = q.enqueue("demo", {})
    q.claim("dead-worker")
    from src.core import db
    db.execute("UPDATE job_queue SET lease_until=? WHERE id=?",
               ("2000-01-01T00:00:00+00:00", j["id"]))
    recovered = q.recover_stale()
    assert j["id"] in recovered
    mid = q.get(j["id"])
    assert mid["status"] == "queued"
    assert "租约超时" in mid["error"]
    assert mid["recover_count"] == 1

    # 第二次租约过期且已达重试上限（max_attempts=1）；先删掉上一条避免被优先认领
    db.execute("DELETE FROM job_queue WHERE id=?", (j["id"],))
    j2, _ = q.enqueue("demo", {}, max_attempts=1)
    q.claim("dead-worker-2")
    db.execute("UPDATE job_queue SET lease_until=? WHERE id=?",
               ("2000-01-01T00:00:00+00:00", j2["id"]))
    q.recover_stale()
    assert q.get(j2["id"])["status"] == "failed"


def test_cancel_and_progress(q):
    j, _ = q.enqueue("demo", {})
    assert q.cancel(j["id"])["status"] == "cancelled"
    with pytest.raises(RuntimeError):
        q.cancel(j["id"])

    j2, _ = q.enqueue("demo", {})
    q.set_progress(j2["id"], 42, "生成正文")
    got = q.get(j2["id"])
    assert got["progress"] == 42 and got["progress_message"] == "生成正文"
