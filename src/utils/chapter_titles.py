# -*- coding: utf-8 -*-
"""
章节标题解析工具

统一 `GET /projects/{id}/chapters` 与 `GET /projects/{id}/dashboard`
两处标题解析口径：章节文件首行为纯文本标题行（如 "第一卷 第一章：丹毁流放，金光入洞"）
或 Markdown 标题（如 "# 第001章 青藤锁秘，丹房试火"）均视为有标题；
首行是正文长句 / 找不到标题结构时视为无标题（返回空字符串）。

修复背景：chapters 接口只识别 Markdown 标题导致全部报 has_title=false；
dashboard 把首行（含正文首段）直接当标题，导致第 4 章标题被解析成正文首句。
"""
import re

CN_NUM = r"[0-9一二三四五六七八九十百千零]+"
_TITLE_LINE = (
    rf"^第{CN_NUM}卷\s*第{CN_NUM}章[：:]\s*(.+)$",
    rf"^第{CN_NUM}卷\s*第{CN_NUM}章[\s]+[：:]?\s*(.+)$",
    rf"^第{CN_NUM}章[：:]\s*(.+)$",
    rf"^第{CN_NUM}章[\s]+[：:]?\s*(.+)$",
)
_HEADER_SCAN_LINES = 30  # 仅在文件头部扫描 Markdown 标题，避免把正文中的 # 当标题


def _match_title(text: str):
    """text 为去除 # 前缀后的行文本；命中标题结构返回标题，否则 None。"""
    for pat in _TITLE_LINE:
        m = re.match(pat, text)
        if m:
            return m.group(1).strip()
    return None


def extract_chapter_title(content: str) -> str:
    """
    从章节文件内容提取标题；提取不到返回空字符串（视为无标题）。

    优先级：
    1. 首行（允许 Markdown # 前缀）匹配 "第X卷 第X章：标题" / "第X章 标题"；
    2. 文件头部 _HEADER_SCAN_LINES 行内的 Markdown 标题（跳过 --- 元数据块）。
    """
    if not content:
        return ""
    lines = content.split("\n")

    # 1) 首行标题结构（纯文本或 Markdown；跳过空行与 --- 元数据分隔线）
    for ln in lines[:3]:
        if not ln.strip() or ln.strip() == "---":
            continue
        text = re.sub(r"^#{1,6}\s*", "", ln).strip()
        title = _match_title(text)
        if title:
            return title
        break  # 首行已处理；首行不是标题结构则不再看后续行（避免把正文当标题）

    # 2) 文件头部 Markdown 标题（跳过 --- 元数据块）
    body = content
    meta = re.search(r"^---\s*\n.*?\n---\s*\n", content, re.DOTALL)
    if meta:
        body = content[meta.end():]
    for i, ln in enumerate(body.split("\n")):
        if i >= _HEADER_SCAN_LINES:
            break
        m = re.match(r"^#{1,6}\s*(.+)$", ln)
        if not m:
            continue
        title = _match_title(m.group(1).strip())
        if title:
            return title
    return ""
