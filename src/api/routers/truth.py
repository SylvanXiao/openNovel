# -*- coding: utf-8 -*-
"""
设定一致性路由（从 main.py 按域拆分生成，勿手改头部）
"""
import sys
import os
import json
import re
import asyncio
import logging
from collections import OrderedDict
from datetime import datetime
from typing import Optional, Dict, Any, List

from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends, Request, Header
from fastapi.responses import StreamingResponse, JSONResponse
from pydantic import BaseModel

from src.core import (
    ProjectManager, ModelManager, WorkflowEngine,
    Phase, PhaseResult, CreationMode, ProjectStatus, MemoryManager,
    MediaGenerator, MediaError,
)
from src.api.deps import (
    project_manager, model_manager, media_generator,
    workflow_engine, agents, memory_managers,
    get_memory_manager, _validate_project_id, require_auth,
    get_tracking_manager, get_truth_manager,
)
from src.core.auth import (
    UserRegister, UserLogin, User,
    register_user, login_user, get_user_by_token, add_project_to_user,
)
from src.agents import (
    ShijianAgent, QingceAgent, RensheAgent, BimoAgent,
    JiaoshenAgent, KeyuanAgent, ShiliaoAgent,
)
from src.agents.bimo_agent import _SUMMARY_PLACEHOLDER_ITEMS
from src.core.truth_rebuild import rebuild_chapter_summary
from src.core import truth_suggestions
from src.utils.output_cleaner import count_effective_chars

router = APIRouter(tags=["设定一致性"])

class ChapterSummaryRequest(BaseModel):
    chapter: int
    volume: int = 1
    title: str = ""
    characters_appeared: List[str] = []
    key_events: List[str] = []
    state_changes: List[Dict[str, Any]] = []
    hooks_planted: List[str] = []
    hooks_resolved: List[str] = []
    word_count: int = 0

class WorldStateUpdate(BaseModel):
    world_time: Optional[str] = None
    world_location: Optional[str] = None
    major_events: Optional[List[str]] = None

class CharacterWorldState(BaseModel):
    name: str
    location: Optional[str] = None
    status: Optional[str] = None
    known_info: Optional[List[str]] = None
    inventory: Optional[List[str]] = None
    relationships: Optional[Dict[str, str]] = None
    abilities: Optional[List[str]] = None

class ResourceCreate(BaseModel):
    name: str
    resource_type: str
    owner: str
    quantity: int = 1
    unit: str = ""

class ResourceUpdate(BaseModel):
    resource_id: str
    change: int
    chapter: int
    reason: str

class InteractionCreate(BaseModel):
    characters: List[str]
    interaction_type: str
    chapter: int
    volume: int = 1
    context: str = ""
    outcome: str = ""
    information_exchanged: List[str] = []

class EmotionalArcCreate(BaseModel):
    character: str
    chapter: int
    volume: int = 1
    emotion: str
    intensity: int = 5
    trigger: str = ""
    expression: str = ""
    impact: str = ""

class RegenerateTruthRequest(BaseModel):
    """重新生成真相文件请求"""
    start_volume: Optional[int] = 1
    start_chapter: Optional[int] = 1
    max_chapters: Optional[int] = 0  # 0 表示处理全部

@router.get("/projects/{project_id}/truth/world-state")
async def get_world_state(project_id: str, user: dict = Depends(require_auth)):
    """获取世界当前状态"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    return {"world_state": tm.world_state.to_dict()}

@router.put("/projects/{project_id}/truth/world-state")
async def update_world_state(project_id: str, request: WorldStateUpdate, user: dict = Depends(require_auth)):
    """更新世界状态"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    update_data = {k: v for k, v in request.model_dump().items() if v is not None}
    tm.update_world_state(**update_data)
    return {"success": True, "world_state": tm.world_state.to_dict()}

