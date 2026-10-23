# -*- coding: utf-8 -*-
"""
敏感词管理路由
可维护的敏感词库，支持增删改查和章节检测
"""
import os
import json
import logging
from typing import Optional, List, Dict

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from src.api.deps import project_manager, _validate_project_id, require_auth

router = APIRouter(tags=["敏感词管理"])

logger = logging.getLogger(__name__)


DEFAULT_SENSITIVE_WORDS = [
    "习近平", "毛泽东", "共产党",
    "做爱", "性爱",
    "杀人", "血腥",
    "毒品", "赌博",
]


def _get_sensitive_words_file(project_id: str) -> str:
    project_dir = os.path.join(project_manager.projects_root, project_id)
    return os.path.join(project_dir, "敏感词库.json")


def _load_words(project_id: str) -> List[str]:
    filepath = _get_sensitive_words_file(project_id)
    if not os.path.exists(filepath):
        return DEFAULT_SENSITIVE_WORDS.copy()
    with open(filepath, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return data.get("words", [])


def _save_words(project_id: str, words: List[str]):
    filepath = _get_sensitive_words_file(project_id)
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump({"words": words}, f, ensure_ascii=False, indent=2)


@router.get("/projects/{project_id}/sensitive-words")
async def list_sensitive_words(project_id: str, user: dict = Depends(require_auth)):
    project_id = _validate_project_id(project_id)
    words = _load_words(project_id)
    return {"success": True, "words": words, "count": len(words)}


@router.post("/projects/{project_id}/sensitive-words")
async def add_sensitive_words(project_id: str, body: dict, user: dict = Depends(require_auth)):
    project_id = _validate_project_id(project_id)
    new_words = body.get("words", [])
    if not new_words:
        raise HTTPException(status_code=400, detail="缺少words参数")
    words = _load_words(project_id)
    added = []
    for word in new_words:
        if word not in words:
            words.append(word)
            added.append(word)
    _save_words(project_id, words)
    return {"success": True, "added": added, "total": len(words)}


@router.delete("/projects/{project_id}/sensitive-words/{word}")
async def delete_sensitive_word(project_id: str, word: str, user: dict = Depends(require_auth)):
    project_id = _validate_project_id(project_id)
    words = _load_words(project_id)
    if word in words:
        words.remove(word)
        _save_words(project_id, words)
        return {"success": True, "message": f"已删除：{word}"}
    raise HTTPException(status_code=404, detail="敏感词不存在")


@router.post("/projects/{project_id}/sensitive-words/check")
async def check_sensitive_words(project_id: str, body: dict, user: dict = Depends(require_auth)):
    project_id = _validate_project_id(project_id)
    content = body.get("content", "")
    if not content:
        raise HTTPException(status_code=400, detail="缺少content参数")
    words = _load_words(project_id)
    found = []
    for word in words:
        count = content.count(word)
        if count > 0:
            found.append({"word": word, "count": count})
    found.sort(key=lambda x: x["count"], reverse=True)
    return {
        "success": True,
        "content_length": len(content),
        "sensitive_found": len(found),
        "matches": found,
        "passed": len(found) == 0,
    }
