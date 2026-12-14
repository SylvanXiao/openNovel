# -*- coding: utf-8 -*-
"""
审核路由（从 main.py 按域拆分生成，勿手改头部）
"""
import sys
import os
import json
import re
import hashlib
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
    get_tracking_manager, get_truth_manager, invalidate_tracking_manager,
)
from src.core.auth import (
    UserRegister, UserLogin, User,
    register_user, login_user, get_user_by_token, add_project_to_user,
)
from src.agents import (
    ShijianAgent, QingceAgent, RensheAgent, BimoAgent,
    JiaoshenAgent, KeyuanAgent, ShiliaoAgent,
)
from src.utils.output_cleaner import count_effective_chars
from src.utils.word_stats import strip_chapter_title_line

router = APIRouter(tags=["审核"])

from src.core.audit_engine import AuditEngine, get_audit_engine, AuditSeverity

class ReviewInput(BaseModel):
    """审核输入"""
    project_id: Optional[str] = None  # 可选，URL路径中已包含
    volume: int
    chapter: int
    review_type: str  # character, plot, worldview, text

@router.post("/projects/{project_id}/review")
async def review_content(project_id: str, request: ReviewInput, user: dict = Depends(require_auth)):
    """审核内容"""
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    workflow_engine.current_phase = Phase.REVIEW
    
    # 加载主角名字
    project_dir = os.path.join(project_manager.projects_root, project_id)
    names_file = os.path.join(project_dir, "names.json")
    default_names = {"protagonist": "萧远行", "heroine": "苏晚晴"}
    if os.path.exists(names_file):
        with open(names_file, "r", encoding="utf-8") as f:
            default_names = json.load(f)
    
    # 根据审核类型选择Agent
    review_agents = {
        "character": "人设",
        "plot": "情策",
        "worldview": "世建",
        "text": "校审"
    }
    
    agent_name = review_agents.get(request.review_type, "校审")
    agent = agents.get(agent_name)
    
    # 读取章节内容
    chapter_file = os.path.join(project_dir, "章节", f"卷{request.volume}", f"第{request.chapter:03d}章.md")
    
    chapter_content = ""
    if os.path.exists(chapter_file):
        with open(chapter_file, "r", encoding="utf-8") as f:
            chapter_content = f.read()
    
    result = await agent.process({
        "task": "review",
        "project_name": project_manager.current_project.name,
        "volume": request.volume,
        "chapter": request.chapter,
        "review_type": request.review_type,
        "chapter_content": chapter_content,
        "protagonist_name": default_names.get("protagonist", "萧远行"),
        "heroine_name": default_names.get("heroine", "苏晚晴")
    })

    # P0-2：剥离审核报告中的模型思考链 / 自述（如 "own report. I'll follow..."）
    from src.utils.output_cleaner import clean_model_output
    review_text = clean_model_output(result.content) if result.success else None

    return {
        "success": result.success,
        "review": review_text,
        "error": result.error
    }