@router.put("/projects/{project_id}/truth/character-state")
async def update_character_world_state(project_id: str, request: CharacterWorldState, user: dict = Depends(require_auth)):
    """更新角色在世界中的状态"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    update_data = {k: v for k, v in request.model_dump().items() 
                   if k != "name" and v is not None}
    state = tm.update_character_state(request.name, **update_data)
    return {"success": True, "character_state": state}

@router.get("/projects/{project_id}/truth/summaries")
async def list_chapter_summaries(project_id: str, user: dict = Depends(require_auth)):
    """列出所有章节摘要"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    return {
        "summaries": [s.to_dict() for s in tm.chapter_summaries],
        "total": len(tm.chapter_summaries)
    }

@router.get("/projects/{project_id}/truth/summaries/{volume}/{chapter}")
async def get_chapter_summary(project_id: str, volume: int, chapter: int, user: dict = Depends(require_auth)):
    """获取指定章节摘要"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    summary = tm.get_chapter_summary(volume, chapter)
    if not summary:
        raise HTTPException(status_code=404, detail="Summary not found")
    return {"summary": summary.to_dict()}

@router.post("/projects/{project_id}/truth/summaries")
async def add_chapter_summary(project_id: str, request: ChapterSummaryRequest, user: dict = Depends(require_auth)):
    """添加章节摘要"""
    project_id = _validate_project_id(project_id)
    from src.core.tracking_manager import ChapterSummary
    tm = get_truth_manager(project_id)
    summary = ChapterSummary(**request.model_dump())
    tm.add_chapter_summary(summary)
    return {"success": True, "summary": summary.to_dict()}

@router.get("/projects/{project_id}/truth/resources")
async def list_resources(project_id: str, user: dict = Depends(require_auth)):
    """列出所有资源"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    return {
        "resources": {k: v.to_dict() for k, v in tm.resources.items()},
        "statistics": {
            "total": len(tm.resources),
            "by_type": tm._count_resources_by_type(),
            "by_owner": tm._count_resources_by_owner()
        }
    }

@router.post("/projects/{project_id}/truth/resources")
async def create_resource(project_id: str, request: ResourceCreate, user: dict = Depends(require_auth)):
    """创建资源"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    resource = tm.add_resource(
        name=request.name,
        resource_type=request.resource_type,
        owner=request.owner,
        quantity=request.quantity,
        unit=request.unit
    )
    return {"success": True, "resource": resource.to_dict()}

@router.put("/projects/{project_id}/truth/resources/update")
async def update_resource(project_id: str, request: ResourceUpdate, user: dict = Depends(require_auth)):
    """更新资源数量"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    resource = tm.update_resource(
        rid=request.resource_id,
        change=request.change,
        chapter=request.chapter,
        reason=request.reason
    )
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found")
    return {"success": True, "resource": resource.to_dict()}

@router.get("/projects/{project_id}/truth/interactions")
async def list_interactions(project_id: str, user: dict = Depends(require_auth)):
    """列出所有角色交互"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    return {
        "interactions": [i.to_dict() for i in tm.interactions],
        "matrix": tm._build_interaction_matrix()
    }

@router.post("/projects/{project_id}/truth/interactions")
async def create_interaction(project_id: str, request: InteractionCreate, user: dict = Depends(require_auth)):
    """创建角色交互记录"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    interaction = tm.add_interaction(
        characters=request.characters,
        interaction_type=request.interaction_type,
        chapter=request.chapter,
        volume=request.volume,
        context=request.context,
        outcome=request.outcome,
        information_exchanged=request.information_exchanged
    )
    return {"success": True, "interaction": interaction.to_dict()}

@router.get("/projects/{project_id}/truth/interactions/character/{name}")
async def get_character_interactions(project_id: str, name: str, user: dict = Depends(require_auth)):
    """获取角色的所有交互"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    interactions = tm.get_interactions_for_character(name)
    return {"interactions": [i.to_dict() for i in interactions]}

@router.get("/projects/{project_id}/truth/emotional-arcs")
async def list_emotional_arcs(project_id: str, user: dict = Depends(require_auth)):
    """列出所有情感弧线"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    return {
        "arcs": [a.to_dict() for a in tm.emotional_arcs],
        "statistics": tm._get_emotion_stats()
    }

