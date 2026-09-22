# -*- coding: utf-8 -*-
"""
进度跟踪路由（从 main.py 按域拆分生成，勿手改头部）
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

router = APIRouter(tags=["进度跟踪"])

class ConsultInput(BaseModel):
    """咨询输入"""
    consultant: str  # 科渊 或 史料
    content: str  # 待咨询的内容
    era: Optional[str] = None  # 时代背景（史料需要）

@router.post("/projects/{project_id}/consult")
async def consult_expert(project_id: str, request: ConsultInput, user: dict = Depends(require_auth)):
    """
    咨询科渊或史料
    
    - 科渊：科学设定验证、技术可行性分析
    - 史料：历史细节验证、时代背景建议
    """
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 加载记忆管理器
    get_memory_manager(project_id)
    
    # 验证咨询对象
    valid_consultants = ["科渊", "史料", "keyuan", "shiliao"]
    consultant = request.consultant
    if consultant == "keyuan":
        consultant = "科渊"
    elif consultant == "shiliao":
        consultant = "史料"
    
    if consultant not in ["科渊", "史料"]:
        raise HTTPException(status_code=400, detail="consultant 必须是 '科渊' 或 '史料'")
    
    agent = agents.get(consultant)
    if not agent:
        raise HTTPException(status_code=500, detail=f"{consultant} Agent 未初始化")
    
    result = await agent.process({
        "task": "consult",
        "content": request.content,
        "era": request.era
    })
    
    return {
        "success": result.success,
        "consultant": consultant,
        "response": result.content if result.success else None,
        "metadata": result.metadata,
        "error": result.error
    }

class PhaseConfirm(BaseModel):
    """阶段确认请求"""
    project_id: str
    phase: str
    confirmed: bool = True
    feedback: Optional[str] = ""

@router.get("/workflow/phase")
async def get_current_phase(user: dict = Depends(require_auth)):
    """获取当前阶段"""
    if workflow_engine:
        return workflow_engine.get_progress()
    return {"phase": "init", "leader": "世建"}

@router.post("/workflow/phase/confirm")
async def confirm_phase(request: PhaseConfirm, user: dict = Depends(require_auth)):
    """确认阶段完成"""
    project_manager.load_project(request.project_id)
    
    try:
        phase = Phase(request.phase)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid phase: {request.phase}")
    
    workflow_engine.record_confirmation(phase, request.confirmed)
    
    if request.confirmed:
        workflow_engine.lock_phase()
        advanced = workflow_engine.advance_phase()
        
        # 更新项目状态
        status_map = {
            Phase.INIT: ProjectStatus.INIT,
            Phase.WORLD_BUILDING: ProjectStatus.WORLD_BUILDING,
            Phase.CHARACTER_DESIGN: ProjectStatus.CHARACTER_DESIGN,
            Phase.OUTLINE: ProjectStatus.OUTLINE,
            Phase.WRITING: ProjectStatus.WRITING,
            Phase.REVIEW: ProjectStatus.REVIEW
        }
        if advanced:
            new_status = status_map.get(workflow_engine.current_phase, ProjectStatus.INIT)
            project_manager.update_status(new_status, request.project_id)
    
    return {
        "success": True,
        "confirmed": request.confirmed,
        "current_phase": workflow_engine.current_phase.value,
        "feedback": request.feedback
    }

@router.get("/workflow/history")
async def get_workflow_history(user: dict = Depends(require_auth)):
    """获取工作流历史"""
    if workflow_engine:
        return {"history": workflow_engine.get_phase_history()}
    return {"history": []}

class ForeshadowCreate(BaseModel):
    """创建伏笔请求"""
    description: str
    planted_chapter: int
    planted_context: str = ""
    importance: str = "medium"
    expected_chapter: Optional[int] = None

class ForeshadowResolve(BaseModel):
    """回收伏笔请求"""
    foreshadow_id: str
    resolved_chapter: int
    resolved_context: str = ""

class CharacterStateUpdate(BaseModel):
    """更新角色状态请求"""
    name: str
    location: Optional[str] = None
    abilities: Optional[List[str]] = None
    development_stage: Optional[str] = None

class MilestoneCreate(BaseModel):
    """创建里程碑请求"""
    chapter: int
    event: str

class RelationshipUpdate(BaseModel):
    """更新关系请求"""
    target: str
    relationship: str

class LogCreate(BaseModel):
    """创建日志请求"""
    phase: str
    action: str
    chapter: str = ""
    word_count: int = 0
    primary_agent: str = ""
    model_used: str = ""
    review_status: str = ""
    user_feedback: str = ""

@router.get("/projects/{project_id}/tracking/status")
async def get_tracking_status(project_id: str, user: dict = Depends(require_auth)):
    """获取项目追踪状态"""
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    tm = get_tracking_manager(project_id)
    return tm.get_project_status()

@router.get("/projects/{project_id}/foreshadows")
async def list_foreshadows(project_id: str, user: dict = Depends(require_auth)):
    """列出所有伏笔"""
    project_id = _validate_project_id(project_id)
    tm = get_tracking_manager(project_id)
    return {
        "foreshadows": [f.to_dict() for f in tm.foreshadows.values()],
        "statistics": tm._get_foreshadow_stats()
    }

@router.post("/projects/{project_id}/foreshadows")
async def create_foreshadow(project_id: str, request: ForeshadowCreate, user: dict = Depends(require_auth)):
    """创建伏笔"""
    project_id = _validate_project_id(project_id)
    tm = get_tracking_manager(project_id)
    foreshadow = tm.add_foreshadow(
        description=request.description,
        planted_chapter=request.planted_chapter,
        planted_context=request.planted_context,
        importance=request.importance,
        expected_chapter=request.expected_chapter
    )
    return {"success": True, "foreshadow": foreshadow.to_dict()}

@router.post("/projects/{project_id}/foreshadows/resolve")
async def resolve_foreshadow(project_id: str, request: ForeshadowResolve, user: dict = Depends(require_auth)):
    """回收伏笔"""
    project_id = _validate_project_id(project_id)
    tm = get_tracking_manager(project_id)
    foreshadow = tm.resolve_foreshadow(
        fid=request.foreshadow_id,
        resolved_chapter=request.resolved_chapter,
        resolved_context=request.resolved_context
    )
    if not foreshadow:
        raise HTTPException(status_code=404, detail="Foreshadow not found")
    return {"success": True, "foreshadow": foreshadow.to_dict()}

@router.get("/projects/{project_id}/foreshadows/pending")
async def list_pending_foreshadows(project_id: str, user: dict = Depends(require_auth)):
    """获取待回收的伏笔"""
    project_id = _validate_project_id(project_id)
    tm = get_tracking_manager(project_id)
    return {"pending": [f.to_dict() for f in tm.get_pending_foreshadows()]}

@router.get("/projects/{project_id}/foreshadows/chapter/{chapter}")
async def get_chapter_foreshadows(project_id: str, chapter: int, user: dict = Depends(require_auth)):
    """获取与指定章节相关的伏笔"""
    project_id = _validate_project_id(project_id)
    tm = get_tracking_manager(project_id)
    result = tm.get_foreshadows_for_chapter(chapter)
    return {
        "planted": [f.to_dict() for f in result["planted"]],
        "resolved": [f.to_dict() for f in result["resolved"]],
        "expected": [f.to_dict() for f in result["expected"]]
    }

@router.get("/projects/{project_id}/characters")
async def list_characters(project_id: str, user: dict = Depends(require_auth)):
    """列出所有角色状态"""
    project_id = _validate_project_id(project_id)
    tm = get_tracking_manager(project_id)
    return {"characters": [c.to_dict() for c in tm.characters.values()]}

@router.post("/projects/{project_id}/characters")
async def init_character(project_id: str, request: CharacterStateUpdate, user: dict = Depends(require_auth)):
    """初始化角色状态"""
    project_id = _validate_project_id(project_id)
    tm = get_tracking_manager(project_id)
    char = tm.init_character(name=request.name)
    return {"success": True, "character": char.to_dict()}

@router.put("/projects/{project_id}/characters/{name}")
async def update_character(project_id: str, name: str, request: CharacterStateUpdate, user: dict = Depends(require_auth)):
    """更新角色状态"""
    project_id = _validate_project_id(project_id)
    tm = get_tracking_manager(project_id)
    char = tm.update_character(
        name=name,
        location=request.location,
        abilities=request.abilities,
        development_stage=request.development_stage
    )
    if not char:
        raise HTTPException(status_code=404, detail="Character not found")
    return {"success": True, "character": char.to_dict()}

@router.post("/projects/{project_id}/characters/{name}/milestone")
async def add_character_milestone(project_id: str, name: str, request: MilestoneCreate, user: dict = Depends(require_auth)):
    """添加角色里程碑"""
    project_id = _validate_project_id(project_id)
    tm = get_tracking_manager(project_id)
    char = tm.add_milestone(name=name, chapter=request.chapter, event=request.event)
    if not char:
        raise HTTPException(status_code=404, detail="Character not found")
    return {"success": True, "character": char.to_dict()}

@router.post("/projects/{project_id}/characters/{name}/relationship")
async def update_character_relationship(project_id: str, name: str, request: RelationshipUpdate, user: dict = Depends(require_auth)):
    """更新角色关系"""
    project_id = _validate_project_id(project_id)
    tm = get_tracking_manager(project_id)
    char = tm.update_relationship(name=name, target=request.target, relationship=request.relationship)
    if not char:
        raise HTTPException(status_code=404, detail="Character not found")
    return {"success": True, "character": char.to_dict()}

@router.get("/projects/{project_id}/logs")
async def list_logs(project_id: str, user: dict = Depends(require_auth)):
    """列出创作日志"""
    project_id = _validate_project_id(project_id)
    tm = get_tracking_manager(project_id)
    return {"logs": [log.to_dict() for log in tm.logs], "statistics": tm._get_log_stats()}

@router.post("/projects/{project_id}/logs")
async def create_log(project_id: str, request: LogCreate, user: dict = Depends(require_auth)):
    """创建创作日志"""
    project_id = _validate_project_id(project_id)
    tm = get_tracking_manager(project_id)
    log = tm.add_log(
        phase=request.phase,
        action=request.action,
        chapter=request.chapter,
        word_count=request.word_count,
        primary_agent=request.primary_agent,
        model_used=request.model_used,
        review_status=request.review_status,
        user_feedback=request.user_feedback
    )
    return {"success": True, "log": log.to_dict()}

@router.get("/projects/{project_id}/tracking/summary")
async def get_tracking_summary(project_id: str, user: dict = Depends(require_auth)):
    """获取追踪摘要"""
    project_id = _validate_project_id(project_id)
    tm = get_tracking_manager(project_id)
    return {"summary": tm.export_summary()}