async def review_stream_generator(project_id: str, volume: int, chapter: int, review_type: str = "text"):
    """
    SSE流式生成器 - 校审章节
    
    展示中间过程：
    1. 检索角色档案
    2. 检索世界观设定
    3. 快速预检
    4. 深度审核
    5. 生成报告
    """
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        yield f"data: {json.dumps({'event': 'error', 'message': 'Project not found'}, ensure_ascii=False)}\n\n"
        return
    
    workflow_engine.current_phase = Phase.REVIEW
    
    # 加载主角名字
    project_dir = os.path.join(project_manager.projects_root, project_id)
    names_file = os.path.join(project_dir, "names.json")
    default_names = {"protagonist": "萧远行", "heroine": "苏晚晴"}
    if os.path.exists(names_file):
        with open(names_file, "r", encoding="utf-8") as f:
            default_names = json.load(f)
    
    # 发送开始事件
    yield f"data: {json.dumps({'event': 'start', 'message': '开始校审工作...'}, ensure_ascii=False)}\n\n"
    await asyncio.sleep(0.1)
    
    # 读取章节内容
    chapter_file = os.path.join(project_dir, "章节", f"卷{volume}章", f"第{chapter:03d}章.md")
    
    chapter_content = ""
    if os.path.exists(chapter_file):
        with open(chapter_file, "r", encoding="utf-8") as f:
            chapter_content = f.read()
    else:
        yield f"data: {json.dumps({'event': 'error', 'message': f'章节文件不存在：卷{volume}第{chapter}章'}, ensure_ascii=False)}\n\n"
        return
    
    # 步骤1：检索角色档案
    yield f"data: {json.dumps({'event': 'progress', 'step': 1, 'total_steps': 5, 'message': '📥 正在检索角色档案...'}, ensure_ascii=False)}\n\n"
    await asyncio.sleep(0.1)
    
    memory_mgr = get_memory_manager(project_id)
    referenced_chars = []
    character_reference = "暂无角色档案"
    
    if memory_mgr:
        try:
            all_chars = memory_mgr.search_memories("角色", memory_type="character")
            if all_chars:
                refs = []
                for char in all_chars:
                    char_name = char.metadata.get("character_name", "")
                    if char_name and char_name in chapter_content:
                        refs.append(f"【{char_name}】{char.content[:200]}...")
                        referenced_chars.append(char_name)
                if refs:
                    character_reference = "\n\n".join(refs)
                    info_message = f'找到 {len(referenced_chars)} 个相关角色：{", ".join(referenced_chars)}'
                    yield f"data: {json.dumps({'event': 'info', 'message': info_message}, ensure_ascii=False)}\n\n"
                else:
                    yield f"data: {json.dumps({'event': 'info', 'message': '未在章节中发现已知角色'}, ensure_ascii=False)}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'event': 'info', 'message': f'角色档案检索失败：{str(e)}'}, ensure_ascii=False)}\n\n"
    
    await asyncio.sleep(0.1)
    
    # 步骤2：检索世界观设定
    yield f"data: {json.dumps({'event': 'progress', 'step': 2, 'total_steps': 5, 'message': '🌍 正在检索世界观设定...'}, ensure_ascii=False)}\n\n"
    await asyncio.sleep(0.1)
    
    world_reference = "暂无世界观设定"
    if memory_mgr:
        try:
            world = memory_mgr.get_memory("worldview", "main")
            if world:
                world_reference = world.content[:600]
                yield f"data: {json.dumps({'event': 'info', 'message': '已加载世界观设定'}, ensure_ascii=False)}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'event': 'info', 'message': f'世界观检索失败：{str(e)}'}, ensure_ascii=False)}\n\n"
    
    await asyncio.sleep(0.1)
    
    # 步骤3：快速预检
    yield f"data: {json.dumps({'event': 'progress', 'step': 3, 'total_steps': 5, 'message': '⚡ 正在进行快速预检...'}, ensure_ascii=False)}\n\n"
    await asyncio.sleep(0.1)
    
    quick_issues = []
    # 字数检查
    if len(chapter_content) < 100:
        quick_issues.append(f"内容过短（{len(chapter_content)}字）")
    # 格式检查
    if '\n\n\n\n' in chapter_content:
        quick_issues.append("存在过多空行")
    # 引号检查
    left_quotes = chapter_content.count('"') + chapter_content.count('「')
    right_quotes = chapter_content.count('"') + chapter_content.count('」')
    if left_quotes != right_quotes:
        quick_issues.append(f"引号不匹配（左{left_quotes}个，右{right_quotes}个）")
    
    if quick_issues:
        warn_message = f'快速预检发现问题：{"; ".join(quick_issues)}'
        yield f"data: {json.dumps({'event': 'warning', 'message': warn_message}, ensure_ascii=False)}\n\n"
    else:
        yield f"data: {json.dumps({'event': 'info', 'message': '快速预检通过，未发现明显问题'}, ensure_ascii=False)}\n\n"
    
    await asyncio.sleep(0.1)
    
    # 步骤4：深度审核
    yield f"data: {json.dumps({'event': 'progress', 'step': 4, 'total_steps': 5, 'message': '🔍 正在进行深度审核...'}, ensure_ascii=False)}\n\n"
    await asyncio.sleep(0.1)
    
    # 根据审核类型选择Agent
    review_agents = {
        "character": "人设",
        "plot": "情策",
        "worldview": "世建",
        "text": "校审"
    }
    agent_name = review_agents.get(review_type, "校审")
    agent = agents.get(agent_name)
    
    result = await agent.process({
        "task": "review",
        "project_name": project_manager.current_project.name,
        "volume": volume,
        "chapter": chapter,
        "review_type": review_type,
        "chapter_content": chapter_content,
        "protagonist_name": default_names.get("protagonist", "萧远行"),
        "heroine_name": default_names.get("heroine", "苏晚晴")
    })
    
    await asyncio.sleep(0.1)
    
    # 步骤5：生成报告
    yield f"data: {json.dumps({'event': 'progress', 'step': 5, 'total_steps': 5, 'message': '📋 正在生成审核报告...'}, ensure_ascii=False)}\n\n"
    await asyncio.sleep(0.1)
    
    if result.success:
        # 计算评分
        review_score = 85  # 默认分数
        if result.metadata:
            review_score = result.metadata.get("review_score", 85)
        
        # 保存审核记录到文件
        review_dir = os.path.join(project_dir, "审核记录")
        os.makedirs(review_dir, exist_ok=True)
        review_file = os.path.join(review_dir, f"卷{volume}_第{chapter:03d}章_{review_type}.md")
        with open(review_file, "w", encoding="utf-8") as f:
            f.write(f"# 第{volume}卷第{chapter}章审核报告\n\n")
            f.write(f"- **审核类型**: {review_type}\n")
            f.write(f"- **审核员**: {agent_name}\n")
            f.write(f"- **评分**: {review_score}分\n")
            f.write(f"- **时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            if quick_issues:
                f.write(f"- **快速预检问题**: {'; '.join(quick_issues)}\n\n")
            if referenced_chars:
                f.write(f"- **涉及角色**: {', '.join(referenced_chars)}\n\n")
            f.write("---\n\n")
            f.write(result.content)
        
        # 更新项目状态为审核阶段
        if project_manager.current_project:
            project_manager.update_status(ProjectStatus.REVIEW, project_id)
        
        yield f"data: {json.dumps({'event': 'complete', 'success': True, 'review': result.content, 'score': review_score, 'quick_issues': quick_issues, 'referenced_characters': referenced_chars, 'agent': agent_name}, ensure_ascii=False)}\n\n"
    else:
        yield f"data: {json.dumps({'event': 'error', 'message': result.error or '审核失败'}, ensure_ascii=False)}\n\n"

@router.post("/projects/{project_id}/review-stream")
async def review_content_stream(project_id: str, request: ReviewInput, user: dict = Depends(require_auth)):
    """流式审核内容 - 展示中间过程"""
    project_id = _validate_project_id(project_id)
    return StreamingResponse(
        review_stream_generator(project_id, request.volume, request.chapter, request.review_type),
        media_type="text/event-stream",
    )

class ChapterRevise(BaseModel):
    """章节修订请求"""
    review_report: str  # 校审审核报告
    issues: Optional[List[str]] = None  # 需要修改的问题列表（可选，会从报告中提取）
    rollback_to_snapshot: bool = False  # 修订前回滚到上一章真相快照

@router.post("/projects/{project_id}/chapters/{volume}/{chapter}/revise")
async def revise_chapter(project_id: str, volume: int, chapter: int, request: ChapterRevise, user: dict = Depends(require_auth)):
    """
    根据校审意见修订章节（预览模式）
    
    调用笔墨Agent根据审核报告进行修订，返回修订后的内容预览。
    用户需要确认后才会保存。
    """
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")

    project_dir = os.path.join(project_manager.projects_root, project_id)

    # 先定位并校验章节文件：任何 404 都必须在"改写真相文件"之前抛出，
    # 否则用户拿到失败响应，真相快照却已被回滚，造成先破坏后报错。
    chapter_file = os.path.join(project_dir, "章节", f"卷{volume}", f"第{chapter:03d}章.md")
    if not os.path.exists(chapter_file):
        # 尝试其他格式
        for fmt in [f"第{chapter}章.md", f"第{chapter:03d}章.md"]:
            alt_file = os.path.join(project_dir, "章节", f"卷{volume}", fmt)
            if os.path.exists(alt_file):
                chapter_file = alt_file
                break
        else:
            raise HTTPException(status_code=404, detail=f"Chapter {volume}-{chapter} not found")

    # 读取原文（回滚前先确认原文可读）
    try:
        with open(chapter_file, "r", encoding="utf-8") as f:
            original_content = f.read()
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"章节文件无法读取：{exc}")

    # 章节文件确认存在且可读后，再按需回滚到上一章真相快照
    if request.rollback_to_snapshot:
        if chapter <= 1:
            raise HTTPException(status_code=400, detail="第1章之前没有可回滚的快照")
        restored = get_truth_manager(project_id).restore_from_snapshot(chapter - 1, volume)
        if not restored:
            raise HTTPException(
                status_code=404,
                detail=f"第 {chapter - 1} 章的状态快照不存在，无法回滚",
            )
        # 快照已把伏笔账本写回共享文件；清空 tracking 缓存，
        # 让后续请求读到回滚后的伏笔而非旧的内存副本。
        invalidate_tracking_manager(project_id)
    
    # 加载记忆管理器
    get_memory_manager(project_id)
    
    # 加载角色名字
    names_file = os.path.join(project_dir, "names.json")
    default_names = {"protagonist": "萧远行", "heroine": "苏晚晴"}
    if os.path.exists(names_file):
        with open(names_file, "r", encoding="utf-8") as f:
            default_names = json.load(f)
    
    # 调用笔墨进行修订
    agent = agents.get("笔墨")
    
    result = await agent.process({
        "task": "revise",
        "project_name": project_manager.current_project.name,
        "volume": volume,
        "chapter": chapter,
        "original_content": original_content,
        "review_report": request.review_report,
        "issues": request.issues or [],
        "style": project_manager.current_project.style,
        "protagonist_name": default_names.get("protagonist", "萧远行"),
        "heroine_name": default_names.get("heroine", "苏晚晴")
    })
    
    if result.success:
        return {
            "success": True,
            "volume": volume,
            "chapter": chapter,
            "original_content": original_content,
            "revised_content": result.content,
            "original_word_count": len(original_content),
            "revised_word_count": len(result.content),
            "review_score": result.metadata.get("review_score", 0) if result.metadata else 0,
            "self_review_passed": result.metadata.get("self_review_passed", False) if result.metadata else False,
            "self_review_issues": result.metadata.get("self_review_issues", []) if result.metadata else []
        }
    else:
        return {
            "success": False,
            "error": result.error or "修订失败"
        }