@router.post("/projects/{project_id}/truth/emotional-arcs")
async def create_emotional_arc(project_id: str, request: EmotionalArcCreate, user: dict = Depends(require_auth)):
    """创建情感弧线记录"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    arc = tm.add_emotional_arc(
        character=request.character,
        chapter=request.chapter,
        volume=request.volume,
        emotion=request.emotion,
        intensity=request.intensity,
        trigger=request.trigger,
        expression=request.expression,
        impact=request.impact
    )
    return {"success": True, "arc": arc.to_dict()}

@router.get("/projects/{project_id}/truth/emotional-arcs/character/{name}")
async def get_character_emotional_arcs(project_id: str, name: str, user: dict = Depends(require_auth)):
    """获取角色的情感弧线"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    arcs = tm.get_emotional_arcs_for_character(name)
    return {"arcs": [a.to_dict() for a in arcs]}

@router.post("/projects/{project_id}/truth/snapshots")
async def create_snapshot(project_id: str, chapter: int, volume: int = 1, user: dict = Depends(require_auth)):
    """创建状态快照"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    snapshot_file = tm.create_snapshot(chapter, volume)
    return {"success": True, "file": snapshot_file}

@router.get("/projects/{project_id}/truth/snapshots")
async def list_snapshots(project_id: str, user: dict = Depends(require_auth)):
    """列出所有快照"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    return {"snapshots": tm.list_snapshots()}

@router.get("/projects/{project_id}/truth/snapshots/{volume}/{chapter}")
async def get_snapshot(project_id: str, volume: int, chapter: int, user: dict = Depends(require_auth)):
    """获取指定章节的快照"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    snapshot = tm.load_snapshot(chapter, volume)
    if not snapshot:
        raise HTTPException(status_code=404, detail="Snapshot not found")
    return {"snapshot": snapshot}

@router.post("/projects/{project_id}/truth/snapshots/restore")
async def restore_snapshot(project_id: str, chapter: int, volume: int = 1, user: dict = Depends(require_auth)):
    """从快照恢复状态"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    success = tm.restore_from_snapshot(chapter, volume)
    if not success:
        raise HTTPException(status_code=404, detail="Snapshot not found")
    return {"success": True, "message": f"Restored to chapter {chapter}"}

@router.get("/projects/{project_id}/truth/status")
async def get_truth_status(project_id: str, user: dict = Depends(require_auth)):
    """获取完整的真相文件状态。

    world_state.characters 里混着 kind="职务" 的条目（掌教、长老），
    前端把整张表当"角色"渲染，于是两个职位出现在人物列表里。
    这里按 kind 拆成 characters / roles 两组，角色数只统计真正的角色。
    """
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    status = tm.get_full_status()

    ws = status.get("world_state") or {}
    entries = ws.get("characters") or {}
    chars, roles = {}, {}
    for name, v in entries.items():
        kind = str((v.get("kind") if isinstance(v, dict) else "") or "").strip()
        (roles if kind == "职务" else chars)[name] = v
    ws["characters"] = chars
    ws["roles"] = roles
    status["world_state"] = ws
    status["characters"] = {"total": len(chars), "names": list(chars.keys())}
    status["roles"] = {"total": len(roles), "names": list(roles.keys())}
    return status

