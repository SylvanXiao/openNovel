# -*- coding: utf-8 -*-
"""P0-2 真相建议回填队列的单元测试。

契约：
- 摘要 state_changes 抽成待确认建议，刷新不重复入队；
- 接受只追加 known_info，不覆盖 location / inventory / relationships；
- 驳回不写档案；已处理条目不被重复操作复活。
"""
import os
import sys
import tempfile
import shutil

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.core.tracking_manager import TruthFileManager, ChapterSummary  # noqa: E402
from src.core import truth_suggestions  # noqa: E402


def _make_tm(root: str) -> TruthFileManager:
    tm = TruthFileManager(root)
    tm.chapter_summaries = [
        ChapterSummary(
            chapter=1,
            volume=1,
            title="第一章",
            state_changes=[
                {"character": "林渊", "change": "获得丹帝传承，丹田重塑，心境转为坚定"},
                {"character": "苏雨柔", "change": "身体受伤，立场坚定支持林渊"},
                {"character": "主角", "change": "应被忽略的占位写法"},
            ],
        )
    ]
    return tm


def test_refresh_extracts_pending_and_dedupes():
    tmp = tempfile.mkdtemp(prefix="opennovel_sugg_")
    try:
        tm = _make_tm(tmp)
        first = truth_suggestions.refresh_suggestions(tmp, tm)
        assert first["added"] == 2  # 占位「主角」被丢弃
        assert first["pending"] == 2

        second = truth_suggestions.refresh_suggestions(tmp, tm)
        assert second["added"] == 0  # 不重复入队
        assert second["pending"] == 2

        items = truth_suggestions.list_suggestions(tmp, status="pending")
        assert len(items) == 2
        chars = {s["character"] for s in items}
        assert chars == {"林渊", "苏雨柔"}
        # 启发式标签：受伤 / 道具 / 情绪 线索仅作提示
        lin = next(s for s in items if s["character"] == "林渊")
        assert "item" in lin["hints"] and "emotion" in lin["hints"]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_accept_appends_known_info_without_overwriting():
    tmp = tempfile.mkdtemp(prefix="opennovel_sugg_")
    try:
        tm = _make_tm(tmp)
        # 预置手写档案：location 与 inventory 必须保持不变
        tm.update_character_state("林渊", location="断绝峰", inventory=["残卷"])
        truth_suggestions.refresh_suggestions(tmp, tm)

        lin = next(s for s in truth_suggestions.list_suggestions(tmp) if s["character"] == "林渊")
        result = truth_suggestions.resolve_suggestion(tmp, tm, lin["id"], "accept")
        assert result["success"] is True

        char = tm.world_state.characters["林渊"]
        assert char["location"] == "断绝峰"          # 未被覆盖
        assert char["inventory"] == ["残卷"]         # 未被覆盖
        assert lin["value"] in char["known_info"]    # 备注已追加

        # 已接受条目不能重复操作
        again = truth_suggestions.resolve_suggestion(tmp, tm, lin["id"], "accept")
        assert again["success"] is False
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_reject_does_not_write_archive():
    tmp = tempfile.mkdtemp(prefix="opennovel_sugg_")
    try:
        tm = _make_tm(tmp)
        truth_suggestions.refresh_suggestions(tmp, tm)
        su = next(s for s in truth_suggestions.list_suggestions(tmp) if s["character"] == "苏雨柔")

        result = truth_suggestions.resolve_suggestion(tmp, tm, su["id"], "reject")
        assert result["success"] is True
        assert su["id"] not in tm.world_state.characters  # 驳回不建档
        rejected = truth_suggestions.list_suggestions(tmp, status="rejected")
        assert len(rejected) == 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_slots_extracted_and_appended_on_accept():
    tmp = tempfile.mkdtemp(prefix="opennovel_sugg_")
    try:
        tm = TruthFileManager(tmp)
        # 名册内的关系对象，供关系槽位匹配
        tm.update_character_state("药无涯")
        tm.chapter_summaries = [
            ChapterSummary(
                chapter=3,
                volume=1,
                title="第三章",
                state_changes=[
                    {"character": "林渊",
                     "change": "前往断绝峰，获得青云令与黑玉棋子，掌握逆命火，与药无涯结下敌对梁子"},
                ],
            )
        ]
        truth_suggestions.refresh_suggestions(tmp, tm)
        lin = next(s for s in truth_suggestions.list_suggestions(tmp) if s["character"] == "林渊")

        slots = lin["slots"]
        assert slots["location"] == "断绝峰"
        assert slots["inventory"] == ["青云令", "黑玉棋子"]
        assert slots["abilities"] == ["逆命火"]
        assert slots["relations"] == [{"target": "药无涯", "stance": "敌对"}]

        result = truth_suggestions.resolve_suggestion(tmp, tm, lin["id"], "accept")
        assert result["success"] is True
        char = tm.world_state.characters["林渊"]
        assert char["location"] == "断绝峰"              # 空位置被槽位写入
        assert "青云令" in char["inventory"] and "黑玉棋子" in char["inventory"]
        assert "逆命火" in char["abilities"]
        assert char["relationships"]["药无涯"] == "敌对"
        assert lin["value"] in char["known_info"]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_slot_substring_dedup_and_no_relation_for_pure_mention():
    tmp = tempfile.mkdtemp(prefix="opennovel_sugg_")
    try:
        tm = TruthFileManager(tmp)
        tm.update_character_state("赵千机")
        tm.chapter_summaries = [
            ChapterSummary(
                chapter=2,
                volume=1,
                title="第二章",
                state_changes=[
                    {"character": "林渊", "change": "获得凝神丹残阵，赵千机在旁观望"},
                ],
            )
        ]
        truth_suggestions.refresh_suggestions(tmp, tm)
        lin = next(s for s in truth_suggestions.list_suggestions(tmp) if s["character"] == "林渊")
        # 被长词包含的短词不重复入道具；纯提及不建关系
        assert lin["slots"]["inventory"] == ["凝神丹残阵"]
        assert lin["slots"]["relations"] == []
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_slots_do_not_overwrite_handwritten_fields():
    tmp = tempfile.mkdtemp(prefix="opennovel_sugg_")
    try:
        tm = TruthFileManager(tmp)
        # 作者手写档案：位置 / 道具 / 关系都必须保留
        tm.update_character_state(
            "林渊",
            location="丹城",
            inventory=["祖传玉佩"],
            relationships={"药无涯": "世交"},
        )
        tm.update_character_state("药无涯")
        tm.chapter_summaries = [
            ChapterSummary(
                chapter=4,
                volume=1,
                title="第四章",
                state_changes=[
                    {"character": "林渊",
                     "change": "前往断绝峰，获得青云令，与药无涯再次起了冲突"},
                ],
            )
        ]
        truth_suggestions.refresh_suggestions(tmp, tm)
        lin = next(s for s in truth_suggestions.list_suggestions(tmp) if s["character"] == "林渊")

        truth_suggestions.resolve_suggestion(tmp, tm, lin["id"], "accept")
        char = tm.world_state.characters["林渊"]
        assert char["location"] == "丹城"              # 手写位置未被覆盖
        assert char["inventory"] == ["祖传玉佩", "青云令"]  # 手写道具保留，新道具追加
        assert char["relationships"]["药无涯"] == "世交"    # 手写关系未被覆盖
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
