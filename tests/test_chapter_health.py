# -*- coding: utf-8 -*-
"""P0-3 / P0-5 章节健康与状态聚合的单元测试。

直接测核心模块 `src.core.chapter_health`，用临时项目目录落盘章节 / 审校 / 卡片 / 评分，
不依赖 TestClient 与真实数据库。
"""
import os
import sys
import json
import tempfile
import shutil

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.core import chapter_health  # noqa: E402


def _write(path: str, content: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def _chapter_body(char_count: int) -> str:
    return "".join("玄" for _ in range(char_count))


def _build_project(root: str) -> None:
    # 第 1 章：达标、已审校、有卡片、有评分
    _write(os.path.join(root, "章节", "卷1", "第001章.md"),
           "# 第001章 玄城初遇\n" + _chapter_body(2600))
    _write(os.path.join(root, "审核记录", "卷1_第001章_定时审校.md"), "审校通过")
    _write(os.path.join(root, "审核记录", "卷1_第001章_质量评分.json"),
           json.dumps({"total_score": 88}, ensure_ascii=False))
    _write(os.path.join(root, "章节卡", "卷1", "第001章.json"),
           json.dumps({"volume": 1, "chapter": 1}, ensure_ascii=False))

    # 第 2 章：过短、未审校、无卡片无评分
    _write(os.path.join(root, "章节", "卷1", "第002章.md"),
           "# 第002章 残符\n" + _chapter_body(400))


def test_scan_project_health_flags_and_summary():
    tmp = tempfile.mkdtemp(prefix="opennovel_health_")
    try:
        _build_project(tmp)
        result = chapter_health.scan_project_health(tmp, project_id="test-proj", truth=None)

        assert result["summary"]["total_chapters"] == 2
        by_key = {(e["volume"], e["chapter"]): e for e in result["entries"]}

        ch1 = by_key[(1, 1)]
        assert ch1["status"] == "reviewed"
        assert ch1["has_card"] is True
        assert ch1["has_score"] is True
        assert ch1["has_review"] is True
        assert "unreviewed" not in ch1["flags"]
        assert "missing_card" not in ch1["flags"]
        assert ch1["blocking"] == []

        ch2 = by_key[(1, 2)]
        assert ch2["status"] == "draft"
        assert ch2["has_review"] is False
        assert ch2["has_card"] is False
        assert ch2["has_score"] is False
        assert "below_platform_min" in ch2["blocking"]
        assert "unreviewed" in ch2["flags"]
        assert "missing_card" in ch2["flags"]
        assert "no_score" in ch2["flags"]

        summary = result["summary"]
        assert summary["reviewed"] == 1
        assert summary["unreviewed"] == 1
        assert summary["missing_card"] == 1
        assert summary["no_score"] == 1
        assert summary["below_platform_min"] == 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_chapter_status_single_entry_with_version_count():
    tmp = tempfile.mkdtemp(prefix="opennovel_status_")
    try:
        _build_project(tmp)
        entry = chapter_health.chapter_status(tmp, "test-proj", 1, 1, truth=None)
        assert entry is not None
        assert entry["chapter"] == 1
        assert entry["version_count"] == 0  # 无版本库记录时为 0，不报错

        missing = chapter_health.chapter_status(tmp, "test-proj", 1, 99, truth=None)
        assert missing is None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
