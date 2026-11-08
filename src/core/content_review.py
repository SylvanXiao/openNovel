# -*- coding: utf-8 -*-
"""商用合规底座②：本地内容审核引擎。

仅做本地规则匹配（关键词 + 变体归一），供发布链路上架 / 章节发布 / 作品编辑 / 评论
调用。命中返回类别级提示，不暴露具体词表内容；商用扩展可替换为第三方审核服务。
"""
from __future__ import annotations

import re
import unicodedata
from typing import Dict, List, Tuple

# 违规类别与内置词表（通用违规内容；不含任何政治敏感词）
_BLOCKLIST: Dict[str, List[str]] = {
    "赌博": ["赌博", "博彩", "赌球", "赌场", "下注", "老虎机", "百家乐", "时时彩"],
    "诈骗": ["诈骗", "刷单", "兼职刷单", "跑分", "洗钱", "传销", "杀猪盘", "虚假投资",
             "代开发票", "办假证", "高利贷", "套路贷", "裸贷"],
    "色情": ["色情", "淫秽", "情色", "裸聊", "招嫖", "约炮", "援交", "卖淫", "嫖娼",
             "成人影片", "av资源", "福利姬"],
    "暴力": ["杀人", "分尸", "恐怖袭击", "炸弹制作", "枪支贩卖", "毒品", "冰毒", "摇头丸",
             "制毒", "售毒", "买枪", "雇凶"],
    "广告": ["加微信", "加v", "扫码", "返利", "兼职日结", "稳赚不赔", "内部渠道",
             "官方合作", "私聊获取", "客服微信"],
}

_NORM_RE = re.compile(r"[\s\u3000]+")

# 子串匹配的已知误伤：这些短语里含违规词，但不表达违规语义。
# - "感情色彩"/"情感色彩" 含"情色"
# - "以丹制毒"/"以丹炼毒" 为丹道设定里的炼丹用语，指以丹药炼毒，非制造毒品
_SAFE_PHRASES = ("感情色彩", "情感色彩", "以丹制毒", "以丹炼毒")


def _normalize(text: str) -> str:
    """归一化：全角转半角、去空白、转小写，用于宽松匹配。"""
    text = unicodedata.normalize("NFKC", text)
    text = _NORM_RE.sub("", text)
    return text.lower()


def review_text(text: str) -> Tuple[bool, List[str]]:
    """审核一段文本。返回 (是否通过, 命中类别列表)。"""
    if not text:
        return True, []
    t = _normalize(text)
    for phrase in _SAFE_PHRASES:
        t = t.replace(_normalize(phrase), "")
    hits: List[str] = []
    for category, words in _BLOCKLIST.items():
        for w in words:
            if w in t:
                hits.append(category)
                break
    return (not hits), hits


def review_book(title: str, intro: str = "", tags: List[str] | None = None) -> Tuple[bool, List[str]]:
    """审核作品上架信息（标题 / 简介 / 标签）。"""
    texts = [title, intro]
    if tags:
        texts.extend(tags)
    hits: List[str] = []
    for t in texts:
        ok, h = review_text(t)
        if not ok:
            hits.extend(h)
    # 去重保序
    seen: List[str] = []
    for h in hits:
        if h not in seen:
            seen.append(h)
    return (not seen), seen


def review_chapter(title: str, content: str = "") -> Tuple[bool, List[str]]:
    """审核章节（标题 + 正文）。"""
    return review_book(title, content)


def review_review(content: str) -> Tuple[bool, List[str]]:
    """审核书评。"""
    return review_text(content)
