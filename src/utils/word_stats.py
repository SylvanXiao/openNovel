# -*- coding: utf-8 -*-
"""项目正文字数统计（唯一口径）

全系统只在这里计算"一章多少字"：
- `/dashboard` 的 total_words 与逐章 words
- `/progress` 的 current_words
- 写作落盘后的 project.json 对账

口径固定为 `count_effective_chars`：汉字 + 中文标点 + 英文/数字 token，
不计空白与半角标点，与 F13/F17 的 `word_count` 完全一致。
"""
import os
import re
from typing import Any, Dict, List

from src.utils.output_cleaner import count_effective_chars
from src.utils.chapter_titles import extract_chapter_title


def _parse_int(s: str) -> int:
    digits = re.sub(r"\D", "", s or "")
    return int(digits) if digits else 0


_CN_NUM = r"[0-9一二三四五六七八九十百千零]+"
_TITLE_HEAD_RE = re.compile(rf"^第{_CN_NUM}卷\s*第{_CN_NUM}章|^第{_CN_NUM}章")
_MD_PREFIX_RE = re.compile(r"^#{1,6}\s*")


def strip_chapter_title_line(content: str) -> str:
    """去掉落盘文件首部的章节标题行（如 `# 第021章 残符断名`）。

    auto-chapter / /truth/regenerate 统计的是"正文"，不含标题行；
    扫描若含标题行，同一章会多算 5–8 字，与摘要 word_count 对不上。
    """
    if not content:
        return content
    lines = content.split("\n")
    for i, ln in enumerate(lines[:3]):
        s = ln.strip()
        if not s or s == "---":
            continue
        text = _MD_PREFIX_RE.sub("", s).strip()
        if _TITLE_HEAD_RE.match(text):
            return "\n".join(lines[:i] + lines[i + 1:])
        break  # 首行不是标题结构（正文首段），不再往后找
    return content


def scan_chapter_words(proj_root: str) -> Dict[str, Any]:
    """扫描 章节/卷N/第NNN章.md，按有效字数统计。

    返回 {"chapters": [{volume, chapter, title, words, file, mtime}], "total_words": int}
    按 (volume, chapter) 排序。
    """
    chapters_dir = os.path.join(proj_root, "章节")
    chapters: List[Dict[str, Any]] = []
    if not os.path.isdir(chapters_dir):
        return {"chapters": [], "total_words": 0}

    for vol_name in sorted(os.listdir(chapters_dir)):
        vol_dir = os.path.join(chapters_dir, vol_name)
        if not os.path.isdir(vol_dir):
            continue
        for fname in sorted(os.listdir(vol_dir)):
            if not fname.endswith(".md"):
                continue
            fpath = os.path.join(vol_dir, fname)
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    content = f.read()
            except Exception:
                continue
            words = count_effective_chars(strip_chapter_title_line(content))
            title = extract_chapter_title(content) or fname.replace(".md", "")
            chapters.append({
                "volume": _parse_int(vol_name),
                "chapter": _parse_int(fname),
                "title": title,
                "words": words,
                "file": fname,
                "mtime": os.path.getmtime(fpath),
            })

    chapters.sort(key=lambda x: (x["volume"], x["chapter"]))
    return {"chapters": chapters, "total_words": sum(c["words"] for c in chapters)}
