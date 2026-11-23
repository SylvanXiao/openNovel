# -*- coding: utf-8 -*-
"""真相状态建议回填（人工确认队列）。

章节摘要里的 ``state_changes`` 目前是自由文本（``{character, change}``），没有可直接
落库的位置 / 道具 / 关系结构。本模块只做一件事：把摘要中提到的角色变化抽成**待确认
建议**，进入队列；作者在界面逐条接受或驳回。

硬约束（对应 PRD P0-2）：
- 不自动覆盖权威档案；接受前只读不写。
- 接受时只把备注追加进角色 ``known_info``（去重），不覆盖 location / inventory /
  relationships / abilities 等手写字段。
- 结构化的位置 / 道具 / 关系 / 交互 / 情绪弧本轮只打启发式标签（hints），不自动写库，
  留待后续结构化链路。
- 已记录到档案的变化不重复入队；已接受 / 驳回的条目不被刷新复活。
"""
import os
import re
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from src.utils.atomic_io import atomic_write_json

QUEUE_FILE = "真相建议队列.json"

# 启发式线索标签：仅用于提示人工判断，不作为自动写库依据
_HINT_RULES: List[tuple] = [
    ("injury", ["受伤", "伤势", "重伤", "负伤", "中毒", "昏迷", "衣袍破损", "身体状况不佳"]),
    ("item", ["获得", "得到", "缴获", "拾取", "令牌", "丹药", "传承", "残阵", "宝物", "法器", "丹火"]),
    ("relation", ["追随者", "盟友", "敌对", "仇人", "师徒", "陪伴", "支持", "背叛", "立场"]),
    ("emotion", ["心境", "性格", "情绪", "坚定", "隐忍", "决绝", "愤怒", "恐惧", "心境"]),
]

# 非实体 / 占位写法，不生成建议
_PLACEHOLDER = {"", "主角", "女主", "反派", "众人", "大家", "宗门", "青云宗"}


def _queue_path(project_dir: str) -> str:
    return os.path.join(project_dir, "tracking", QUEUE_FILE)


def _load_queue(project_dir: str) -> Dict[str, Any]:
    path = _queue_path(project_dir)
    if not os.path.exists(path):
        return {"suggestions": []}
    try:
        import json
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("suggestions"), list):
            return data
    except Exception:
        pass
    return {"suggestions": []}


def _save_queue(project_dir: str, data: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(_queue_path(project_dir)), exist_ok=True)
    atomic_write_json(_queue_path(project_dir), data)


def _classify_hints(change: str) -> List[str]:
    hints: List[str] = []
    for label, keywords in _HINT_RULES:
        if any(k in change for k in keywords):
            hints.append(label)
    return hints


def _recorded_changes(character: str, world_char: Optional[Dict[str, Any]]) -> List[str]:
    if not world_char:
        return []
    info = world_char.get("known_info") or []
    return [str(x) for x in info if isinstance(x, str)]


def _suggestion_key(volume: int, chapter: int, character: str, change: str) -> str:
    return f"{volume}:{chapter}:{character}:{change}"


def extract_from_summary(summary: Any) -> List[Dict[str, Any]]:
    """从一条章节摘要抽取候选建议（未入队，纯解析）。"""
    volume = getattr(summary, "volume", 1)
    chapter = getattr(summary, "chapter", 0)
    raw_changes = getattr(summary, "state_changes", []) or []
    out: List[Dict[str, Any]] = []
    for item in raw_changes:
        if not isinstance(item, dict):
            continue
        character = str(item.get("character") or item.get("name") or "").strip()
        change = str(item.get("change") or item.get("value") or "").strip()
        if not character or not change or character in _PLACEHOLDER:
            continue
        out.append({
            "volume": volume,
            "chapter": chapter,
            "character": character,
            "field": "state_note",
            "value": change,
            "hints": _classify_hints(change),
            "source": "summary.state_changes",
        })
    return out


def refresh_suggestions(project_dir: str, tm: Any) -> Dict[str, Any]:
    """扫描全部章节摘要，把未入队的候选补进待确认队列。

    返回 ``{added, pending, total}``；不写角色权威档案。
    """
    queue = _load_queue(project_dir)
    existing: Dict[str, Dict[str, Any]] = {}
    for s in queue["suggestions"]:
        existing[s["key"]] = s

    world_chars = dict(getattr(getattr(tm, "world_state", None), "characters", {}) or {})
    added = 0

    summaries = list(getattr(tm, "chapter_summaries", []) or [])
    for summary in summaries:
        for cand in extract_from_summary(summary):
            key = _suggestion_key(cand["volume"], cand["chapter"], cand["character"], cand["value"])
            if key in existing:
                continue  # 已入队（含已接受 / 已驳回），不复活、不重复
            world_char = world_chars.get(cand["character"])
            already = cand["value"] in _recorded_changes(cand["character"], world_char)
            now = datetime.now().isoformat()
            suggestion: Dict[str, Any] = {
                "id": uuid.uuid4().hex[:12],
                "key": key,
                "status": "already_recorded" if already else "pending",
                "confidence": "medium" if cand["hints"] else "low",
                "current_value": world_char.get("status", "") if world_char else "",
                "created_at": now,
                "resolved_at": "",
                **cand,
            }
            queue["suggestions"].append(suggestion)
            existing[key] = suggestion
            if not already:
                added += 1

    _save_queue(project_dir, queue)
    pending = sum(1 for s in queue["suggestions"] if s["status"] == "pending")
    return {"added": added, "pending": pending, "total": len(queue["suggestions"])}


def list_suggestions(project_dir: str, status: Optional[str] = None) -> List[Dict[str, Any]]:
    queue = _load_queue(project_dir)
    items = queue["suggestions"]
    if status:
        items = [s for s in items if s["status"] == status]
    return items


def resolve_suggestion(project_dir: str, tm: Any, suggestion_id: str,
                       action: str) -> Dict[str, Any]:
    """接受或驳回一条建议。

    - accept：把变更备注去重追加进角色 ``known_info``；不覆盖其他档案字段。
    - reject：仅标记驳回，不写档案。
    """
    if action not in ("accept", "reject"):
        raise ValueError("action 必须是 accept 或 reject")

    queue = _load_queue(project_dir)
    target = next((s for s in queue["suggestions"] if s["id"] == suggestion_id), None)
    if target is None:
        raise KeyError("建议不存在")
    if target["status"] in ("accepted", "rejected"):
        return {"success": False, "reason": "该建议已处理，不能重复操作", "suggestion": target}

    written: Dict[str, Any] = {}
    if action == "accept":
        character = target["character"]
        world_char = (
            dict(getattr(getattr(tm, "world_state", None), "characters", {}) or {})
            .get(character)
        )
        known_info = list(world_char.get("known_info") or []) if world_char else []
        if target["value"] not in known_info:
            known_info.append(target["value"])
        # 复用既有归一与落库接缝；只回写 known_info，其余字段保持原值
        written = tm.update_character_state(character, known_info=known_info)

    target["status"] = "accepted" if action == "accept" else "rejected"
    target["resolved_at"] = datetime.now().isoformat()
    _save_queue(project_dir, queue)

    return {
        "success": True,
        "action": action,
        "suggestion": target,
        "written": written,
    }
