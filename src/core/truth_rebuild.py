# -*- coding: utf-8 -*-
"""单章摘要重建：正文被改写后，让记忆层重新跟上正文的唯一实现。

被三处复用，避免出现第二份"生成摘要 + 写角色"的分叉实现：
- `/truth/regenerate`（批量重建）
- `/chapters/{volume}/{chapter}/summary/rebuild`（改稿后单章重建）
- `auto-chapter` 前置（上一章摘要 stale 时自动补）
"""
import os
import re
from typing import Any, Dict

from src.core import storage
from src.agents.bimo_agent import _SUMMARY_PLACEHOLDER_ITEMS
from src.core.tracking_manager import ChapterSummary
from src.utils.output_cleaner import count_effective_chars
from src.utils.word_stats import strip_chapter_title_line

_META_BLOCK_RE = re.compile(r"^---\s*\n.*?\n---\s*\n", re.DOTALL)


def locate_chapter_file(project_dir: str, volume: int, chapter: int):
    """返回章节文件路径；兼容补零与不补零两种命名。"""
    base = os.path.join(project_dir, "章节", f"卷{volume}")
    for name in (f"第{chapter:03d}章.md", f"第{chapter}章.md"):
        path = os.path.join(base, name)
        if os.path.exists(path):
            return path
    return None


def extract_summary_body(raw: str) -> str:
    """取出用于摘要与字数的正文：去头部 `---` 元信息块、去 `## 正文` 标记、去标题行。

    与 /truth/regenerate 历史口径一致（现有章节都不含分隔线，等价）；
    区别是只剥离文件头部的元信息块，正文中间的 `---` 不会再把后半章截断。
    """
    content = raw or ""
    if "## 正文" in content:
        content = content.split("## 正文", 1)[1]
    m = _META_BLOCK_RE.match(content)
    if m:
        content = content[m.end():]
    content = strip_chapter_title_line(content)
    return content.strip()


async def rebuild_chapter_summary(project_dir: str, volume: int, chapter: int,
                                  agent, tm) -> Dict[str, Any]:
    """重建单章摘要并写角色状态。成功返回 {"ok": True, ...}，失败 {"ok": False, "error": ...}。"""
    if agent is None:
        return {"ok": False, "error": "笔墨Agent未初始化"}
    path = locate_chapter_file(project_dir, volume, chapter)
    if not path:
        return {"ok": False, "error": f"卷{volume}第{chapter}章未找到"}

    try:
        raw = storage.read_text(path, default=None)
        if raw is None:
            return {"ok": False, "error": "读取章节失败: 文件不可读"}
    except Exception as e:
        return {"ok": False, "error": f"读取章节失败: {e}"}

    body = extract_summary_body(raw)
    if not body:
        return {"ok": False, "error": "正文为空"}
    body_words = count_effective_chars(body)

    try:
        summary_data = await agent.generate_chapter_summary(
            content=body, chapter=chapter, volume=volume, word_count=body_words
        )
    except Exception as e:
        return {"ok": False, "error": f"生成摘要异常: {e}"}
    if summary_data.get("error"):
        return {"ok": False, "error": str(summary_data["error"])}

    appeared = [c for c in (summary_data.get("characters_appeared") or [])
                if isinstance(c, str) and c.strip() not in _SUMMARY_PLACEHOLDER_ITEMS]
    summary = ChapterSummary(
        chapter=chapter,
        volume=volume,
        title=summary_data.get("title") or f"第{chapter}章",
        characters_appeared=appeared,
        key_events=summary_data.get("key_events") or [],
        state_changes=summary_data.get("state_changes") or [],
        hooks_planted=summary_data.get("hooks_planted") or [],
        hooks_resolved=summary_data.get("hooks_resolved") or [],
        word_count=body_words,
    )

    # add_chapter_summary 会把 current_chapter 直接设成该章；重建历史章时必须还原，
    # 否则重建第 10 章会把"当前章节"从 21 倒退到 10。
    prev_chapter = getattr(tm.world_state, "current_chapter", 0) or 0
    prev_volume = getattr(tm.world_state, "current_volume", 1) or 1
    tm.add_chapter_summary(summary)
    if prev_chapter and chapter < prev_chapter:
        tm.update_world_state(current_chapter=prev_chapter, current_volume=prev_volume)

    written = []
    for name in appeared:
        if tm.update_character_state(name.strip(), status="已出场"):
            written.append(name.strip())

    return {
        "ok": True,
        "summary": summary.to_dict(),
        "word_count": body_words,
        "characters_written": written,
    }
