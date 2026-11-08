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
    """获取项目追踪状态

    聚合两个权威数据源，而不是读 TrackingManager 自带的空表：
    - 伏笔：ForeshadowingTracker（foreshadowing/foreshadowings.json，写入方 /foreshadowing）
    - 角色：TruthManager（tracking/current_state.json，写入方 /truth/regenerate 与摘要链路）
    """
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")

    tm = get_tracking_manager(project_id)
    base = tm.get_project_status()

    # 伏笔：以 ForeshadowingTracker 为准（TrackingManager 读的 tracking/伏笔追踪.json 从不存在）
    try:
        from src.api.routers.foreshadowing import _get_tracker
        tracker = _get_tracker(project_id)
        tracker._load()
        items = list(getattr(tracker, "items", []) or [])
        planted = sum(1 for i in items if (getattr(i, "status", "") or "") == "planted")
        payoff = sum(1 for i in items if (getattr(i, "status", "") or "") == "payoff")
        total = len(items)
        base["foreshadows"] = {
            "total": total,
            "planted": planted,
            "resolved": payoff,
            "pending": planted,
            "resolution_rate": round(payoff / total * 100, 1) if total else 0,
        }
    except Exception:
        logging.getLogger(__name__).warning("tracking/status: 伏笔聚合失败，回退旧表", exc_info=True)

    # 角色：以 TruthManager.world_state 为准（角色状态.json 从不存在）
    try:
        from src.api.deps import get_truth_manager
        truth = get_truth_manager(project_id)
        entries = truth.world_state.characters or {}
        names = list(entries.keys())
        roles = [
            n for n, v in entries.items()
            if isinstance(v, dict) and (v.get("kind") or "").strip() == "职务"
        ]
        base["characters"] = {"total": len(names), "names": names, "roles": roles}
    except Exception:
        logging.getLogger(__name__).warning("tracking/status: 角色聚合失败，回退旧表", exc_info=True)

    # 创作日志：优先读 tracking/落盘日志.json（正文落盘时由 creation_log 真实写入）；
    # 无记录才回退「版本快照计数」，并标注 source，避免把快照充数当成创作日志。
    try:
        from src.utils.creation_log import read_creation_log

        project_dir0 = os.path.join(project_manager.projects_root, project_id)
        cl_entries = read_creation_log(project_dir0)
        if cl_entries:
            base["logs"] = {
                "total_entries": len(cl_entries),
                "total_words": sum(int(e.get("words") or 0) for e in cl_entries),
                "phases": sorted({str(e.get("mode")) for e in cl_entries if e.get("mode")}),
                "last_updated": cl_entries[-1].get("time"),
                "source": "creation_log",
                "entries": cl_entries[-20:],
            }
            return base
    except Exception:
        logging.getLogger(__name__).warning("tracking/status: 创作日志读取失败", exc_info=True)

    try:
        from src.utils.output_cleaner import count_effective_chars
        from src.utils.word_stats import strip_chapter_title_line

        project_dir = os.path.join(project_manager.projects_root, project_id)
        versions, latest, total_words = 0, None, 0
        vdir = os.path.join(project_dir, "版本记录")
        if os.path.isdir(vdir):
            for vol in os.listdir(vdir):
                vd = os.path.join(vdir, vol)
                if not os.path.isdir(vd):
                    continue
                for ch in os.listdir(vd):
                    cd = os.path.join(vd, ch)
                    if not os.path.isdir(cd):
                        continue
                    snaps = [x for x in os.listdir(cd) if x.lower().endswith(".md")]
                    versions += len(snaps)
                    for s in snaps:
                        ts = s.replace("v_", "").replace(".md", "")
                        if latest is None or ts > latest:
                            latest = ts
        ch_dir = os.path.join(project_dir, "章节")
        if os.path.isdir(ch_dir):
            for vol in os.listdir(ch_dir):
                vd = os.path.join(ch_dir, vol)
                if not os.path.isdir(vd):
                    continue
                for fn in os.listdir(vd):
                    if not fn.endswith(".md"):
                        continue
                    try:
                        with open(os.path.join(vd, fn), "r", encoding="utf-8") as f:
                            content = f.read()
                    except Exception:
                        continue
                    total_words += count_effective_chars(strip_chapter_title_line(content))
        base["logs"] = {
            "total_entries": versions,
            "total_words": total_words,
            "phases": [],
            "last_updated": latest,
            "source": "version_records",
        }
    except Exception:
        logging.getLogger(__name__).warning("tracking/status: 日志统计失败", exc_info=True)

    return base

