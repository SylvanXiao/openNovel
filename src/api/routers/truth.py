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
    """获取完整的真相文件状态"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    return tm.get_full_status()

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
            
            # 读取章节内容
            chapter_path = os.path.join(volume_path, chapter_file)
            try:
                with open(chapter_path, "r", encoding="utf-8") as f:
                    content = f.read()
                
                # 提取正文（去除元信息）
                if "## 正文" in content:
                    content = content.split("## 正文")[1]
                if "---" in content:
                    content = content.split("---")[0]
                content = content.strip()
                
                # 生成摘要
                summary_data = await bimo_agent.generate_chapter_summary(
                    content=content,
                    chapter=chapter_num,
                    volume=volume_num,
                    word_count=len(content)
                )
                
                # 保存到真相文件
                from src.core.tracking_manager import ChapterSummary
                summary = ChapterSummary(
                    chapter=chapter_num,
                    volume=volume_num,
                    title=summary_data.get("title", f"第{chapter_num}章"),
                    characters_appeared=summary_data.get("characters_appeared", []),
                    key_events=summary_data.get("key_events", []),
                    state_changes=summary_data.get("state_changes", []),
                    hooks_planted=summary_data.get("hooks_planted", []),
                    hooks_resolved=summary_data.get("hooks_resolved", []),
                    word_count=len(content)
                )
                tm.add_chapter_summary(summary)
                
                # 更新角色在世界中的状态
                for char_name in summary_data.get("characters_appeared", []):
                    if char_name not in tm.world_state.characters:
                        tm.update_character_state(char_name, status="已出场")
                
                processed += 1
                
            except Exception as e:
                errors.append(f"卷{volume_num}第{chapter_num}章: {str(e)}")
        
        if request.max_chapters > 0 and processed >= request.max_chapters:
            break
    
    # 更新世界状态
    if processed > 0:
        # 获取最后一章的信息
        latest_summary = tm.chapter_summaries[-1] if tm.chapter_summaries else None
        if latest_summary:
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
