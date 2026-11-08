"""创作日志：每次正文落盘写一条，供 /tracking/status.logs 展示真实创作节奏。

历史问题：TrackingManager.add_log() 从来没有调用方，日志表恒空，
`/tracking/status` 只能把「版本快照数」冒充成日志条数（source=version_records）。
这里补上真正的写入点：正文落盘（自动生成 / 手动保存 / 定时任务）各记一条。

存储位置是 tracking/落盘日志.json，与 TrackingManager 的 tracking/创作日志.json 分开：
后者是平台自己的日志表（要求 dict 结构），两者同名会把 TrackingManager 读崩。
"""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

LOG_DIR = "tracking"
# 不能叫「创作日志.json」：TrackingManager._load_data() 读的正是 tracking/创作日志.json，
# 且期望 {\"logs\": [...]} 的 dict；同名会把它写崩（AttributeError: 'list' has no 'get'）。
LOG_NAME = "落盘日志.json"
MAX_ENTRIES = 200


def creation_log_path(project_dir: str) -> str:
    return os.path.join(project_dir, LOG_DIR, LOG_NAME)


def append_creation_log(project_dir: str, *,
                        volume: int,
                        chapter: int,
                        title: str = "",
                        words: int = 0,
                        mode: str = "",
                        source: str = "",
                        extra: Optional[Dict[str, Any]] = None) -> bool:
    """追加一条创作日志。

    只做追加与裁剪，不读业务数据；任何异常都返回 False 但不抛出——
    日志写失败不能反过来把已经落盘的正文判成失败。
    """
    try:
        path = creation_log_path(project_dir)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        entries: List[dict] = []
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if isinstance(loaded, list):
                    entries = loaded
            except Exception:
                entries = []

        entry: Dict[str, Any] = {
            "time": datetime.now().isoformat(timespec="seconds"),
            "volume": volume,
            "chapter": chapter,
            "chapter_ref": f"卷{volume}-第{chapter:03d}章",
            "title": title or "",
            "words": int(words or 0),
            "mode": mode,
            "source": source,
        }
        if extra:
            entry.update(extra)
        entries.append(entry)
        entries = entries[-MAX_ENTRIES:]

        with open(path, "w", encoding="utf-8") as f:
            json.dump(entries, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:  # noqa: BLE001
        logger.warning("创作日志写入失败：%s", e)
        return False


def read_creation_log(project_dir: str) -> List[dict]:
    """读取创作日志；不存在/损坏返回空列表，由调用方决定回退口径。"""
    path = creation_log_path(project_dir)
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        return loaded if isinstance(loaded, list) else []
    except Exception:
        return []
