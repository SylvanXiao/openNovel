# -*- coding: utf-8 -*-
"""发布前预检：平台字数口径与内部质量线分离（P0）。

事实边界（写进结论，也写进接口返回）：
- 平台字数区间来自项目内置规则（``story_tools`` 历史常量），未与平台官方后台核对；
- 内容审核复用 ``src.core.content_review`` 的内置词表，该词表明确不含政治敏感词；
- 因此本模块的结论只能称“内部预检”，不能表述为“平台审核通过”，也不承诺过审。
"""
from __future__ import annotations

import os
from typing import Dict, List, Optional
from src.core import storage

# 平台收录口径：单一数据源，story_tools 等处统一引用，避免同一平台出现两套数字
PLATFORM_WORD_LIMITS: Dict[str, dict] = {
    "fanqie": {"name": "番茄小说", "min": 2000, "max": 3000, "best": 2500},
    "qidian": {"name": "起点中文网", "min": 2000, "max": 4000, "best": 3000},
    "jjwxc": {"name": "晋江文学城", "min": 3000, "max": 6000, "best": 4000},
    "zhihu": {"name": "知乎盐选", "min": 3000, "max": 5000, "best": 4000},
}
DEFAULT_PLATFORM = "fanqie"

# 内部质量线：不是平台要求，只作“还能更好”的提示，不阻断发布。
# 番茄收录下限是 2000，2405 字在平台口径下合规，不能用 2500 判它不合格。
INTERNAL_QUALITY_MIN = 2500

DISCLAIMER = (
    "本结果只覆盖项目内置字数规则与内置违规词表（不含政治敏感词），"
    "不代表平台审核结果，能否过审以平台后台为准。"
)


def chapter_path(project_dir: str, vol: int, ch: int) -> Optional[str]:
    """按项目现有章节落盘约定定位文件；兼容补零/不补零，以及「卷N」「第N卷」两种目录名。

    预检、发布、阅读共用这一处解析，避免同一章在不同入口"找得到/找不到"分叉。
    """
    for sub in (f"卷{vol}", f"第{vol}卷"):
        for name in (f"第{ch:03d}章.md", f"第{ch}章.md"):
            p = os.path.join(project_dir, "章节", sub, name)
            if os.path.exists(p):
                return p
    return None


def _max_chapter_no(project_dir: str, vol: int) -> int:
    """扫描该项目本卷已落盘章节，取最大序号，用于判断跳号。"""
    d = os.path.join(project_dir, "章节", f"卷{vol}")
    if not os.path.isdir(d):
        return 0
    best = 0
    for fn in os.listdir(d):
        if not fn.endswith(".md"):
            continue
        digits = "".join(c for c in fn if c.isdigit())
        if digits:
            best = max(best, int(digits))
    return best


def _check(code: str, name: str, status: str, detail: str) -> dict:
    return {"code": code, "name": name, "status": status, "detail": detail}


