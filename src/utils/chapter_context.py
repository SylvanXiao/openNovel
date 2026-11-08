# -*- coding: utf-8 -*-
"""写作上下文构建：上一章摘要 / 人物与关系 / 世界观 / 未回收伏笔。

存在的理由：`/auto-chapter` 此前只把 outline 交给「笔墨」，上下文依赖 Agent 自身的
memory_manager（平台级单例，取不到具体项目文件）。实测第 25 章（dry_run）写出
「宗门广场·丹道比试」——与第 24 章结尾的丹心塔碑前毫无关系。定时任务「章节」阶段
复用 auto_chapter 后，每天都会产出一章这种跑偏正文，所以上下文必须由调用方显式注入。

这里做成唯一实现，`/chapter-context` 接口与自动续写共用，避免再出现"同一份数据两套实现"。
"""
import json
import logging
import os
import re
from typing import Dict, Tuple

logger = logging.getLogger(__name__)


def _read_text(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def build_previous_summary(project_dir: str, volume: int, chapter: int) -> Tuple[str, str]:
    """返回 (前情文本, 来源)。来源：summary / tail / none。"""
    previous_summary = ""
    previous_source = "none"
    prev_chapter = chapter - 1
    if prev_chapter < 1:
        return "", "none"

    summary_file = os.path.join(project_dir, "tracking", "chapter_summaries.json")
    if os.path.exists(summary_file):
        try:
            with open(summary_file, "r", encoding="utf-8") as f:
                summaries = json.load(f).get("summaries", [])
            for s in summaries:
                if (int(s.get("chapter", -1)) == prev_chapter
                        and int(s.get("volume", volume)) == volume):
                    events = s.get("key_events") or []
                    hooks = s.get("hooks_planted") or []
                    if events:
                        previous_summary = "；".join(str(e) for e in events)
                        if hooks:
                            previous_summary += "。埋下的钩子：" + "；".join(str(h) for h in hooks)
                        previous_source = "summary"
                    break
        except Exception as e:
            # 不静默吞异常：失败会表现为"没有摘要、退回正文尾部"，
            # 排查时分不清数据缺失还是代码报错（曾因函数内 import json 遮蔽全局名而长期失败）
            logger.warning("读取章节摘要失败 prev=%s err=%s: %s", prev_chapter, type(e).__name__, e)
            previous_summary, previous_source = "", "none"

    if not previous_summary:
        volume_dir = os.path.join(project_dir, "章节", f"卷{volume}")
        if os.path.isdir(volume_dir):
            for fn in os.listdir(volume_dir):
                if not fn.endswith(".md"):
                    continue
                if re.match(rf"第{prev_chapter:03d}章", fn):
                    content = _read_text(os.path.join(volume_dir, fn))
                    previous_summary = ("...\n" + content[-500:]) if len(content) > 500 else content
                    previous_source = "tail"
                    break
    return previous_summary, previous_source


def build_character_info(project_dir: str, limit: int = 20) -> str:
    path = os.path.join(project_dir, "tracking", "current_state.json")
    if not os.path.exists(path):
        return ""
    try:
        data = json.loads(_read_text(path))
    except Exception as e:
        logger.warning("读取世界状态失败: %s", e)
        return ""
    chars = data.get("characters") or {}
    if not isinstance(chars, dict):
        return ""
    lines = []
    for name, spec in list(chars.items())[:limit]:
        spec = spec or {}
        bits = [name]
        if spec.get("status"):
            bits.append(f"状态：{spec['status']}")
        if spec.get("location"):
            bits.append(f"所在：{spec['location']}")
        rel = spec.get("relationships") or {}
        if isinstance(rel, dict) and rel:
            bits.append("关系：" + "、".join(f"{k}（{v}）" for k, v in list(rel.items())[:5]))
        lines.append("；".join(bits))
    return "\n".join(f"- {line}" for line in lines)


def build_world_info(project_dir: str, limit: int = 1200) -> str:
    parts = []
    manual = os.path.join(project_dir, "创作资料", "世界观手册.md")
    if os.path.exists(manual):
        parts.append(_read_text(manual).strip()[:limit])
    state_file = os.path.join(project_dir, "tracking", "current_state.json")
    if os.path.exists(state_file):
        try:
            state = json.loads(_read_text(state_file))
        except Exception as e:
            logger.warning("读取世界状态失败: %s", e)
            state = {}
        if state.get("world_time"):
            parts.append(f"当前时间：{state['world_time']}")
        if state.get("world_location"):
            parts.append(f"当前地点：{state['world_location']}")
        events = state.get("major_events") or []
        if events:
            parts.append("近期大事：" + "；".join(str(e) for e in events[-5:]))
    return "\n".join(parts)


def build_unresolved_foreshadows(project_dir: str, limit: int = 5) -> str:
    path = os.path.join(project_dir, "foreshadowing", "foreshadowings.json")
    if not os.path.exists(path):
        return ""
    try:
        items = (json.loads(_read_text(path)) or {}).get("items") or []
    except Exception as e:
        logger.warning("读取伏笔失败: %s", e)
        return ""
    open_items = [i for i in items if i.get("status") == "planted"]
    if not open_items:
        return ""
    open_items.sort(key=lambda i: -int(i.get("importance") or 0))
    return "\n".join(
        f"- {i.get('description')}（第{i.get('planted_chapter')}章埋）" for i in open_items[:limit]
    )


def build_writing_context(project_dir: str, volume: int, chapter: int) -> Dict[str, str]:
    previous_summary, previous_source = build_previous_summary(project_dir, volume, chapter)
    return {
        "previous_summary": previous_summary,
        "previous_source": previous_source,
        "character_info": build_character_info(project_dir),
        "world_info": build_world_info(project_dir),
        "foreshadows": build_unresolved_foreshadows(project_dir),
    }