_CHAPTER_TITLE_RE = re.compile(r"^\s*#\s*第\s*[\d一二三四五六七八九十百零]+\s*章.*$")
_REVISION_NOTE_RE = re.compile(
    r"\n\s*(?:-{3,}\s*\n)?\s*(?:\*\*)?\s*[（(【\[]?\s*修改说明\s*[)）】\]]?\s*(?:\*\*)?\s*[：:]?\s*\n",
    re.S,
)


def _normalize_revised_body(revised: str) -> str:
    """把模型修订稿规范成可直接落盘的正文：去掉自带标题行与「修改说明」。"""
    text = (revised or "").strip()
    if _REVISION_NOTE_RE.search(text):
        text = _REVISION_NOTE_RE.split(text)[0].rstrip()
    lines = text.splitlines()
    while lines and not lines[0].strip():
        lines = lines[1:]
    if lines and _CHAPTER_TITLE_RE.match(lines[0].strip()):
        lines = lines[1:]
        while lines and not lines[0].strip():
            lines = lines[1:]
    return "\n".join(lines).strip()


class ChapterReviseConfirm(BaseModel):
    """章节修订确认请求"""
    revised_content: str  # 修订后的内容

@router.post("/projects/{project_id}/chapters/{volume}/{chapter}/confirm-revision")
async def confirm_chapter_revision(project_id: str, volume: int, chapter: int, request: ChapterReviseConfirm, user: dict = Depends(require_auth)):
    """
    确认并保存修订后的章节
    
    用户确认修订内容后，保存到章节文件。
    """
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    # 查找章节文件
    chapter_file = os.path.join(project_dir, "章节", f"卷{volume}", f"第{chapter:03d}章.md")
    if not os.path.exists(chapter_file):
        # 尝试其他格式
        for fmt in [f"第{chapter}章.md", f"第{chapter:03d}章.md"]:
            alt_file = os.path.join(project_dir, "章节", f"卷{volume}", fmt)
            if os.path.exists(alt_file):
                chapter_file = alt_file
                break
        else:
            raise HTTPException(status_code=404, detail=f"Chapter {volume}-{chapter} not found")
    
    # 读取原文用于备份
    with open(chapter_file, "r", encoding="utf-8") as f:
        original_content = f.read()
    
    # 保留原文件的标题行与「标题 + 空行 + 正文」结构，只替换正文。
    # 旧实现用带 meta 头的模板整篇重写，会丢掉原标题、混入「## 正文」与版权行，
    # 导致本章与其余章节格式不一致。
    title_line = f"# 第{chapter:03d}章"
    for line in original_content.splitlines():
        stripped = line.strip()
        if stripped:
            if stripped.startswith("#"):
                title_line = stripped
            break

    body = _normalize_revised_body(request.revised_content)
    if not body:
        raise HTTPException(status_code=400, detail="修订正文为空，未保存")

    content_with_meta = f"{title_line}\n\n{body}\n"
    
    # 保存修订后的内容
    with open(chapter_file, "w", encoding="utf-8") as f:
        f.write(content_with_meta)
    
    # 备份原文
    backup_dir = os.path.join(project_dir, "备份", "章节")
    os.makedirs(backup_dir, exist_ok=True)
    backup_file = os.path.join(backup_dir, f"卷{volume}_第{chapter:03d}章_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md")
    with open(backup_file, "w", encoding="utf-8") as f:
        f.write(original_content)
    
    return {
        "success": True,
        "volume": volume,
        "chapter": chapter,
        "word_count": count_effective_chars(strip_chapter_title_line(body)),
        "backup_file": backup_file,
        "message": f"章节修订已保存，原文件已备份"
    }

