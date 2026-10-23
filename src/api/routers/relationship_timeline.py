# -*- coding: utf-8 -*-
"""
角色关系图谱与故事时间线路由
"""
import os
import json
import logging
from typing import Optional, List, Dict
from datetime import datetime

from fastapi import APIRouter, HTTPException, Depends

from src.api.deps import project_manager, _validate_project_id, require_auth

router = APIRouter(tags=["关系与时间线"])

logger = logging.getLogger(__name__)


# ═══════════════ 角色关系图谱 ═══════════════

@router.get("/projects/{project_id}/relationship-map")
async def get_relationship_map(project_id: str, user: dict = Depends(require_auth)):
    """获取角色关系图谱"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    rel_file = os.path.join(project_dir, "关系图谱.json")
    
    if not os.path.exists(rel_file):
        # 返回默认示例
        return {
            "success": True,
            "has_map": False,
            "nodes": [
                {"id": 1, "name": "主角", "type": "protagonist"},
                {"id": 2, "name": "女主", "type": "heroine"},
                {"id": 3, "name": "反派", "type": "antagonist"},
            ],
            "edges": [
                {"source": 1, "target": 2, "type": "love"},
                {"source": 1, "target": 3, "type": "enemy"},
            ],
        }
    
    with open(rel_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    return {
        "success": True,
        "has_map": True,
        **data,
    }


@router.post("/projects/{project_id}/relationship-map")
async def save_relationship_map(project_id: str, body: dict, user: dict = Depends(require_auth)):
    """保存角色关系图谱"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    rel_file = os.path.join(project_dir, "关系图谱.json")
    with open(rel_file, 'w', encoding='utf-8') as f:
        json.dump(body, f, ensure_ascii=False, indent=2)
    
    return {"success": True, "message": "关系图谱已保存"}


# ═══════════════ 故事时间线 ═══════════════

@router.get("/projects/{project_id}/story-timeline")
async def get_story_timeline(project_id: str, user: dict = Depends(require_auth)):
    """获取故事时间线"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    timeline_file = os.path.join(project_dir, "故事时间线.json")
    
    if not os.path.exists(timeline_file):
        return {
            "success": True,
            "has_timeline": False,
            "events": [],
        }
    
    with open(timeline_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    return {
        "success": True,
        "has_timeline": True,
        **data,
    }


@router.post("/projects/{project_id}/story-timeline")
async def add_timeline_event(project_id: str, body: dict, user: dict = Depends(require_auth)):
    """添加时间线事件"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    timeline_file = os.path.join(project_dir, "故事时间线.json")
    
    events = []
    if os.path.exists(timeline_file):
        with open(timeline_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            events = data.get("events", [])
    
    new_event = {
        "id": len(events) + 1,
        "chapter": body.get("chapter", ""),
        "time": body.get("time", ""),
        "event": body.get("event", ""),
        "characters": body.get("characters", []),
    }
    events.append(new_event)
    
    with open(timeline_file, 'w', encoding='utf-8') as f:
        json.dump({"events": events}, f, ensure_ascii=False, indent=2)
    
    return {
        "success": True,
        "event": new_event,
        "total_events": len(events),
    }


@router.delete("/projects/{project_id}/story-timeline/{event_id}")
async def delete_timeline_event(project_id: str, event_id: int, user: dict = Depends(require_auth)):
    """删除时间线事件"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    timeline_file = os.path.join(project_dir, "故事时间线.json")
    
    with open(timeline_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    events = [e for e in data.get("events", []) if e.get("id") != event_id]
    data["events"] = events
    
    with open(timeline_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    
    return {"success": True, "message": "事件已删除"}
