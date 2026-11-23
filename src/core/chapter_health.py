# -*- coding: utf-8 -*-
"""章节健康 / 状态聚合。

把散落在正文、章节卡、质量评分、审校记录、章节摘要、版本快照、市场发布快照里的
逐章状态，汇总成一份前端目录与章节头部可直接消费的结构。

口径与既有路由对齐，避免各入口各算一套：
- 有效字数：剔除标题行后的 ``count_effective_chars``（与 writing.py / 版本库同源）
- 已审校：``审核记录`` / ``审校记录`` 下存在 ``卷V_第NNN章_*`` 的 json/md
- 摘要 stale：TruthManager 章节摘要的 ``stale`` 标记（正文改写后未重建）
- 字数线：``platform_rules`` 的平台上下限与内部质量线
- 发布状态：市场 ``book_chapters`` 快照状态（已发布 / 已撤回 / 审核中 / 已驳回 / 未发布）

本模块只读取与汇总，不自动改稿、不覆盖档案、不发起发布。
"""
import os
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from src.core import chapter_card
from src.core.platform_rules import (
    PLATFORM_WORD_LIMITS,
    INTERNAL_QUALITY_MIN,
    DEFAULT_PLATFORM,
)
from src.utils.output_cleaner import count_effective_chars
from src.utils.word_stats import strip_chapter_title_line
from src.utils.chapter_titles import extract_chapter_title

_REVIEW_PREFIX = re.compile(r"^卷(\d+)_第(\d+)章_.+\.(json|md)$")
_SCORE_SUFFIX = "_质量评分.json"
_VOL_DIR_RES = (re.compile(r"^卷(\d+)$"), re.compile(r"^第(\d+)卷$"))
_CH_FILE_RE = re.compile(r"^第(\d+)章\.md$")

ChapterKey = Tuple[int, int]


def _reviewed_keys(project_dir: str) -> Set[ChapterKey]:
    """已审校章节集合，口径与 writing.py / platform_rules 一致。"""
    keys: Set[ChapterKey] = set()
    for sub in ("审核记录", "审校记录"):
        root = os.path.join(project_dir, sub)
        if not os.path.isdir(root):
            continue
        for _dirpath, _dirs, files in os.walk(root):
            for fn in files:
                m = _REVIEW_PREFIX.match(fn)
                if m:
                    keys.add((int(m.group(1)), int(m.group(2))))
    return keys


def _score_exists(project_dir: str, vol: int, ch: int) -> bool:
    fn = f"卷{vol}_第{ch:03d}章{_SCORE_SUFFIX}"
    root = os.path.join(project_dir, "审核记录")
    if not os.path.isdir(root):
        return False
    for _dirpath, _dirs, files in os.walk(root):
        if fn in files:
            return True
    return False


def _card_exists(project_dir: str, vol: int, ch: int) -> bool:
    return os.path.exists(chapter_card.card_path(project_dir, vol, ch))


def _summary_info(truth: Any, vol: int, ch: int) -> Dict[str, Any]:
    if truth is None:
        return {"has_summary": False, "stale": False, "stale_reason": ""}
    try:
        summary = truth.get_chapter_summary(vol, ch)
    except Exception:
        summary = None
    if summary is None:
        return {"has_summary": False, "stale": False, "stale_reason": ""}
    return {
        "has_summary": True,
        "stale": bool(getattr(summary, "stale", False)),
        "stale_reason": getattr(summary, "stale_reason", "") or "",
    }


def _market_status_map(project_id: str) -> Dict[ChapterKey, str]:
    """项目关联市场书的章节快照状态；读不到市场库时返回空，不阻断目录视图。"""
    status_map: Dict[ChapterKey, str] = {}
    if not project_id:
        return status_map
    try:
        from src.core import market_store

        books = market_store.list_books(page=1, page_size=200).get("items", [])
        own = [b for b in books if b.get("project_id") == project_id]
        for book in own:
            for chap in market_store.chapters_for(book["id"], include_content=False):
                status_map[(int(chap["vol"]), int(chap["ch"]))] = chap.get("status", "")
    except Exception:
        return {}
    return status_map


def _scan_chapter_files(project_dir: str) -> List[Dict[str, Any]]:
    """遍历章节目录，返回逐章文件元数据；兼容 卷N / 第N卷 与补零文件名。"""
    chapters_dir = os.path.join(project_dir, "章节")
    found: List[Dict[str, Any]] = []
    if not os.path.isdir(chapters_dir):
        return found
    for volume_name in sorted(os.listdir(chapters_dir)):
        vpath = os.path.join(chapters_dir, volume_name)
        if not os.path.isdir(vpath):
            continue
        volume_num = 0
        for vol_re in _VOL_DIR_RES:
            vol_match = vol_re.match(volume_name)
            if vol_match:
                volume_num = int(vol_match.group(1))
                break
        for filename in sorted(os.listdir(vpath)):
            ch_match = _CH_FILE_RE.match(filename)
            if not ch_match:
                continue
            chapter_num = int(ch_match.group(1))
            fpath = os.path.join(vpath, filename)
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    content = f.read()
            except Exception:
                continue
            title = extract_chapter_title(content)
            words = count_effective_chars(strip_chapter_title_line(content))
            found.append({
                "volume": volume_num,
                "chapter": chapter_num,
                "filename": filename,
                "file_path": f"{volume_name}/{filename}",
                "title": title or "",
                "words": words,
                "content": content,
            })
    return found


