# -*- coding: utf-8 -*-
"""
角色关系守卫（F12）

项目级 `relationships.json` 定义「人物 → 允许称呼 / 禁用称呼 / 关系」，
输出侧做确定性扫描。语义层只标记、不改写正文（作家主权）。
"""
import json
import os
import re
from typing import Dict, List

RELATIONSHIP_FILE = "relationships.json"

# 禁用称呼被视为「呼语」的边界（后接逗号/冒号/句末/引号）
_APPELLATIVE_TAIL = r"\s*[，,：:。！？!?\"”'’]"


def load_relationships(project_dir: str) -> Dict:
    """读取项目关系表；缺失或损坏时返回空 dict（不阻断写作）。"""
    path = os.path.join(project_dir, RELATIONSHIP_FILE)
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def collect_foreign_names(projects_root: str, current_project_id: str,
                         legal_names) -> List[str]:
    """
    收集其他项目的人物名（用于串名检测）。

    历史问题：模型会输出别的项目的主角名（如把林渊写成萧远行），
    落盘后成为整章的错名。这里只在「本项目不认识」的名字上报警。
    """
    legal = set(legal_names or [])
    found: List[str] = []
    if not os.path.isdir(projects_root):
        return found
    for dirname in os.listdir(projects_root):
        if dirname == current_project_id:
            continue
        path = os.path.join(projects_root, dirname, "names.json")
        if not os.path.exists(path):
            continue
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        for value in data.values():
            if isinstance(value, str) and len(value) >= 2 \
                    and value not in legal and value not in found:
                found.append(value)
    return found


def check_name_drift(text: str, foreign_names: List[str]) -> List[Dict]:
    """检测正文中出现其他项目的人物名（错名），每个名字只报一次。"""
    issues: List[Dict] = []
    if not text or not foreign_names:
        return issues
    for name in foreign_names:
        m = re.search(re.escape(name), text)
        if not m:
            continue
        issues.append({
            "type": "name_drift",
            "detail": f"正文出现其他项目的人物名「{name}」，请核对是否为错名",
            "context": text[max(0, m.start() - 30):m.start() + len(name) + 30].strip(),
        })
    return issues


def check_semantic_issues(text: str, relationships: Dict) -> List[Dict]:
    """
    扫描称呼违规。

    命中条件（同时满足，控制误杀）：
    1. 禁用词以「呼语」形态出现（后接标点/引号），排除"他姐姐当年"这类叙述；
    2. 同一段落内出现被称呼对象的名字。

    返回 [{"type": "address_violation", "detail": ..., "context": ...}]
    """
    issues: List[Dict] = []
    if not text or not relationships:
        return issues

    paragraphs = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    for paragraph in paragraphs:
        for speaker, spec in relationships.items():
            relations = (spec or {}).get("relations") or {}
            if not isinstance(relations, dict):
                continue
            for target, rel in relations.items():
                if not isinstance(rel, dict):
                    continue
                for bad in rel.get("forbidden") or []:
                    pattern = re.escape(bad) + _APPELLATIVE_TAIL
                    # 说话人或被称呼对象需在段内（呼语通常发生在其面前）
                    if target not in paragraph and speaker not in paragraph:
                        continue
                    m = re.search(pattern, paragraph)
                    if not m:
                        continue
                    allowed = "/".join(rel.get("allowed") or []) or "按人物关系"
                    issues.append({
                        "type": "address_violation",
                        "detail": (
                            f"{speaker} 对 {target} 使用禁用称呼「{bad}」"
                            f"（关系：{rel.get('relation', '未定义')}，建议：{allowed}）"
                        ),
                        "context": paragraph[max(0, m.start() - 30):m.start() + len(bad) + 30].strip(),
                    })
                    break
    return issues