def _fs_tracker(project_id: str):
    """伏笔的唯一数据源：ForeshadowingTracker（foreshadowing/foreshadowings.json）。"""
    from src.api.routers.foreshadowing import _get_tracker
    tracker = _get_tracker(project_id)
    tracker._load()
    return tracker


def _fs_row(item) -> dict:
    return {
        "id": item.id,
        "description": item.description,
        "planted_chapter": item.planted_chapter,
        "planted_context": item.notes or "",
        "payoff_chapter": item.payoff_chapter,
        "status": item.status,
        "importance": item.importance,
        "notes": item.notes,
    }


def _truth_characters(project_id: str) -> dict:
    """角色唯一数据源：TruthManager.world_state。职务（掌教/长老）不是角色，单独归类。"""
    from src.api.deps import get_truth_manager
    truth = get_truth_manager(project_id)
    entries = truth.world_state.characters or {}
    chars, roles = [], []
    for name, v in entries.items():
        row = {"name": name}
        if isinstance(v, dict):
            row.update(v)
        if str(row.get("kind") or "").strip() == "职务":
            roles.append(row)
        else:
            chars.append(row)
    return {"characters": chars, "roles": roles}


@router.get("/projects/{project_id}/foreshadows")
async def list_foreshadows(project_id: str, user: dict = Depends(require_auth)):
    """列出所有伏笔。

    历史实现读 TrackingManager 的「伏笔追踪.json」——该文件从不存在，
    所以这里长期返回 0 条，而 /tracking/status 聚合 ForeshadowingTracker 得到 1 条，
    同一份数据在两个接口上互相打脸。现在统一到 ForeshadowingTracker。
    """
    project_id = _validate_project_id(project_id)
    tracker = _fs_tracker(project_id)
    rows = [_fs_row(i) for i in tracker.items]
    stats = tracker.get_stats()
    return {
        "foreshadows": rows,
        "open_count": stats["planted"],
        "resolved_count": stats["payoff"],
        "abandoned_count": 0,
        "statistics": stats,
        "stats": stats,
    }

@router.post("/projects/{project_id}/foreshadows")
async def create_foreshadow(project_id: str, request: ForeshadowCreate, user: dict = Depends(require_auth)):
    """创建伏笔：写进 ForeshadowingTracker，与 GET 同一存储（原实现写进没人读的 TrackingManager 内存表）"""
    project_id = _validate_project_id(project_id)
    tracker = _fs_tracker(project_id)
    # ForeshadowCreate.importance 是 "low/medium/high"，tracker 用数字权重，这里做一次映射
    raw_imp = getattr(request, "importance", 2)
    if isinstance(raw_imp, str):
        importance = {"low": 1, "medium": 2, "high": 3}.get(raw_imp.strip().lower(), 2)
    else:
        importance = int(raw_imp or 2)
    item = tracker.add_manual(
        description=request.description,
        chapter=str(getattr(request, "planted_chapter", "") or ""),
        importance=importance,
    )
    return {"success": True, "foreshadow": _fs_row(item)}

@router.post("/projects/{project_id}/foreshadows/resolve")
async def resolve_foreshadow(project_id: str, request: ForeshadowResolve, user: dict = Depends(require_auth)):
    """回收伏笔：写进 ForeshadowingTracker"""
    project_id = _validate_project_id(project_id)
    tracker = _fs_tracker(project_id)
    item = tracker.mark_payoff(request.foreshadow_id, str(request.resolved_chapter or ""))
    if not item:
        raise HTTPException(status_code=404, detail="Foreshadow not found")
    return {"success": True, "foreshadow": _fs_row(item)}

