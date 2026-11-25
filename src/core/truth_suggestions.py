# -*- coding: utf-8 -*-
"""真相状态建议回填（人工确认队列）。

章节摘要里的 ``state_changes`` 目前是自由文本（``{character, change}``）。本模块把角色
变化抽成**待确认建议**进入队列；作者在界面逐条接受或驳回。除文字备注 ``known_info``
外，还会用词典 + 角色名匹配抽取结构化槽位（位置 / 道具 / 能力 / 关系），接受时按
"空可写、列表追加去重、关系不覆盖手写值"的原则落库。

硬约束（对应 PRD P0-2）：
- 不自动覆盖权威档案；接受前只读不写。
- 接受时备注去重追加进 ``known_info``；``location`` 仅在档案为空时写入；
  ``inventory / abilities`` 去重追加；``relationships`` 不删除、不覆盖已有手写关系。
- 交互记录（interactions）与情绪弧（emotional_arcs）从自由文本抽取可靠度低，本轮不自动
  建台账，情绪只保留在备注里。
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

# ── 结构化槽位词典：命中才入槽位，未命中的信息仍只留在文字备注里 ──────────────

# 地点（按从上到下顺序取首个命中；长词放前面避免子串误配）
_LOCATION_TERMS: List[str] = [
    "断绝峰", "审判堂", "万古丹域", "丹王殿", "藏书阁", "丹墟第三门", "丹心塔",
    "药阁", "丹堂", "丹墟", "丹塔", "丹房", "丹城", "丹域", "旧道",
]

# 道具 / 资源（入 inventory）
_ITEM_TERMS: List[str] = [
    "凝神丹残阵", "断裂令牌", "青云令", "融火录·残卷", "护心丹", "青玉佩",
    "通行令牌", "黑珠残片", "黑玉棋子", "残符", "林家旧印", "铜钥匙",
    "执炉印", "青藤锁", "残阵",
]

# 能力 / 传承（入 abilities）：只收明确的功法 / 传承 / 本命能力，泛称词不挂能力
_ABILITY_TERMS: List[str] = [
    "丹帝传承", "逆命火", "问心火", "本命丹火", "融火录", "火化寒凝",
    "丹炉虚影", "丹心",
]

# 关系立场判定（先匹配到的优先）；窗口内命中才归到该对象
_STANCE_RULES: List[tuple] = [
    ("敌对", ["敌对", "仇人", "梁子", "敌意", "对手", "背叛", "决裂", "争锋", "对峙"]),
    ("盟友/追随者", ["追随者", "盟友", "陪伴", "支持", "相助", "护短", "信任", "拥护", "外援"]),
    ("师徒", ["师徒", "师父", "弟子"]),
]

# 关系判定的邻近窗口（目标角色名前后各取的字符数）
_REL_WINDOW = 6


def _stance_in(text: str) -> str:
    for stance, keywords in _STANCE_RULES:
        if any(k in text for k in keywords):
            return stance
    return "关联"

_BOOK_TITLE_RE = re.compile(r"[《》]")


def _clean_term(text: str) -> str:
    return _BOOK_TITLE_RE.sub("", text or "").strip()


def _find_terms(text: str, terms: List[str]) -> List[str]:
    """按词典顺序去重命中，去掉书名号；被已收录长词包含的短词剔除；未命中返回空列表。"""
    out: List[str] = []
    for term in terms:
        clean = _clean_term(term)
        if clean not in text:
            continue
        if any(clean in existing or existing in clean for existing in out):
            continue
        out.append(clean)
    return out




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


def _extract_slots(change: str, character: str,
                   world_chars: Optional[Dict[str, Dict[str, Any]]],
                   project_dir: str) -> Dict[str, Any]:
    """从自由文本抽取结构化槽位；抽不到的槽位保持空，不编造。

    - location：词典命中的首个地点；
    - inventory / abilities：词典命中，去重；
    - relations：名册内其他角色名出现在文本中时，按立场词归类。
    """
    slots: Dict[str, Any] = {
        "location": None,
        "inventory": [],
        "abilities": [],
        "relations": [],
    }

    locations = _find_terms(change, _LOCATION_TERMS)
    if locations:
        slots["location"] = locations[0]

    slots["inventory"] = _find_terms(change, _ITEM_TERMS)
    slots["abilities"] = _find_terms(change, _ABILITY_TERMS)

    relations: List[Dict[str, str]] = []
    for other in (world_chars or {}).keys():
        if not other or other == character or other in _PLACEHOLDER:
            continue
        idx = change.find(other)
        if idx < 0:
            continue
        window = change[max(0, idx - _REL_WINDOW): idx + len(other) + _REL_WINDOW]
        stance = _stance_in(window)
        if stance == "关联":
            continue  # 纯提及不进关系台账，立场留给备注
        relations.append({"target": other, "stance": stance})
    slots["relations"] = relations
    return slots


def extract_from_summary(summary: Any,
                         world_chars: Optional[Dict[str, Dict[str, Any]]] = None,
                         project_dir: str = "") -> List[Dict[str, Any]]:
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
        slots = _extract_slots(change, character, world_chars, project_dir)
        out.append({
            "volume": volume,
            "chapter": chapter,
            "character": character,
            "field": "state_note",
            "value": change,
            "hints": _classify_hints(change),
            "slots": slots,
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
        for cand in extract_from_summary(summary, world_chars, project_dir):
            key = _suggestion_key(cand["volume"], cand["chapter"], cand["character"], cand["value"])
            if key in existing:
                continue  # 已入队（含已接受 / 已驳回），不复活、不重复
            world_char = world_chars.get(cand["character"])
            already = cand["value"] in _recorded_changes(cand["character"], world_char)
            now = datetime.now().isoformat()
            has_slots = any(cand["slots"].get(k) for k in ("location", "inventory", "abilities", "relations"))
            suggestion: Dict[str, Any] = {
                "id": uuid.uuid4().hex[:12],
                "key": key,
                "status": "already_recorded" if already else "pending",
                "confidence": "medium" if (cand["hints"] or has_slots) else "low",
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


def _build_state_updates(world_char: Optional[Dict[str, Any]],
                         slots: Dict[str, Any]) -> Dict[str, Any]:
    """根据槽位计算要写回的字段；不覆盖已有手写值。

    - location：档案已有位置时不写；
    - inventory / abilities：在现有列表基础上去重追加；
    - relationships：已有的关系条目不覆盖，只补缺失的对象。
    """
    updates: Dict[str, Any] = {}
    if not slots:
        return updates

    current_location = (world_char or {}).get("location") or ""
    if slots.get("location") and not current_location:
        updates["location"] = slots["location"]

    for list_key in ("inventory", "abilities"):
        current = list((world_char or {}).get(list_key) or [])
        merged = list(current)
        for item in slots.get(list_key) or []:
            if item and item not in merged:
                merged.append(item)
        if len(merged) != len(current):
            updates[list_key] = merged

    rels = dict((world_char or {}).get("relationships") or {})
    rel_changed = False
    for rel in slots.get("relations") or []:
        target = rel.get("target")
        stance = rel.get("stance")
        if target and target not in rels:
            rels[target] = stance
            rel_changed = True
    if rel_changed:
        updates["relationships"] = rels

    return updates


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

        slots = target.get("slots") or {}
        updates = _build_state_updates(world_char, slots)
        updates["known_info"] = known_info
        # 复用既有归一与落库接缝；已有手写字段不被覆盖，列表去重追加
        written = tm.update_character_state(character, **updates)

    target["status"] = "accepted" if action == "accept" else "rejected"
    target["resolved_at"] = datetime.now().isoformat()
    _save_queue(project_dir, queue)

    return {
        "success": True,
        "action": action,
        "suggestion": target,
        "written": written,
    }