class AuditRequest(BaseModel):
    """审计请求"""
    volume: int = 1
    chapter: int = 1
    content: Optional[str] = None  # 如果不提供，从文件读取
    genre: Optional[str] = None    # 题材类型，不提供则从项目配置读取

@router.post("/projects/{project_id}/audit")
async def audit_chapter(project_id: str, request: AuditRequest, user: dict = Depends(require_auth)):
    """审计章节"""
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 确定题材
    genre = request.genre
    if not genre:
        # 从项目配置获取题材
        genre = getattr(project_manager.current_project, 'genre', '通用') or '通用'
    
    # 获取章节内容
    content = request.content
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not content:
        # 从文件读取
        chapter_file = os.path.join(
            project_dir, "章节", f"卷{request.volume}", f"第{request.chapter:03d}章.md"
        )
        if not os.path.exists(chapter_file):
            raise HTTPException(status_code=404, detail="Chapter not found")
        with open(chapter_file, "r", encoding="utf-8") as f:
            content = f.read()
    
    # 获取真相文件数据
    tm = get_truth_manager(project_id)
    world_state = tm.world_state.to_dict() if tm.world_state else None
    foreshadows = []
    characters = {}
    
    # 执行审计
    engine = get_audit_engine()
    report = engine.audit_chapter(
        content=content,
        chapter=request.chapter,
        volume=request.volume,
        world_state=world_state,
        foreshadows=foreshadows,
        characters=characters,
        genre=genre
    )
    
    # 保存审计记录
    audit_dir = os.path.join(project_dir, "审计记录")
    os.makedirs(audit_dir, exist_ok=True)
    audit_file = os.path.join(audit_dir, f"卷{request.volume}_第{request.chapter:03d}章_audit.json")
    with open(audit_file, "w", encoding="utf-8") as f:
        json.dump(report.to_dict(), f, ensure_ascii=False, indent=2)
    
    return report.to_dict()