@router.get("/projects/{project_id}/foreshadows/pending")
async def list_pending_foreshadows(project_id: str, user: dict = Depends(require_auth)):
    """获取待回收的伏笔（ForeshadowingTracker）"""
    project_id = _validate_project_id(project_id)
    tracker = _fs_tracker(project_id)
    return {"pending": [_fs_row(i) for i in tracker.list_by_status("planted")]}

@router.get("/projects/{project_id}/foreshadows/chapter/{chapter}")
async def get_chapter_foreshadows(project_id: str, chapter: str, user: dict = Depends(require_auth)):
    """与指定章节相关的伏笔（ForeshadowingTracker）"""
    project_id = _validate_project_id(project_id)
    items = _fs_tracker(project_id).items
    tag = str(chapter)
    return {
        "planted": [_fs_row(i) for i in items if str(i.planted_chapter) == tag],
        "resolved": [_fs_row(i) for i in items if str(i.payoff_chapter) == tag],
        "expected": [],
    }

@router.get("/projects/{project_id}/characters")
async def list_characters(project_id: str, user: dict = Depends(require_auth)):
    """列出角色。

    历史实现走 TrackingManager 的空角色表，所以恒为空；
    真实数据在 TruthManager.world_state（/characters/list 和 /tracking/status 都读它）。
    职务类条目（掌教、长老）单列在 roles，不再混进角色。
    """
    project_id = _validate_project_id(project_id)
    data = _truth_characters(project_id)
    return {"characters": data["characters"], "roles": data["roles"]}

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
    """追踪摘要。

    原实现是 `tm.export_summary()`，而 TrackingManager 的伏笔表、角色表、日志表
    三者都没有写入方，于是整页永远是 0。
    这里改为全部取真实文件：章节、有效字数、版本快照、TruthManager 角色、ForeshadowingTracker 伏笔。
    """
    project_id = _validate_project_id(project_id)
    chars = _truth_characters(project_id)
    fs_stats = _fs_tracker(project_id).get_stats()

    from src.utils.output_cleaner import count_effective_chars
    from src.utils.word_stats import strip_chapter_title_line

    project_dir = os.path.join(project_manager.projects_root, project_id)
    chapters, total_words, versions = 0, 0, 0
    ch_dir = os.path.join(project_dir, "章节")
    if os.path.isdir(ch_dir):
        for vol in sorted(os.listdir(ch_dir)):
            vd = os.path.join(ch_dir, vol)
            if not os.path.isdir(vd):
                continue
            for fn in sorted(os.listdir(vd)):
                if not fn.endswith(".md"):
                    continue
                try:
                    with open(os.path.join(vd, fn), "r", encoding="utf-8") as f:
                        content = f.read()
                except Exception:
                    continue
                chapters += 1
                total_words += count_effective_chars(strip_chapter_title_line(content))
    vdir = os.path.join(project_dir, "版本记录")
    if os.path.isdir(vdir):
        for vol in os.listdir(vdir):
            vd = os.path.join(vdir, vol)
            if not os.path.isdir(vd):
                continue
            for ch in os.listdir(vd):
                cd = os.path.join(vd, ch)
                if os.path.isdir(cd):
                    versions += len([x for x in os.listdir(cd) if x.lower().endswith(".md")])

    summary = f"""# 项目追踪摘要

## 伏笔统计
- 总数: {fs_stats['total']}
- 已埋设: {fs_stats['planted']}
- 已回收: {fs_stats['payoff']}
- 回收率: {fs_stats['payoff_rate']}%

## 角色状态
- 角色总数: {len(chars['characters'])}（职务单列 {len(chars['roles'])} 项）
- 角色: {', '.join(c['name'] for c in chars['characters'])}

## 创作进度
- 已写章节: {chapters}
- 总字数: {total_words:,}
- 版本快照: {versions}

---
生成时间: {datetime.now().isoformat()}
"""
    return {
        "summary": summary,
        "data": {
            "foreshadows": fs_stats,
            "characters": {"total": len(chars["characters"]), "names": [c["name"] for c in chars["characters"]]},
            "roles": {"total": len(chars["roles"]), "names": [r["name"] for r in chars["roles"]]},
            "chapters": chapters,
            "total_words": total_words,
            "versions": versions,
        },
    }
