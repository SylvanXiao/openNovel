# -*- coding: utf-8 -*-
"""角色实体名归一

摘要/正文里抽出来的"角色"并不都是人物：有群体泛称（众弟子）、环境代称
（灰影、声音）、模板占位（出场角色1）、带括注的别名（苏晋元（仅提及））。
这里给出唯一入口，供所有写入角色表的地方调用，避免每章新增假实体。
"""
import json
import os
import re
from typing import Dict, List, Optional

# 明确不可能独立成人名的词：群体、泛称、环境代称、模板占位。
# 注意只匹配整名或明确前缀，不动"白须老者""守塔人"这类本书里的真角色。
GENERIC_EXACT = {
    "老者", "少年", "少女", "女子", "男子", "孩童", "众人", "人群",
    "声音", "残念", "身影", "黑影", "灰影", "暗影", "虚影", "暗处",
    "所有人", "其他人", "有人",
}

GENERIC_PATTERNS = [
    r"^出场角色",          # 模板占位：出场角色1、出场角色2
    r"^角色\s*\d+",
    r"^\d+\s*号",
    r"^众[人弟子生长]",
    r"^某[人弟子长老]",
    r"^[内外]门长老",      # 外门长老A / 内门长老
    r"^灰袍", r"^黑袍", r"^白袍", r"^斗篷", r"^蒙面",
    r"看守者$",            # 丹心塔看守者（声音）
    r"们$",                # 众弟子们
]

_BRACKET_RE = re.compile(r"[（(【\[].*?[）)】\]]")
_PUNCT_RE = re.compile(r"[，。！？、；：\"'“”‘’《》<>]")


def strip_annotation(name: str) -> str:
    """去掉括注：'苏晋元（仅提及）' -> '苏晋元'"""
    return _BRACKET_RE.sub("", name or "").strip()


def clean_character_name(name: str) -> str:
    """只做字面清洗（去括注/空白/标点符号），不判泛称。"""
    if not name:
        return ""
    return strip_annotation(str(name)).strip().strip("·-—_ ").strip()


def normalize_character_name(name: str) -> Optional[str]:
    """返回规范角色名；判定为泛称/占位/无效时返回 None。"""
    n = clean_character_name(name)
    if not n or len(n) < 2:
        return None
    if _PUNCT_RE.search(n):
        return None
    if n in GENERIC_EXACT:
        return None
    for pat in GENERIC_PATTERNS:
        if re.search(pat, n):
            return None
    # 纯数字、纯英文缩写不算人名
    if re.fullmatch(r"\d+", n):
        return None
    if n.startswith("的") or n.endswith("的"):
        return None
    return n


def load_alias_map(project_dir: str) -> Dict[str, str]:
    """读取 创作资料/角色别名.json：{"别名": "规范名"}。缺失或损坏返回空表。"""
    path = os.path.join(project_dir, "创作资料", "角色别名.json")
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return {str(k).strip(): str(v).strip()
                    for k, v in data.items() if k and v}
    except Exception:
        return {}
    return {}


def resolve_character_name(name: str, project_dir: str) -> Optional[str]:
    """归一（去括注）→ 别名登记豁免 → 过滤泛称 → 别名映射。

    登记豁免：作者显式写进 创作资料/角色别名.json 的名字（键为原名，值为规范名），
    视为"已确认的角色"，不再被泛称规则（如 ^灰袍 这类外观称呼）丢弃。
    这是"未揭示姓名的关键角色"唯一进表通道，未登记的外观称呼仍按原规则过滤。
    """
    raw = clean_character_name(name)
    if not raw or len(raw) < 2:
        return None
    aliases = load_alias_map(project_dir)
    if raw in aliases:
        return aliases[raw] or raw
    n = normalize_character_name(raw)
    if not n:
        return None
    return aliases.get(n, n)