@router.get("/projects/{project_id}/review/{volume}/{chapter}")
async def get_review_report(project_id: str, volume: int, chapter: int, user: dict = Depends(require_auth)):
    """获取已保存的审核报告"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    review_dir = os.path.join(project_dir, "审核记录")
    
    # 查找所有review_type的报告
    reviews = []
    for review_type in ["all", "character", "plot", "style", "consistency"]:
        review_file = os.path.join(review_dir, f"卷{volume}_第{chapter:03d}章_{review_type}.json")
        if os.path.exists(review_file):
            with open(review_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                reviews.append(data)
    
    if not reviews:
        raise HTTPException(status_code=404, detail="No review found")
    
    # 返回最新的一份审核报告
    latest_review = reviews[-1]
    
    return latest_review

@router.get("/projects/{project_id}/reviews")
async def list_chapter_reviews(project_id: str, user: dict = Depends(require_auth)):
    """获取项目所有章节的审核列表"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    review_dir = os.path.join(project_dir, "审核记录")
    
    if not os.path.exists(review_dir):
        return {"reviews": []}
    
    reviews = []
    for filename in os.listdir(review_dir):
        if filename.endswith('.json'):
            try:
                filepath = os.path.join(review_dir, filename)
                with open(filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    reviews.append({
                        "volume": data.get("volume"),
                        "chapter": data.get("chapter"),
                        "review_type": data.get("review_type"),
                        "review_time": data.get("review_time"),
                        "score": data.get("score"),
                        "summary": data.get("summary"),
                        "issue_count": len(data.get("issues", []))
                    })
            except Exception as e:
                print(f"Error reading review file {filename}: {e}")
    
    # 按章节排序
    reviews.sort(key=lambda x: (x.get("volume", 0), x.get("chapter", 0)))
    return {"reviews": reviews}

@router.get("/projects/{project_id}/review/history")
async def list_review_history(project_id: str, user: dict = Depends(require_auth)):
    """列出审核记录历史"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    review_dir = os.path.join(project_dir, "审核记录")
    
    if not os.path.exists(review_dir):
        return {"reviews": []}
    
    reviews = []
    import re
    for filename in os.listdir(review_dir):
        if filename.endswith('.md'):
            try:
                filepath = os.path.join(review_dir, filename)
                # 解析文件名：卷{volume}_第{chapter:03d}章_{review_type}.md
                match = re.search(r'卷(\d+)_第(\d+)章_(\w+)\.md', filename)
                if match:
                    vol = int(match.group(1))
                    chap = int(match.group(2))
                    review_type = match.group(3)
                    
                    with open(filepath, "r", encoding="utf-8") as f:
                        content = f.read()
                    
                    # 从内容中提取评分
                    score = 85  # 默认分数
                    score_match = re.search(r'\*\*评分\*\*[：:]\s*(\d+)', content)
                    if score_match:
                        score = int(score_match.group(1))
                    
                    # 提取问题列表
                    issues = []
                    issues_match = re.search(r'\*\*发现问题\*\*[：:]\s*\n((?:-\s*.+\n?)+)', content)
                    if issues_match:
                        issues_text = issues_match.group(1)
                        issues = re.findall(r'-\s*(.+?)(?:\n|$)', issues_text)
                    
                    reviews.append({
                        "volume": vol,
                        "chapter": chap,
                        "review_type": review_type,
                        "score": score,
                        "issues": issues,
                        "content": content,
                    })
            except Exception as e:
                print(f"Error reading review file {filename}: {e}")
    
    # 按章节排序
    reviews.sort(key=lambda x: (x.get("volume", 0), x.get("chapter", 0)))
    return {"reviews": reviews}

class ChapterReviewRequest(BaseModel):
    """章节审核请求"""
    volume: int
    chapter: int
    review_type: str = "all"  # all, character, plot, style, consistency
    force: bool = False  # True = 忽略缓存强制重跑（"重新审校"按钮）

def _norm_cmp(s: str) -> str:
    """比较用归一：去空白 + 全角标点转半角，只用于判断"建议是否等于原句"。"""
    return re.sub(r"\s+", "", (s or "").replace("，", ",").replace("。", ".").replace("“", '"').replace("”", '"'))


def _sanitize_review_issues(issues: List[Any], body: str) -> List[Dict[str, Any]]:
    """标记每条建议是否真能应用，并丢掉"改了等于没改"的空转建议。

    - original 与 suggested 归一后完全相同 → 不是修改，直接丢弃（否则界面挂一个点了没反应的"应用修改"）
    - original 在正文中找不到 → 无处可替换，applyable=False（展示保留，供作者参考）
    - 其余 applyable=True
    """
    cleaned: List[Dict[str, Any]] = []
    for it in issues or []:
        if not isinstance(it, dict):
            continue
        orig = (it.get("original") or "").strip()
        sug = (it.get("suggested") or "").strip()
        if orig and sug and _norm_cmp(orig) == _norm_cmp(sug):
            continue
        it["applyable"] = bool(orig and sug and orig in (body or ""))
        cleaned.append(it)
    return cleaned


@router.post("/projects/{project_id}/chapter-review")
async def review_chapter(project_id: str, request: ChapterReviewRequest, user: dict = Depends(require_auth)):
    """
    章节AI审核

    对章节进行全面或专项审核，返回问题列表和改进建议
    """
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 读取章节内容
    chapter_file = os.path.join(project_dir, "章节", f"卷{request.volume}", f"第{request.chapter:03d}章.md")
    if not os.path.exists(chapter_file):
        raise HTTPException(status_code=404, detail="Chapter not found")
    
    with open(chapter_file, "r", encoding="utf-8") as f:
        content = f.read()
    
    # 提取正文
    body_content = content
    if "## 正文" in body_content:
        body_content = body_content.split("## 正文")[1]
    if "---" in body_content:
        body_content = body_content.split("---")[0]
    body_content = body_content.strip()

    # 正文指纹：正文没变时直接复用上次审校结果。
    # 反复点"审校"是常见动作（哪怕只改一个字也要重看一次），每次重跑 12–25 秒纯属浪费。
    body_hash = hashlib.sha256(body_content.encode("utf-8")).hexdigest()[:16]
    review_dir = os.path.join(project_dir, "审核记录")
    review_file = os.path.join(review_dir, f"卷{request.volume}_第{request.chapter:03d}章_{request.review_type}.json")
    if not request.force and os.path.exists(review_file):
        try:
            with open(review_file, "r", encoding="utf-8") as f:
                cached = json.load(f)
            if cached.get("body_hash") == body_hash:
                return {
                    "success": True,
                    "cached": True,
                    "review_time": cached.get("review_time"),
                    "score": cached.get("score", 0),
                    "issues": cached.get("issues", []),
                    "summary": cached.get("summary", ""),
                }
        except Exception as e:
            logging.getLogger(__name__).warning(f"审校缓存不可用，改为重跑：{e}")

    # 加载记忆和真相数据
    get_memory_manager(project_id)
    tm = get_truth_manager(project_id)
    
    # 获取角色名字
    names_file = os.path.join(project_dir, "names.json")
    default_names = {"protagonist": "萧远行", "heroine": "苏晚晴"}
    if os.path.exists(names_file):
        with open(names_file, "r", encoding="utf-8") as f:
            default_names = json.load(f)
    
    # 获取世界观
    worldview_file = os.path.join(project_dir, "创作资料", "世界观手册.md")
    worldview = ""
    if os.path.exists(worldview_file):
        with open(worldview_file, "r", encoding="utf-8") as f:
            worldview = f.read()
    
    # 调用校审Agent进行审核
    agent = agents.get("校审")
    if not agent:
        return {"success": False, "error": "校审Agent未初始化"}
    
    # 构建审核提示
    review_type_labels = {
        "all": "全面审核",
        "character": "角色一致性审核",
        "plot": "剧情逻辑审核",
        "style": "文风审核",
        "consistency": "世界观一致性审核"
    }
    
    review_prompt = f"""## 审核任务
对以下章节进行{review_type_labels.get(request.review_type, '全面')}。

## 章节内容
{body_content[:5000]}

## 章节信息
- 卷：{request.volume}
- 章：{request.chapter}
- 主角：{default_names.get('protagonist')}
- 女主：{default_names.get('heroine')}

## 相关背景
世界观设定：
{worldview[:1000] if worldview else '暂无'}

## 审核要求
请仔细阅读章节内容，发现并报告以下问题：

1. **角色问题**：人名错误、性格不一致、行为逻辑问题
2. **剧情问题**：逻辑漏洞、前后矛盾、节奏问题
3. **文风问题**：重复用词、句式单一、AI痕迹
4. **一致性问题**：与已有设定冲突

## 数量与长度（直接决定本次审核耗时，请严格遵守）
- issues 最多 8 条：error 不限；warning 最多 4 条；suggestion 最多 2 条
- 每条 original / suggested 不超过 60 字，reason 不超过 40 字
- summary 不超过 80 字
- 只报确实需要改的问题，不要为凑数复述情节

## 输出格式
请按以下JSON格式输出：
{{
    "score": 85,  // 1-100的质量评分
    "issues": [
        {{
            "type": "error|warning|suggestion",
            "category": "角色|剧情|文风|一致性",
            "location": "具体位置描述",
            "original": "原文摘录",
            "suggested": "建议修改",
            "reason": "问题说明"
        }}
    ],
    "summary": "整体评价"
}}
直接输出JSON，不要有其他内容。"""

    try:
        result = await agent.call_model(review_prompt)
        response_text = result.get("response", result.get("content", ""))
        
        # 解析JSON响应
        import re
        json_match = re.search(r'\{[\s\S]*\}', response_text)
        if json_match:
            review_data = json.loads(json_match.group())

            # 建议先过一遍有效性检查：空转建议（原句=建议）不落盘也不返回，
            # 找不到原文的建议保留展示但不给"应用修改"按钮。
            raw_issues = review_data.get("issues") or []
            review_data["issues"] = _sanitize_review_issues(raw_issues, body_content)

            # 保存审核记录（写正文指纹，下次正文未变可直接复用）
            os.makedirs(review_dir, exist_ok=True)
            review_time = datetime.now().isoformat()
            with open(review_file, "w", encoding="utf-8") as f:
                json.dump({
                    "volume": request.volume,
                    "chapter": request.chapter,
                    "review_type": request.review_type,
                    "review_time": review_time,
                    "body_hash": body_hash,
                    **review_data
                }, f, ensure_ascii=False, indent=2)

            return {
                "success": True,
                "cached": False,
                "review_time": review_time,
                **review_data
            }
        else:
            return {
                "success": False,
                "error": "无法解析审核结果",
                "raw_response": response_text[:500]
            }
    except json.JSONDecodeError as e:
        return {
            "success": False,
            "error": f"JSON解析失败: {str(e)}",
            "raw_response": response_text[:500] if 'response_text' in dir() else ""
        }
    except Exception as e:
        return {"success": False, "error": str(e)}

class ChapterFixRequest(BaseModel):
    """章节修复请求"""
    volume: int
    chapter: int
    fixes: List[Dict[str, str]]  # [{"id": "xxx", "action": "apply|ignore"}]

@router.post("/projects/{project_id}/chapter-fix")
async def fix_chapter(project_id: str, request: ChapterFixRequest, user: dict = Depends(require_auth)):
    """
    批量修复章节问题
    
    根据审核结果批量应用或忽略修复建议
    """
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 读取章节内容
    chapter_file = os.path.join(project_dir, "章节", f"卷{request.volume}", f"第{request.chapter:03d}章.md")
    if not os.path.exists(chapter_file):
        raise HTTPException(status_code=404, detail="Chapter not found")
    
    with open(chapter_file, "r", encoding="utf-8") as f:
        original_content = f.read()
    
    # 创建版本备份
    version_dir = os.path.join(project_dir, "版本记录", f"卷{request.volume}", f"第{request.chapter:03d}章")
    os.makedirs(version_dir, exist_ok=True)
    
    backup_file = os.path.join(version_dir, f"v_{datetime.now().strftime('%Y%m%d_%H%M%S')}_pre_fix.md")
    with open(backup_file, "w", encoding="utf-8") as f:
        f.write(original_content)
    
    # 处理修复
    new_content = original_content
    applied_count = 0
    ignored_count = 0
    errors = []
    
    for fix in request.fixes:
        fix_id = fix.get("id", "")
        action = fix.get("action", "")
        original = fix.get("original", "")
        suggested = fix.get("suggested", "")
        
        if action == "ignore":
            ignored_count += 1
            continue
        
        if action == "apply" and original and suggested:
            if original in new_content:
                new_content = new_content.replace(original, suggested)
                applied_count += 1
            else:
                errors.append(f"ID {fix_id}: 找不到原文")
    
    # 保存修改后的内容
    with open(chapter_file, "w", encoding="utf-8") as f:
        f.write(new_content)
    
    # 记录修改日志
    logs_dir = os.path.join(project_dir, "修改记录")
    os.makedirs(logs_dir, exist_ok=True)
    
    log_file = os.path.join(logs_dir, "modifications.json")
    logs = []
    if os.path.exists(log_file):
        with open(log_file, "r", encoding="utf-8") as f:
            logs = json.load(f)
    
    logs.append({
        "timestamp": datetime.now().isoformat(),
        "volume": request.volume,
        "chapter": request.chapter,
        "action": "batch_fix",
        "applied": applied_count,
        "ignored": ignored_count,
        "errors": errors,
        "user": user.get("username", "unknown")
    })
    
    with open(log_file, "w", encoding="utf-8") as f:
        json.dump(logs, f, ensure_ascii=False, indent=2)
    
    return {
        "success": True,
        "applied": applied_count,
        "ignored": ignored_count,
        "errors": errors,
        "chapter_id": f"{request.volume}-{request.chapter}"
    }
