# -*- coding: utf-8 -*-
"""P1-9 发布闸门：内容审核硬阻断、未审校提示。"""
import json
import os

from src.core.platform_rules import check_publish_readiness


def _write_chapter(project_dir, vol, ch, body):
    chapter_dir = os.path.join(str(project_dir), "章节", f"卷{vol}")
    os.makedirs(chapter_dir, exist_ok=True)
    path = os.path.join(chapter_dir, f"第{ch:03d}章.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(body)
    return path


def test_unreviewed_chapter_warns_but_does_not_block(tmp_path):
    body = "山" * 2200
    _write_chapter(tmp_path, 1, 1, body)

    result = check_publish_readiness(str(tmp_path), 1, 1, platform="fanqie")

    assert result["pass"] is True
    assert result["blocking"] == []
    codes = {w["code"] for w in result["warnings"]}
    assert "unreviewed_chapter" in codes
    assert any(c["code"] == "review_status" and c["status"] == "warn"
               for c in result["checks"])


def test_existing_score_marks_chapter_reviewed(tmp_path):
    body = "山" * 2200
    _write_chapter(tmp_path, 1, 2, body)
    score_dir = os.path.join(str(tmp_path), "审核记录")
    os.makedirs(score_dir, exist_ok=True)
    with open(os.path.join(score_dir, "卷1_第002章_质量评分.json"),
              "w", encoding="utf-8") as f:
        json.dump({"total_score": 88}, f, ensure_ascii=False)

    result = check_publish_readiness(str(tmp_path), 1, 2, platform="fanqie")

    assert result["pass"] is True
    codes = {w["code"] for w in result["warnings"]}
    assert "unreviewed_chapter" not in codes
    assert any(c["code"] == "review_status" and c["status"] == "pass"
               for c in result["checks"])


def test_markdown_review_record_marks_reviewed(tmp_path):
    body = "山" * 2200
    _write_chapter(tmp_path, 1, 4, body)
    review_dir = os.path.join(str(tmp_path), "审校记录", "定时审校")
    os.makedirs(review_dir, exist_ok=True)
    with open(os.path.join(review_dir, "卷1_第004章_审校意见.md"),
              "w", encoding="utf-8") as f:
        f.write("# 审校意见\n\n通过\n")

    result = check_publish_readiness(str(tmp_path), 1, 4, platform="fanqie")

    assert result["pass"] is True
    codes = {w["code"] for w in result["warnings"]}
    assert "unreviewed_chapter" not in codes
    assert any(c["code"] == "review_status" and c["status"] == "pass"
               for c in result["checks"])


def test_sensitive_content_blocks_publish(tmp_path):
    body = "山" * 2000 + "这里介绍赌博网站"
    _write_chapter(tmp_path, 1, 3, body)

    result = check_publish_readiness(str(tmp_path), 1, 3, platform="fanqie")

    assert result["pass"] is False
    codes = {b["code"] for b in result["blocking"]}
    assert "content_review" in codes
    assert any(c["code"] == "content_review" and c["status"] == "fail"
               for c in result["checks"])


def test_missing_chapter_blocks_publish(tmp_path):
    result = check_publish_readiness(str(tmp_path), 1, 9, platform="fanqie")

    assert result["pass"] is False
    codes = {b["code"] for b in result["blocking"]}
    assert "chapter_file" in codes
