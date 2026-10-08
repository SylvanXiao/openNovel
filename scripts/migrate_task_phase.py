# -*- coding: utf-8 -*-
"""列出 tasks 全部 phase 值并归一化到 TaskPhase 枚举"""
import json, sqlite3, os, collections

DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data", "opennovel.db")
conn = sqlite3.connect(DB_PATH, timeout=15)
conn.execute("PRAGMA journal_mode=WAL")
conn.execute("PRAGMA busy_timeout=15000")
rows = conn.execute(
    "SELECT key, value FROM platform_kv WHERE namespace='tasks'").fetchall()

VALID = {"设定", "世界观", "大纲", "人物", "章节", "审校", "连载", "复盘"}
MAPPING = {
    "大纲规划": "大纲",
    "角色设计": "人物",
    "角色设定": "人物",
    "世界观设定": "世界观",
    "世界观构建": "世界观",
    "灵感": "设定",
    "章节创作": "章节",
    "章节生成": "章节",
    "审校润色": "审校",
    "连载发布": "连载",
    "复盘总结": "复盘",
    "设定完善": "设定",
}

counts = collections.Counter()
changed = 0
for key, value in rows:
    try:
        obj = json.loads(value)
    except (json.JSONDecodeError, TypeError):
        continue
    if not isinstance(obj, dict):
        continue
    ph = obj.get("phase")
    counts[ph] += 1
    if ph not in VALID and ph in MAPPING:
        obj["phase"] = MAPPING[ph]
        conn.execute(
            "UPDATE platform_kv SET value=?, updated_at=? WHERE namespace='tasks' AND key=?",
            (json.dumps(obj, ensure_ascii=False), "2026-10-08T00:00:00", key))
        changed += 1
conn.commit()
print("PHASES:", dict(counts))
print("MAPPED:", changed)
# 剩余非法值
remaining = []
for key, value in rows:
    try:
        obj = json.loads(value)
    except Exception:
        continue
    if isinstance(obj, dict) and obj.get("phase") not in VALID and obj.get("phase") not in MAPPING:
        remaining.append(obj.get("phase"))
print("STILL_INVALID:", set(remaining))
conn.close()