def _word_flags(words: int, platform: str = DEFAULT_PLATFORM) -> Dict[str, Any]:
    """字数判定：平台口径定阻断/超限，内部质量线只提示。"""
    rule = PLATFORM_WORD_LIMITS.get(platform, PLATFORM_WORD_LIMITS[DEFAULT_PLATFORM])
    flags: List[str] = []
    blocking: List[str] = []
    if words <= 0:
        return {"flags": flags, "blocking": blocking, "rule": rule}
    if words < rule["min"]:
        blocking.append("below_platform_min")
    elif words > rule["max"]:
        flags.append("above_platform_max")
    if words < INTERNAL_QUALITY_MIN:
        flags.append("below_internal_line")
    return {"flags": flags, "blocking": blocking, "rule": rule}


def build_chapter_entry(
    project_dir: str,
    file_meta: Dict[str, Any],
    reviewed: Set[ChapterKey],
    truth: Any,
    market_status: Dict[ChapterKey, str],
    platform: str = DEFAULT_PLATFORM,
) -> Dict[str, Any]:
    vol, ch = file_meta["volume"], file_meta["chapter"]
    key: ChapterKey = (vol, ch)
    words = file_meta["words"]
    word = _word_flags(words, platform)
    summary = _summary_info(truth, vol, ch)

    has_review = key in reviewed
    has_card = _card_exists(project_dir, vol, ch)
    has_score = _score_exists(project_dir, vol, ch)

    flags: List[str] = list(word["flags"])
    blocking: List[str] = list(word["blocking"])
    if not file_meta["title"]:
        flags.append("missing_title")
    if not has_review:
        flags.append("unreviewed")
    if not has_card:
        flags.append("missing_card")
    if not has_score:
        flags.append("no_score")
    if summary["stale"]:
        flags.append("summary_stale")

    return {
        "volume": vol,
        "chapter": ch,
        "title": file_meta["title"],
        "file_path": file_meta["file_path"],
        "words": words,
        "status": "reviewed" if has_review else ("draft" if words > 0 else "empty"),
        "has_card": has_card,
        "has_score": has_score,
        "has_review": has_review,
        "summary": summary,
        "market_status": market_status.get(key) or "未发布",
        "flags": flags,
        "blocking": blocking,
        "word_rule": {
            "min": word["rule"]["min"],
            "max": word["rule"]["max"],
            "best": word["rule"]["best"],
            "internal_line": INTERNAL_QUALITY_MIN,
        },
    }


def scan_project_health(
    project_dir: str,
    project_id: str = "",
    truth: Any = None,
    platform: str = DEFAULT_PLATFORM,
) -> Dict[str, Any]:
    """全书逐章健康聚合：逐章 flags + 按卷分组 + 汇总计数 + 缺号章。"""
    reviewed = _reviewed_keys(project_dir)
    market_status = _market_status_map(project_id)
    files = _scan_chapter_files(project_dir)

    entries: List[Dict[str, Any]] = []
    by_volume: Dict[int, List[Dict[str, Any]]] = {}
    seq_by_volume: Dict[int, Set[int]] = {}

    for meta in files:
        entry = build_chapter_entry(project_dir, meta, reviewed, truth, market_status, platform)
        entries.append(entry)
        by_volume.setdefault(entry["volume"], []).append(entry)
        seq_by_volume.setdefault(entry["volume"], set()).add(entry["chapter"])

    # 卷内跳号：1..max 之间缺失的章节号（只列落盘范围内的缺口，不凭空造章）
    missing_chapters: List[Dict[str, Any]] = []
    for vol, nums in seq_by_volume.items():
        if not nums:
            continue
        max_no = max(nums)
        for n in range(1, max_no):
            if n not in nums:
                missing_chapters.append({"volume": vol, "chapter": n})

    for vol in by_volume:
        by_volume[vol].sort(key=lambda e: e["chapter"])

    def _count(flag: str) -> int:
        return sum(1 for e in entries if flag in e["flags"] or flag in e["blocking"])

    summary = {
        "total_chapters": len(entries),
        "total_words": sum(e["words"] for e in entries),
        "reviewed": sum(1 for e in entries if e["status"] == "reviewed"),
        "unreviewed": _count("unreviewed"),
        "missing_card": _count("missing_card"),
        "no_score": _count("no_score"),
        "summary_stale": _count("summary_stale"),
        "missing_title": _count("missing_title"),
        "below_platform_min": _count("below_platform_min"),
        "above_platform_max": _count("above_platform_max"),
        "below_internal_line": _count("below_internal_line"),
        "withdrawn": sum(1 for e in entries if e["market_status"] == "已撤回"),
        "live": sum(1 for e in entries if e["market_status"] == "已发布"),
        "missing_seq_chapters": missing_chapters,
    }

    return {
        "platform": platform,
        "entries": entries,
        "volumes": [
            {"volume": vol, "chapters": chapters}
            for vol, chapters in sorted(by_volume.items())
        ],
        "summary": summary,
    }


def chapter_status(
    project_dir: str,
    project_id: str,
    vol: int,
    ch: int,
    truth: Any = None,
    platform: str = DEFAULT_PLATFORM,
) -> Optional[Dict[str, Any]]:
    """单章状态聚合，供章节头部状态条使用；找不到章节返回 None。"""
    reviewed = _reviewed_keys(project_dir)
    market_status = _market_status_map(project_id)
    files = _scan_chapter_files(project_dir)
    meta = next((f for f in files if f["volume"] == vol and f["chapter"] == ch), None)
    if meta is None:
        return None
    entry = build_chapter_entry(project_dir, meta, reviewed, truth, market_status, platform)

    version_count = 0
    try:
        from src.core.version_manager import VersionManager
        from src.api.deps import project_manager

        version_count = len(
            VersionManager(project_manager.projects_root).list_versions(project_id, vol, ch)
        )
    except Exception:
        version_count = 0

    entry["version_count"] = version_count
    return entry
