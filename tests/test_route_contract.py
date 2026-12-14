# -*- coding: utf-8 -*-
"""路由契约：同一 method+path 只能有一个实现，避免先注册者静默遮蔽。"""
from collections import Counter

from src.api.main import app
from src.api.routers import chapter_editor, extras, tracking, writing





def test_no_duplicate_method_path_routes():
    pairs = []
    for route in app.routes:
        methods = getattr(route, "methods", None) or set()
        for method in methods:
            if method in {"HEAD", "OPTIONS"}:
                continue
            pairs.append((method, route.path))
    duplicates = [key for key, count in Counter(pairs).items() if count > 1]
    assert duplicates == [], f"重复路由：{duplicates}"


def test_shadowed_handlers_are_removed():
    """被遮蔽的实现已从源码移除，避免后人误改死代码。"""
    assert not hasattr(chapter_editor, "list_chapters")
    assert not hasattr(chapter_editor, "get_chapter")
    assert not hasattr(chapter_editor, "create_chapter")
    assert not hasattr(chapter_editor, "list_chapter_versions")
    assert not hasattr(extras, "get_all_logs")
    # 权威实现仍在
    assert hasattr(writing, "list_chapters")
    assert hasattr(tracking, "list_logs")
