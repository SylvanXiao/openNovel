# -*- coding: utf-8 -*-
"""JSON → DB 阶段一：乐观锁消除 L3 丢失更新。

验收红线（docs/STORAGE_MIGRATION.md）：
    两个 worker 并发修改同一 state_key，phase_history 条数 == 请求数，无丢失更新。

跨进程用 multiprocessing spawn 模拟真实多 worker；子进程所需路径全部显式传参，
不依赖父进程 sys.path / 环境变量继承（Windows spawn 不会继承 pytest 的路径注入）。
"""
import multiprocessing as mp
import os
import sys
import uuid

import pytest

from src.core import workflow_engine as we
from src.core import workflow_state_store as store


@pytest.fixture
def db_state_env(tmp_path, monkeypatch):
    """把 DB / 状态文件隔离到临时目录，并强制开启 DB 读源。"""
    monkeypatch.setenv("OPENNOVEL_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("OPENNOVEL_SQLITE_PATH", str(tmp_path / "opennovel.db"))
    monkeypatch.setenv("OPENNOVEL_WORKFLOW_STATE_DIR", str(tmp_path / "workflow_state"))
    monkeypatch.setenv("OPENNOVEL_WORKFLOW_STATE_DB", "1")
    from src.core import db
    db.close()
    # workflow_engine._state_root 是 import 时固化的模块级变量，环境变量切换
    # 不会自动刷新；测试里显式重定向，保证主进程读写与子进程同一目录。
    monkeypatch.setattr(we, "_state_root", str(tmp_path / "workflow_state"))
    we._workflow_states.clear()
    # 重置存储层 schema 缓存，避免上一个临时库的建表状态泄漏到本测试
    import src.core.workflow_state_store as store_mod
    monkeypatch.setattr(store_mod, "_schema_ready", False)
    yield {
        "data_dir": str(tmp_path),
        "db_path": str(tmp_path / "opennovel.db"),
        "state_dir": str(tmp_path / "workflow_state"),
    }
    db.close()
    we._workflow_states.clear()


def _child_setup(db_path: str, state_dir: str, db_enabled: bool) -> None:
    """spawn 子进程的统一初始化：补 sys.path + 显式绑定环境 + 丢弃连接。"""
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    os.environ["OPENNOVEL_DATA_DIR"] = os.path.dirname(db_path)
    os.environ["OPENNOVEL_SQLITE_PATH"] = db_path
    os.environ["OPENNOVEL_WORKFLOW_STATE_DIR"] = state_dir
    os.environ["OPENNOVEL_WORKFLOW_STATE_DB"] = "1" if db_enabled else "0"
    from src.core import db
    db.close()


def _append_worker(db_path: str, state_dir: str, key: str, count: int, queue) -> None:
    """子进程：对同一 key 做 count 次存储层原子增量写。"""
    try:
        _child_setup(db_path, state_dir, db_enabled=True)
        from src.core import workflow_state_store as s
        for _ in range(count):
            result = s.mutate(key, lambda p: p.setdefault("phase_history", []).append("x"))
            if result is None:
                queue.put(("error", "乐观锁重试耗尽"))
                return
        queue.put(("ok", ""))
    except Exception as exc:  # pragma: no cover - 子进程异常需回报父进程
        queue.put(("error", f"{type(exc).__name__}: {exc}"))


def _engine_worker(db_path: str, state_dir: str, project_id: str, count: int, queue) -> None:
    """子进程：经真实 WorkflowEngine API 追加，验证端到端不丢更新。"""
    try:
        _child_setup(db_path, state_dir, db_enabled=True)
        from types import SimpleNamespace
        from src.core import workflow_engine as child_we
        pm = SimpleNamespace(current_project=SimpleNamespace(project_id=project_id))
        engine = child_we.WorkflowEngine({}, pm)
        for i in range(count):
            engine.phase_history.append(
                child_we.PhaseResult(
                    phase=child_we.Phase.WRITING, success=True, content={"i": i}
                )
            )
        queue.put(("ok", ""))
    except Exception as exc:  # pragma: no cover
        queue.put(("error", f"{type(exc).__name__}: {exc}"))


def _file_worker(db_path: str, state_dir: str, key: str, count: int, queue) -> None:
    """子进程：DB 关闭时经引擎 API 追加，验证文件降级路径也不丢更新。"""
    try:
        _child_setup(db_path, state_dir, db_enabled=False)
        from types import SimpleNamespace
        from src.core import workflow_engine as child_we
        pm = SimpleNamespace(current_project=SimpleNamespace(project_id=key.split(":")[1]))
        engine = child_we.WorkflowEngine({}, pm)
        for _ in range(count):
            engine.phase_history.append(
                child_we.PhaseResult(phase=child_we.Phase.WRITING, success=True, content={})
            )
        queue.put(("ok", ""))
    except Exception as exc:  # pragma: no cover
        queue.put(("error", f"{type(exc).__name__}: {exc}"))


def _warmup_worker(db_path: str, state_dir: str, queue) -> None:
    """预热子进程：串行建库建表，避免多进程同时初始化 SQLite WAL 竞态。"""
    try:
        _child_setup(db_path, state_dir, db_enabled=True)
        from src.core import workflow_state_store as s
        s.ensure_schema()
        queue.put(("ok", ""))
    except Exception as exc:  # pragma: no cover
        queue.put(("error", f"{type(exc).__name__}: {exc}"))


def _run_workers(ctx, target, common_args, count_per, n=2, warmup=True):
    """启动 n 个子进程并发执行，断言全部成功退出。

    warmup：先用一个子进程串行建库建表，避免多进程首次初始化 SQLite WAL
    时偶发 "attempt to write a readonly database"（生产环境由主进程启动时
    完成建表，不存在此竞态）。
    """
    if warmup:
        wq = ctx.Queue()
        wp = ctx.Process(target=_warmup_worker, args=(common_args[0], common_args[1], wq))
        wp.start()
        status, msg = wq.get(timeout=30)
        wp.join(timeout=10)
        assert status == "ok", f"预热失败：{msg}"

    queue = ctx.Queue()
    workers = [
        ctx.Process(target=target, args=(*common_args, count_per, queue))
        for _ in range(n)
    ]
    for w in workers:
        w.start()
    results = [queue.get(timeout=90) for _ in workers]
    for w in workers:
        w.join(timeout=30)
    for status, msg in results:
        assert status == "ok", f"子进程失败：{msg}"
    for w in workers:
        assert w.exitcode == 0, "子进程异常退出"


def test_store_optimistic_lock_no_lost_updates(db_state_env):
    """两个进程各写 N 次，历史条数必须精确等于 2N。"""
    key = f"project:{uuid.uuid4().hex[:10]}"
    per_worker = 25
    ctx = mp.get_context("spawn")
    _run_workers(
        ctx, _append_worker,
        (db_state_env["db_path"], db_state_env["state_dir"], key), per_worker,
    )
    loaded = store.load(key)
    assert loaded is not None
    payload, version = loaded
    assert len(payload["phase_history"]) == per_worker * 2
    assert version == per_worker * 2


def test_engine_concurrent_append_no_lost_updates(db_state_env):
    """端到端：经 WorkflowEngine 的 phase_history.append 并发写也不丢。"""
    project_id = f"engine-race-{uuid.uuid4().hex[:10]}"
    key = f"project:{project_id}"
    per_worker = 20
    ctx = mp.get_context("spawn")
    _run_workers(
        ctx, _engine_worker,
        (db_state_env["db_path"], db_state_env["state_dir"], project_id), per_worker,
    )
    loaded = store.load(key)
    assert loaded is not None
    assert len(loaded[0]["phase_history"]) == per_worker * 2


def test_file_fallback_read_modify_write_no_lost_updates(db_state_env, monkeypatch):
    """DB 关闭时，文件降级路径也必须整段加锁，不能丢更新。"""
    monkeypatch.setenv("OPENNOVEL_WORKFLOW_STATE_DB", "0")
    key = f"project:file-race-{uuid.uuid4().hex[:10]}"
    per_worker = 15
    ctx = mp.get_context("spawn")
    _run_workers(
        ctx, _file_worker,
        (db_state_env["db_path"], db_state_env["state_dir"], key), per_worker,
    )
    engine = we.WorkflowEngine({}, None)
    loaded = engine._load_state_from_disk(key)
    assert loaded is not None
    assert len(loaded["phase_history"]) == per_worker * 2


def test_db_disabled_falls_back_to_file(db_state_env, monkeypatch):
    """回滚开关：OPENNOVEL_WORKFLOW_STATE_DB=0 时纯文件模式仍可用。"""
    monkeypatch.setenv("OPENNOVEL_WORKFLOW_STATE_DB", "0")
    from types import SimpleNamespace

    pm = SimpleNamespace(current_project=SimpleNamespace(project_id="nofallback"))
    engine = we.WorkflowEngine({}, pm)
    engine.current_phase = we.Phase.WRITING
    engine.phase_history.append(
        we.PhaseResult(phase=we.Phase.WRITING, success=True, content={})
    )
    assert engine.current_phase == we.Phase.WRITING
    assert len(engine.phase_history) == 1
    assert store.load(engine._state_key()) is None
    assert os.path.exists(engine._state_file(engine._state_key()))


def test_migration_seeds_db_from_existing_file(db_state_env, monkeypatch):
    """迁移引导：DB 无行但文件有历史时，首次写应把历史灌进 DB 而不丢。"""
    from types import SimpleNamespace

    pm = SimpleNamespace(current_project=SimpleNamespace(project_id="migrate-existing"))
    engine = we.WorkflowEngine({}, pm)
    key = engine._state_key()

    monkeypatch.setenv("OPENNOVEL_WORKFLOW_STATE_DB", "0")
    engine.phase_history.append(
        we.PhaseResult(phase=we.Phase.INIT, success=True, content={"legacy": True})
    )
    assert os.path.exists(engine._state_file(key))

    monkeypatch.setenv("OPENNOVEL_WORKFLOW_STATE_DB", "1")
    store.delete(key)  # 确保 DB 侧确实无行，模拟"存量文件、新 DB"
    we._workflow_states.clear()
    engine = we.WorkflowEngine({}, pm)
    engine.phase_history.append(
        we.PhaseResult(phase=we.Phase.WRITING, success=True, content={"new": True})
    )
    loaded = store.load(key)
    assert loaded is not None
    assert len(loaded[0]["phase_history"]) == 2
