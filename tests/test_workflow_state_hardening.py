# -*- coding: utf-8 -*-
"""工作流状态健壮性：历史裁剪、永久删除清理、跨进程写锁。"""
import os
import threading
import uuid

from src.core import cross_process_lock, workflow_engine as we


def _new_engine():
    return we.WorkflowEngine({}, None)


def test_phase_history_is_trimmed_on_persist_and_load():
    engine = _new_engine()
    project_id = f"trim_{uuid.uuid4().hex[:10]}"
    key = f"project:{project_id}"
    total = we.MAX_PHASE_HISTORY + 25
    state = {
        "current_phase": we.Phase.INIT,
        "phase_history": [
            we.PhaseResult(phase=we.Phase.INIT, success=True, content={"i": i})
            for i in range(total)
        ],
        "phase_locked": False,
        "user_confirmations": {},
    }
    try:
        engine._persist_state(key, state)
        reloaded = engine._load_state_from_disk(key)
        assert reloaded is not None
        assert len(reloaded["phase_history"]) == we.MAX_PHASE_HISTORY
        assert reloaded["phase_history"][-1].content["i"] == total - 1
        # 内存态也被裁剪，后续 append 仍走自保存容器
        assert len(state["phase_history"]) == we.MAX_PHASE_HISTORY
        assert isinstance(state["phase_history"], we._PersistentList)
    finally:
        path = engine._state_file(key)
        if os.path.exists(path):
            os.remove(path)
        we._workflow_states.pop(key, None)


def test_purge_project_state_removes_file_and_cache():
    engine = _new_engine()
    project_id = f"purge_{uuid.uuid4().hex[:10]}"
    key = f"project:{project_id}"
    state = {
        "current_phase": we.Phase.INIT,
        "phase_history": [],
        "phase_locked": False,
        "user_confirmations": {},
    }
    path = engine._state_file(key)
    try:
        engine._persist_state(key, state)
        we._workflow_states[key] = dict(state)
        assert os.path.exists(path)
        we.purge_project_state(project_id)
        assert not os.path.exists(path)
        assert key not in we._workflow_states
    finally:
        if os.path.exists(path):
            os.remove(path)
        we._workflow_states.pop(key, None)


def test_cross_process_lock_is_reentrant_and_excludes_other_threads(tmp_path):
    path = str(tmp_path / "state.lock")
    outcome = {}

    with cross_process_lock.exclusive_file_lock(path, timeout=0.2):
        assert os.path.exists(path + ".lock")
        # 同一线程重入不会自锁
        with cross_process_lock.exclusive_file_lock(path, timeout=0.2):
            outcome["inner"] = True

        def contender():
            try:
                with cross_process_lock.exclusive_file_lock(path, timeout=0.2):
                    outcome["contender"] = "acquired"
            except TimeoutError:
                outcome["contender"] = "timeout"

        thread = threading.Thread(target=contender)
        thread.start()
        thread.join(timeout=3)
        assert outcome["inner"] is True
        assert outcome["contender"] == "timeout"

    # 释放后可再次获取
    with cross_process_lock.exclusive_file_lock(path, timeout=0.2):
        outcome["after"] = True
    assert outcome["after"] is True