@router.post("/projects/{project_id}/truth/regenerate")
async def regenerate_truth_files(project_id: str, request: RegenerateTruthRequest, user: dict = Depends(require_auth)):
    """
    重新生成真相文件数据
    
    遍历现有章节，生成摘要并更新世界状态
    """
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    project_dir = os.path.join(project_manager.projects_root, project_id)
    chapters_dir = os.path.join(project_dir, "章节")
    
    if not os.path.exists(chapters_dir):
        return {"success": False, "message": "没有找到章节目录"}
    
    tm = get_truth_manager(project_id)
    bimo_agent = agents.get("笔墨")
    
    if not bimo_agent:
        raise HTTPException(status_code=500, detail="笔墨Agent未初始化")
    
    processed = 0
    errors = []
    
    # 遍历章节目录
    for volume_name in sorted(os.listdir(chapters_dir)):
        if not volume_name.startswith("卷"):
            continue
        
        try:
            volume_num = int(volume_name.replace("卷", ""))
        except ValueError:
            continue
        
        if volume_num < request.start_volume:
            continue
        
        volume_path = os.path.join(chapters_dir, volume_name)
        if not os.path.isdir(volume_path):
            continue
        
        for chapter_file in sorted(os.listdir(volume_path)):
            if not chapter_file.endswith(".md"):
                continue
            
            try:
                # 解析章节号
                chapter_num = int(chapter_file.replace("第", "").replace("章.md", ""))
            except ValueError:
                continue
            
            # 检查是否在范围内
            if volume_num == request.start_volume and chapter_num < request.start_chapter:
                continue
            
            # 检查是否超过最大数量
            if request.max_chapters > 0 and processed >= request.max_chapters:
                break
            
            # 单章重建统一走 truth_rebuild：批量与"改稿后单章重建"共用一份实现
            try:
                result = await rebuild_chapter_summary(
                    project_dir, volume_num, chapter_num, bimo_agent, tm
                )
                if not result.get("ok"):
                    errors.append(f"卷{volume_num}第{chapter_num}章: {result.get('error')}")
                    continue
                processed += 1
                
            except Exception as e:
                errors.append(f"卷{volume_num}第{chapter_num}章: {str(e)}")
        
        if request.max_chapters > 0 and processed >= request.max_chapters:
            break
    
    # 更新世界状态
    if processed > 0:
        # 取最大章节号（不能依赖列表末尾：重建时内存顺序/缓存可能导致 [-1] 不是最新章）
        latest_summary = max(tm.chapter_summaries, key=lambda s: s.chapter) if tm.chapter_summaries else None
        if latest_summary:
            # 只前进不后退：重建历史章节时不能把“当前章节”倒退
            if latest_summary.chapter >= (tm.world_state.current_chapter or 0):
                tm.update_world_state(
                    current_chapter=latest_summary.chapter,
                    current_volume=latest_summary.volume
                )
            tm.create_snapshot(latest_summary.chapter, latest_summary.volume)
    
    return {
        "success": True,
        "processed": processed,
        "errors": errors,
        "message": f"成功处理 {processed} 个章节"
    }


# ── 真相状态建议回填（人工确认队列，P0-2）──

class SuggestionResolveRequest(BaseModel):
    action: str  # accept | reject


@router.get("/projects/{project_id}/truth/suggestions")
async def list_truth_suggestions(project_id: str, status: Optional[str] = None,
                                 user: dict = Depends(require_auth)):
    """列出待确认的真相回填建议；只读，不写权威档案。"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.isdir(project_dir):
        raise HTTPException(status_code=404, detail="项目不存在")
    items = truth_suggestions.list_suggestions(project_dir, status=status)
    pending = sum(1 for s in items if s["status"] == "pending") if status is None \
        else sum(1 for s in items if s["status"] == "pending")
    return {"success": True, "suggestions": items, "pending": pending}


@router.post("/projects/{project_id}/truth/suggestions/refresh")
async def refresh_truth_suggestions(project_id: str, user: dict = Depends(require_auth)):
    """扫描章节摘要，把未入队的角色变化补进待确认队列。"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.isdir(project_dir):
        raise HTTPException(status_code=404, detail="项目不存在")
    tm = get_truth_manager(project_id)
    result = truth_suggestions.refresh_suggestions(project_dir, tm)
    return {"success": True, **result}


@router.post("/projects/{project_id}/truth/suggestions/{suggestion_id}/resolve")
async def resolve_truth_suggestion(project_id: str, suggestion_id: str,
                                    request: SuggestionResolveRequest,
                                    user: dict = Depends(require_auth)):
    """接受 / 驳回一条建议。接受时仅把备注追加进角色 known_info，不覆盖其他字段。"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.isdir(project_dir):
        raise HTTPException(status_code=404, detail="项目不存在")
    tm = get_truth_manager(project_id)
    try:
        result = truth_suggestions.resolve_suggestion(
            project_dir, tm, suggestion_id, request.action
        )
    except KeyError:
        raise HTTPException(status_code=404, detail="建议不存在")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not result.get("success"):
        raise HTTPException(status_code=409, detail=result.get("reason", "建议已处理"))
    return {"success": True, **result}