def check_publish_readiness(
    project_dir: str,
    vol: int,
    ch: int,
    platform: str = DEFAULT_PLATFORM,
    title: str = "",
    content: Optional[str] = None,
    existing_chapters: Optional[List[dict]] = None,
) -> dict:
    """发布前内部预检。

    status 取值：pass / warn / fail。fail 进 blocking，warn 进 warnings。
    existing_chapters 为站内作品已收录章节（形如 {"vol":1,"ch":25,"status":"已发布"}），
    用于识别同一章重复提交；不传则跳过该项。
    """
    rule = PLATFORM_WORD_LIMITS.get(platform)
    if rule is None:
        return {
            "platform": platform,
            "pass": False,
            "blocking": [{"code": "platform_unknown", "message": f"未知平台 {platform}"}],
            "warnings": [],
            "checks": [],
            "disclaimer": DISCLAIMER,
        }

    from src.utils.chapter_titles import extract_chapter_title
    from src.utils.output_cleaner import count_effective_chars

    checks: List[dict] = []
    blocking: List[dict] = []
    warnings: List[dict] = []

    path = chapter_path(project_dir, vol, ch)
    if content is None and path:
        content = storage.read_text(path, default="") or ""
    body = content or ""

    # 1) 章节文件存在性
    if path is None and not body:
        checks.append(_check("chapter_file", "章节文件", "fail", f"卷{vol} 第{ch}章 未找到章节文件"))
        blocking.append({"code": "chapter_file", "message": "章节文件不存在，无内容可发布"})
    else:
        checks.append(_check("chapter_file", "章节文件", "pass", path or "使用请求传入的正文"))

    title = (title or "").strip() or extract_chapter_title(body)

    # 2) 有效字数：平台口径定能否发，内部线只提示
    effective = count_effective_chars(body)
    raw = len(body)
    if body:
        if effective < rule["min"]:
            checks.append(_check(
                "word_platform", "平台字数下限", "fail",
                f"有效字 {effective}，低于 {rule['name']} 下限 {rule['min']}"))
            blocking.append({
                "code": "word_below_platform_min",
                "message": f"有效字 {effective}，低于{rule['name']}下限 {rule['min']}，平台会拒收",
            })
        elif effective > rule["max"]:
            checks.append(_check(
                "word_platform", "平台字数上限", "warn",
                f"有效字 {effective}，超过 {rule['name']} 上限 {rule['max']}，建议拆章"))
            warnings.append({
                "code": "word_above_platform_max",
                "message": f"有效字 {effective}，超过{rule['name']}上限 {rule['max']}",
            })
        else:
            checks.append(_check(
                "word_platform", "平台字数区间", "pass",
                f"有效字 {effective}，在 {rule['min']}–{rule['max']} 区间内"
                f"（最优 {rule['best']}）"))

        # 内部质量线：只提示，不阻断
        if effective < INTERNAL_QUALITY_MIN:
            gap = INTERNAL_QUALITY_MIN - effective
            checks.append(_check(
                "word_internal", "内部质量线", "warn",
                f"有效字 {effective}，比内部质量线 {INTERNAL_QUALITY_MIN} 少 {gap}，"
                f"不影响平台收录（下限 {rule['min']}）"))
            warnings.append({
                "code": "word_below_internal_line",
                "message": f"有效字 {effective}，低于内部质量线 {INTERNAL_QUALITY_MIN}（平台口径仍合规）",
            })
        else:
            checks.append(_check(
                "word_internal", "内部质量线", "pass",
                f"有效字 {effective}，达到内部质量线 {INTERNAL_QUALITY_MIN}"))

    # 3) 内容审核：内置词表，只报类别，不报词
    from src.core.content_review import review_chapter
    ok, hits = review_chapter(title, body)
    if not ok:
        checks.append(_check("content_review", "内容审核", "fail", "命中类别：" + "、".join(hits)))
        blocking.append({
            "code": "content_review",
            "message": "内置词表命中：" + "、".join(hits) + "（词表不含政治敏感词）",
        })
    else:
        checks.append(_check(
            "content_review", "内容审核", "pass", "内置词表未命中（不含政治敏感词）"))

    # 4) 标题
    if not title:
        checks.append(_check("title", "章节标题", "warn", "未解析到章节标题，发布时需手填"))
        warnings.append({"code": "title_missing", "message": "未解析到章节标题"})
    else:
        checks.append(_check("title", "章节标题", "pass", title))

    # 5) 审校记录：只提示，不阻断。与章节列表口径一致：
    # 「审核记录」「审校记录」下存在 卷X_第NNN章_* 的 json/md 即视为已审校。
    review_files = []
    review_prefix = f"卷{vol}_第{ch:03d}章_"
    for sub in ("审核记录", "审校记录"):
        review_root = os.path.join(project_dir, sub)
        if not os.path.isdir(review_root):
            continue
        for _dirpath, _dirs, files in os.walk(review_root):
            for fn in files:
                if fn.startswith(review_prefix) and fn.endswith((".json", ".md")):
                    review_files.append(os.path.join(_dirpath, fn))

    if review_files:
        detail = "已有审校记录"
        for path in review_files:
            if path.endswith(".json"):
                try:
                    import json
                    with open(path, "r", encoding="utf-8") as f:
                        score = json.load(f)
                    total = score.get("total_score")
                    if total is not None:
                        detail = f"已有审校评分 {total}"
                        break
                except Exception:
                    detail = "已有审校记录（评分文件无法解析）"
        checks.append(_check("review_status", "审校状态", "pass", detail))
    else:
        checks.append(_check(
            "review_status", "审校状态", "warn",
            "未发现本章审校/质量评分记录"))
        warnings.append({
            "code": "unreviewed_chapter",
            "message": "本章尚未审校（无质量评分记录），继续发布会要求二次确认",
        })

    # 6) 序号连续性
    max_no = _max_chapter_no(project_dir, vol)
    if max_no and ch > max_no + 1:
        checks.append(_check(
            "chapter_seq", "章节序号", "warn", f"当前第{ch}章，本卷已落盘至第{max_no}章，存在跳号"))
        warnings.append({
            "code": "chapter_seq_gap",
            "message": f"本卷已落盘至第{max_no}章，本次第{ch}章跳号",
        })
    else:
        checks.append(_check("chapter_seq", "章节序号", "pass", f"本卷已落盘至第{max_no}章"))

    # 7) 重复提交（站内已收录同一 vol/ch）
    if existing_chapters:
        dup = [c for c in existing_chapters if c.get("vol") == vol and c.get("ch") == ch]
        if dup:
            checks.append(_check(
                "duplicate_chapter", "重复章节", "fail", f"卷{vol} 第{ch}章 已被收录"))
            blocking.append({"code": "duplicate_chapter", "message": "该章已发布过，应走重发而非首次发布"})
        else:
            checks.append(_check("duplicate_chapter", "重复章节", "pass", "未发现同章记录"))

    return {
        "platform": platform,
        "platform_name": rule["name"],
        "vol": vol,
        "ch": ch,
        "title": title,
        "effective_words": effective,
        "raw_chars": raw,
        "platform_range": {"min": rule["min"], "max": rule["max"], "best": rule["best"]},
        "internal_quality_line": INTERNAL_QUALITY_MIN,
        "pass": not blocking,
        "blocking": blocking,
        "warnings": warnings,
        "checks": checks,
        "disclaimer": DISCLAIMER,
        "rules_source": "项目内置规则，未与平台官方文档核对",
    }
