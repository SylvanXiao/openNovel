# -*- coding: utf-8 -*-
"""
项目路由（从 main.py 按域拆分生成，勿手改头部）
"""
import sys
import os
import io
import json
import re
import asyncio
import logging
import zipfile
import shutil
from collections import OrderedDict
from datetime import datetime
from typing import Optional, Dict, Any, List

from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends, Request, Header, UploadFile, File, Form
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
    get_user_projects,
)
from src.agents import (
    ShijianAgent, QingceAgent, RensheAgent, BimoAgent,
    JiaoshenAgent, KeyuanAgent, ShiliaoAgent,
)

router = APIRouter(tags=["项目"])

class ProjectCreate(BaseModel):
    """创建项目请求"""
    name: Optional[str] = None  # 书名可选，由AI团队讨论生成
    genre: str
    style: str
    mode: str = "inspiration"
    target_words: int = 500000
    chapter_words: int = 3000  # 每章字数，默认3000
    protagonist_name: Optional[str] = "萧远行"
    heroine_name: Optional[str] = "苏晚晴"
    project_idea: Optional[str] = ""  # 创作构思/简介

async def generate_initial_content(
    project_id: str,
    project_name: str,
    genre: str,
    style: str,
    protagonist_name: str,
    heroine_name: str,
    project_idea: str
):
    """
    后台生成初始内容：世界观和角色档案
    
    在项目创建后自动调用Agent生成：
    1. 世界观手册（世建Agent）
    2. 主角档案（人设Agent）
    3. 女主角档案（人设Agent）
    """
    try:
        project_dir = os.path.join(project_manager.projects_root, project_id)
        
        # 获取项目的记忆管理器
        memory_mgr = get_memory_manager(project_id)
        
        # 1. 生成世界观设定
        if "世建" in agents:
            world_input = {
                "task": "default",
                "project_name": project_name,
                "genre": genre,
                "style": style,
                "era": "",
                "setting": "",
                "special_notes": project_idea or ""
            }
            world_result = await agents["世建"].process(world_input)
            if world_result.success:
                # 保存世界观
                materials_dir = os.path.join(project_dir, "创作资料")
                os.makedirs(materials_dir, exist_ok=True)
                world_file = os.path.join(materials_dir, "世界观手册.md")
                with open(world_file, "w", encoding="utf-8") as f:
                    f.write(world_result.content)
        
        # 2. 生成主角档案
        if "人设" in agents and protagonist_name:
            protagonist_input = {
                "task": "design",
                "project_name": project_name,
                "name": protagonist_name,
                "character_type": "protagonist",
                "genre": genre,
                "style": style,
                "basic_info": {}
            }
            protagonist_result = await agents["人设"].process(protagonist_input)
            if protagonist_result.success:
                # 保存主角档案
                chars_dir = os.path.join(project_dir, "创作资料", "角色档案")
                os.makedirs(chars_dir, exist_ok=True)
                char_file = os.path.join(chars_dir, f"{protagonist_name}.md")
                with open(char_file, "w", encoding="utf-8") as f:
                    f.write(protagonist_result.content)
        
        # 3. 生成女主角档案
        if "人设" in agents and heroine_name:
            heroine_input = {
                "task": "design",
                "project_name": project_name,
                "name": heroine_name,
                "character_type": "heroine",
                "genre": genre,
                "style": style,
                "basic_info": {}
            }
            heroine_result = await agents["人设"].process(heroine_input)
            if heroine_result.success:
                # 保存女主角档案
                chars_dir = os.path.join(project_dir, "创作资料", "角色档案")
                os.makedirs(chars_dir, exist_ok=True)
                char_file = os.path.join(chars_dir, f"{heroine_name}.md")
                with open(char_file, "w", encoding="utf-8") as f:
                    f.write(heroine_result.content)
                    
    except Exception as e:
        # 记录错误但不影响项目创建
        print(f"生成初始内容失败: {e}")

@router.post("/projects")
async def create_project(project: ProjectCreate, background_tasks: BackgroundTasks, user: dict = Depends(require_auth)):
    """创建新项目"""
    try:
        # 如果没有提供书名，使用临时名称
        project_name = project.name or f"未命名-{project.genre}小说"
        
        result = project_manager.create_project(
            name=project_name,
            genre=project.genre,
            style=project.style,
            mode=project.mode,
            target_words=project.target_words,
            chapter_words=project.chapter_words
        )
        
        # 保存项目配置
        project_dir = os.path.join(project_manager.projects_root, result.project_id)
        
        # 保存主角名字配置
        names_config = {
            "protagonist": project.protagonist_name,
            "heroine": project.heroine_name
        }
        with open(os.path.join(project_dir, "names.json"), "w", encoding="utf-8") as f:
            json.dump(names_config, f, ensure_ascii=False, indent=2)
        
        # 保存创作构思
        if project.project_idea:
            with open(os.path.join(project_dir, "idea.txt"), "w", encoding="utf-8") as f:
                f.write(project.project_idea)
        
        # 将项目关联到当前用户（多用户隔离）
        add_project_to_user(user["id"], result.project_id)

        # 启动后台任务生成初始内容（世界观和角色档案）
        background_tasks.add_task(
            generate_initial_content,
            result.project_id,
            project_name,
            project.genre,
            project.style,
            project.protagonist_name or "萧远行",
            project.heroine_name or "苏晚晴",
            project.project_idea or ""
        )
        
        return {
            "success": True, 
            "project": result.to_dict(),
            "needs_book_name": project.name is None  # 标记是否需要AI讨论书名
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/projects")
async def list_projects(scope: str = "active", user: dict = Depends(require_auth)):
    """列出当前用户的项目（active=正常项目 / recycle=回收站），包含实际章节字数（多用户隔离）"""
    if scope == "recycle":
        allowed = set(get_user_projects(user["id"]))
        projects = [p for p in project_manager.list_recycle() if p.get('project_id') in allowed]
        return {"projects": projects}

    allowed = set(get_user_projects(user["id"]))
    projects = [p for p in project_manager.list_projects() if p.get('project_id') in allowed]
    
    # 为每个项目计算实际章节字数
    for project in projects:
        project_id = project.get('project_id')
        if project_id:
            project_dir = os.path.join(project_manager.projects_root, project_id)
            chapters_dir = os.path.join(project_dir, "章节")
            total_words = 0
            
            if os.path.exists(chapters_dir):
                for volume_name in os.listdir(chapters_dir):
                    volume_path = os.path.join(chapters_dir, volume_name)
                    if os.path.isdir(volume_path):
                        for chapter_file in os.listdir(volume_path):
                            if chapter_file.endswith('.md'):
                                chapter_path = os.path.join(volume_path, chapter_file)
                                try:
                                    with open(chapter_path, 'r', encoding='utf-8') as f:
                                        content = f.read()
                                        total_words += len(content)
                                except:
                                    pass
            
            project['actual_words'] = total_words
    
    return {"projects": projects}

@router.get("/projects/{project_id}")
async def get_project(project_id: str, user: dict = Depends(require_auth)):
    """获取项目详情"""
    project_id = _validate_project_id(project_id)
    result = project_manager.load_project(project_id)
    if not result:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"project": result.to_dict()}

@router.get("/projects/{project_id}/resources")
async def get_project_resources(project_id: str, user: dict = Depends(require_auth)):
    """获取项目资源状态"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 检查角色档案（兼容 设定库/角色.md 与 创作资料/角色档案/）
    characters_dir = os.path.join(project_dir, "创作资料", "角色档案")
    has_characters = os.path.exists(characters_dir)
    character_count = 0
    if has_characters:
        character_files = [f for f in os.listdir(characters_dir) if f.endswith('.md')]
        character_count = len(character_files)
    if not has_characters and os.path.exists(os.path.join(project_dir, "设定库", "角色.md")):
        has_characters = True
        character_count = 1
    
    # 检查世界观设定（兼容 设定库/世界观.md 与 创作资料/世界观手册.md）
    worldview_file = os.path.join(project_dir, "设定库", "世界观.md")
    if not os.path.exists(worldview_file):
        worldview_file = os.path.join(project_dir, "创作资料", "世界观手册.md")
    has_worldview = os.path.exists(worldview_file)
    
    # 检查创作资料
    materials_dir = os.path.join(project_dir, "创作资料")
    has_materials = os.path.exists(materials_dir)
    materials_count = 0
    if has_materials:
        # 计算所有md文件
        for root, dirs, files in os.walk(materials_dir):
            materials_count += len([f for f in files if f.endswith('.md')])
    
    # 检查大纲（兼容 设定库/大纲.md 与 项目根/大纲/）
    outline_dir = os.path.join(project_dir, "大纲")
    has_outline = False
    outline_chapters = 0
    if os.path.exists(outline_dir):
        outline_files = [f for f in os.listdir(outline_dir) if f.endswith('.md')]
        outline_chapters = len(outline_files)
        has_outline = outline_chapters > 0
    if not has_outline and os.path.exists(os.path.join(project_dir, "设定库", "大纲.md")):
        has_outline = True
        outline_chapters = 1
    
    # 检查章节
    chapters_dir = os.path.join(project_dir, "章节")
    has_chapters = os.path.exists(chapters_dir)
    chapter_count = 0
    if has_chapters:
        for root, dirs, files in os.walk(chapters_dir):
            chapter_count += len([f for f in files if f.endswith('.md')])
    
    # 检查审核记录
    review_dir = os.path.join(project_dir, "审核记录")
    has_reviews = os.path.exists(review_dir)
    review_count = 0
    reviewed_chapters = set()
    if has_reviews:
        for filename in os.listdir(review_dir):
            if filename.endswith('.md'):
                review_count += 1
                # 解析审核记录文件名，提取卷号和章节号
                # 格式：卷{volume}_第{chapter:03d}章_{review_type}.md
                import re
                match = re.search(r'卷(\d+)_第(\d+)章', filename)
                if match:
                    vol = int(match.group(1))
                    chap = int(match.group(2))
                    reviewed_chapters.add((vol, chap))
    
    return {
        "hasCharacters": has_characters and character_count > 0,
        "hasWorldview": has_worldview,
        "hasOutline": bool(has_outline),
        "hasChapters": has_chapters and chapter_count > 0,
        "hasReviews": has_reviews and review_count > 0,
        "characterCount": character_count,
        "outlineChapters": outline_chapters,
        "chapterCount": chapter_count,
        "reviewCount": review_count,
        "reviewedChapters": list([{"volume": v, "chapter": c} for v, c in reviewed_chapters]),
    }

@router.get("/projects/{project_id}/characters/list")
async def get_characters_list(project_id: str, user: dict = Depends(require_auth)):
    """获取角色档案列表（含内容摘要）"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    characters_dir = os.path.join(project_dir, "创作资料", "角色档案")
    characters = []
    
    if os.path.exists(characters_dir):
        for filename in os.listdir(characters_dir):
            if filename.endswith('.md'):
                filepath = os.path.join(characters_dir, filename)
                with open(filepath, "r", encoding="utf-8") as f:
                    content = f.read()
                
                # 提取角色名和类型
                char_type = "角色"
                char_name = filename.replace('.md', '')
                if filename.startswith("主角-"):
                    char_type = "protagonist"
                    char_name = filename.replace("主角-", "").replace('.md', '')
                elif filename.startswith("女主-"):
                    char_type = "heroine"
                    char_name = filename.replace("女主-", "").replace('.md', '')
                elif filename.startswith("反派-"):
                    char_type = "antagonist"
                    char_name = filename.replace("反派-", "").replace('.md', '')
                elif filename.startswith("配角-"):
                    char_type = "supporting"
                    char_name = filename.replace("配角-", "").replace('.md', '')
                
                # 提取摘要（前200字）
                summary = content[:200] + "..." if len(content) > 200 else content
                
                characters.append({
                    "filename": filename,
                    "name": char_name,
                    "type": char_type,
                    "type_label": {"protagonist": "主角", "heroine": "女主", "antagonist": "反派", "supporting": "配角"}.get(char_type, "角色"),
                    "summary": summary,
                    "word_count": len(content),
                    "content": content,
                })
    else:
        # 兼容新结构：设定库/角色.md 单文件
        role_file = os.path.join(project_dir, "设定库", "角色.md")
        if os.path.exists(role_file):
            with open(role_file, "r", encoding="utf-8") as f:
                content = f.read()
            summary = content[:200] + "..." if len(content) > 200 else content
            characters.append({
                "filename": "角色.md",
                "name": "角色设定",
                "type": "character",
                "type_label": "角色",
                "summary": summary,
                "word_count": len(content),
                "content": content,
            })
    
    return {"success": True, "characters": characters}

@router.get("/projects/{project_id}/worldview")
async def get_worldview(project_id: str, user: dict = Depends(require_auth)):
    """获取世界观设定内容（设定库/世界观.md 优先，兼容旧创作资料/世界观手册.md）"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    worldview_file = os.path.join(project_dir, "设定库", "世界观.md")
    if not os.path.exists(worldview_file):
        worldview_file = os.path.join(project_dir, "创作资料", "世界观手册.md")
    
    if not os.path.exists(worldview_file):
        return {"success": True, "has_worldview": False, "content": ""}
    
    with open(worldview_file, "r", encoding="utf-8") as f:
        content = f.read()
    
    # 提取摘要
    summary = content[:300] + "..." if len(content) > 300 else content
    
    return {
        "success": True, 
        "has_worldview": True, 
        "content": content,
        "summary": summary,
        "word_count": len(content)
    }

@router.get("/projects/{project_id}/idea")
async def get_project_idea(project_id: str, user: dict = Depends(require_auth)):
    """获取项目构思"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    idea_file = os.path.join(project_dir, "idea.txt")
    
    if not os.path.exists(idea_file):
        return {"success": True, "has_idea": False, "content": ""}
    
    with open(idea_file, "r", encoding="utf-8") as f:
        content = f.read()
    
    return {
        "success": True, 
        "has_idea": True, 
        "content": content,
        "word_count": len(content)
    }

@router.get("/projects/{project_id}/book-name")
async def get_project_book_name(project_id: str, user: dict = Depends(require_auth)):
    """获取项目书名"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    book_name_file = os.path.join(project_dir, "book_name.json")
    
    if not os.path.exists(book_name_file):
        # 尝试从项目信息获取
        project = project_manager.load_project(project_id)
        if project and project.name:
            return {
                "success": True, 
                "has_book_name": True, 
                "book_name": project.name,
                "source": "project"
            }
        return {"success": True, "has_book_name": False, "book_name": ""}
    
    with open(book_name_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    book_name = data.get("main_name", "")
    
    return {
        "success": True, 
        "has_book_name": bool(book_name), 
        "book_name": book_name,
        "platform_names": data.get("platform_names", {}),
        "source": "file"
    }

@router.get("/projects/{project_id}/materials")
async def get_materials_list(project_id: str, user: dict = Depends(require_auth)):
    """获取创作资料列表"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    materials_dir = os.path.join(project_dir, "创作资料")
    materials = []
    
    if os.path.exists(materials_dir):
        for root, dirs, files in os.walk(materials_dir):
            for filename in files:
                if filename.endswith('.md'):
                    filepath = os.path.join(root, filename)
                    rel_path = os.path.relpath(filepath, materials_dir)
                    
                    with open(filepath, "r", encoding="utf-8") as f:
                        content = f.read()
                    
                    # 确定资料类型
                    material_type = "其他"
                    if "角色档案" in rel_path:
                        material_type = "角色档案"
                    elif "世界观" in filename:
                        material_type = "世界观"
                    elif "设定" in filename:
                        material_type = "设定"
                    
                    materials.append({
                        "filename": filename,
                        "path": rel_path,
                        "type": material_type,
                        "summary": content[:150] + "..." if len(content) > 150 else content,
                        "word_count": len(content),
                        "content": content,
                    })
    
    return {"success": True, "materials": materials, "count": len(materials)}

@router.delete("/projects/{project_id}")
async def delete_project(project_id: str, user: dict = Depends(require_auth)):
    """删除项目 → 移入回收站（软删，保留 90 天到期自动清空；可恢复）"""
    project_id = _validate_project_id(project_id)
    # 先检查项目是否存在
    result = project_manager.load_project(project_id)
    if not result:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 软删（移入回收站）
    success = project_manager.soft_delete_project(project_id)
    if success:
        return {"success": True, "message": f"项目 {project_id} 已移入回收站（保留 90 天）"}
    else:
        raise HTTPException(status_code=500, detail="移入回收站失败")

class ProjectUpdate(BaseModel):
    """更新项目请求（编辑项目）"""
    name: Optional[str] = None
    genre: Optional[str] = None
    style: Optional[str] = None
    target_words: Optional[int] = None
    chapter_words: Optional[int] = None

@router.patch("/projects/{project_id}")
async def update_project(project_id: str, body: ProjectUpdate, user: dict = Depends(require_auth)):
    """编辑项目信息（书名 / 类型 / 风格 / 目标字数 / 每章字数）"""
    project_id = _validate_project_id(project_id)
    payload = {k: v for k, v in body.model_dump().items() if v is not None}
    if not payload:
        raise HTTPException(status_code=400, detail="无可更新字段")
    result = project_manager.update_project(project_id, **payload)
    if not result:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"success": True, "project": result.to_dict()}

class ProjectImport(BaseModel):
    """导入项目请求：project 为完整 project.json 字段（name 必填）"""
    project: Dict[str, Any]
    idea: Optional[str] = None  # 创作构思（可选，写入 idea.txt）

@router.post("/projects/import")
async def import_project(body: ProjectImport, user: dict = Depends(require_auth)):
    """导入项目（JSON）：以外部 project.json 字段新建项目并关联当前用户"""
    try:
        if not body.project.get("name"):
            raise HTTPException(status_code=400, detail="导入项目缺少 name 字段")
        result = project_manager.import_project(body.project)
        project_dir = os.path.join(project_manager.projects_root, result.project_id)
        # 写入创作构思（若提供）
        if body.idea:
            with open(os.path.join(project_dir, "idea.txt"), "w", encoding="utf-8") as f:
                f.write(body.idea)
        # 关联到当前用户（多用户隔离）
        add_project_to_user(user["id"], result.project_id)
        return {"success": True, "project": result.to_dict(), "message": f"项目《{result.name}》导入成功"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ZIP 整包导入：安全解压 + 项目结构识别
_ZIP_MAX_BYTES = 50 * 1024 * 1024  # 50MB 上限
_ZIP_ALLOWED_EXTS = {".md", ".txt", ".json", ".yaml", ".yml", ".csv"}

@router.post("/projects/import/zip")
async def import_project_zip(
    file: UploadFile = File(...),
    name: Optional[str] = Form(None),
    idea: Optional[str] = Form(None),
    user: dict = Depends(require_auth),
):
    """导入项目（ZIP 整包）：章节/设定库/角色/成书等目录结构与 project.json 一起导入。
    zip 根可为项目目录本身（单层公共目录自动剥离）。"""
    try:
        raw = await file.read()
        if len(raw) > _ZIP_MAX_BYTES:
            raise HTTPException(status_code=413, detail="ZIP 包超过 50MB 上限")
        if len(raw) == 0:
            raise HTTPException(status_code=400, detail="ZIP 包为空")
        zf = zipfile.ZipFile(io.BytesIO(raw))
        # 安全校验：拒绝路径穿越 / 绝对路径
        entries = []
        for info in zf.infolist():
            norm = info.filename.replace("\\", "/")
            if norm.startswith("/") or ".." in norm.split("/"):
                raise HTTPException(status_code=400, detail=f"ZIP 包含非法路径：{info.filename}")
            entries.append(norm)
        if not entries:
            raise HTTPException(status_code=400, detail="ZIP 包为空")

        # 剥离顶层公共目录（zip 根为单个项目文件夹时）
        tops = {e.split("/")[0] for e in entries if "/" in e}
        strip = 0
        if len(tops) == 1:
            strip = len(list(tops)[0]) + 1

        # 解析元数据：project.json（可选）
        meta: Dict[str, Any] = {}
        for e in entries:
            rel = e[strip:] if strip else e
            if rel == "project.json":
                meta = json.loads(zf.read(e).decode("utf-8", errors="replace"))
                break
        if not meta:
            if not name:
                raise HTTPException(status_code=400, detail="ZIP 内无 project.json 且未提供 name 字段")
            meta = {"name": name}
        elif name:
            meta["name"] = name

        # 以 project.json 字段建项目（name 必填）
        if not meta.get("name"):
            raise HTTPException(status_code=400, detail="导入项目缺少 name 字段")
        result = project_manager.import_project(meta)
        project_dir = os.path.join(project_manager.projects_root, result.project_id)

        # 解压文本类文件到项目目录（跳过元数据与系统文件）
        copied = 0
        for e in entries:
            rel = e[strip:] if strip else e
            if not rel or rel == "project.json":
                continue
            base = os.path.basename(rel)
            if base in (".DS_Store", "Thumbs.db") or rel.startswith("__MACOSX/"):
                continue
            ext = os.path.splitext(base)[1].lower()
            if ext not in _ZIP_ALLOWED_EXTS:
                continue  # 仅导入文本类文件，忽略二进制资源
            target = os.path.join(project_dir, rel)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with zf.open(e) as src, open(target, "w", encoding="utf-8") as dst:
                dst.write(src.read().decode("utf-8", errors="replace"))
            copied += 1
        zf.close()

        # 写入创作构思（若提供）
        if idea:
            with open(os.path.join(project_dir, "idea.txt"), "w", encoding="utf-8") as f:
                f.write(idea)
        # 关联到当前用户（多用户隔离）
        add_project_to_user(user["id"], result.project_id)
        return {
            "success": True,
            "project": result.to_dict(),
            "message": f"项目《{result.name}》导入成功（文本文件 {copied} 个）",
        }
    except HTTPException:
        raise
    except zipfile.BadZipFile:
        raise HTTPException(status_code=400, detail="不是有效的 ZIP 文件")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/projects/{project_id}/restore")
async def restore_project(project_id: str, user: dict = Depends(require_auth)):
    """从回收站恢复项目"""
    project_id = _validate_project_id(project_id)
    success = project_manager.restore_project(project_id)
    if success:
        return {"success": True, "message": f"项目 {project_id} 已恢复"}
    else:
        raise HTTPException(status_code=404, detail="项目不存在或无法恢复")

@router.delete("/projects/{project_id}/permanent")
async def permanent_delete_project(project_id: str, user: dict = Depends(require_auth)):
    """彻底删除项目（回收站内使用，不可恢复）"""
    project_id = _validate_project_id(project_id)
    success = project_manager.permanent_delete_project(project_id)
    if success:
        return {"success": True, "message": f"项目 {project_id} 已彻底删除"}
    else:
        raise HTTPException(status_code=404, detail="项目不存在或无法删除")

class ChatRequest(BaseModel):
    """对话请求"""
    agent_id: str
    message: str
    project_id: Optional[str] = None

@router.post("/projects/{project_id}/chat")
async def chat_with_agent(project_id: str, request: ChatRequest, user: dict = Depends(require_auth)):
    """与 AI Agent 对话"""
    project_id = _validate_project_id(project_id)
    try:
        # 获取 Agent
        agent_name = request.agent_id
        if agent_name not in agents:
            # 尝试映射常见的 agent_id
            agent_map = {
                "shijian": "世建",
                "qingce": "情策",
                "renshe": "人设",
                "bimo": "笔墨",
                "jiaoshen": "校审",
                "keyuan": "科渊",
                "shiliao": "史料",
            }
            agent_name = agent_map.get(agent_name.lower(), agent_name)
        
        if agent_name not in agents:
            return {"response": f"未找到 Agent: {request.agent_id}，可用 Agent: {list(agents.keys())}"}
        
        agent = agents[agent_name]
        
        # 设置记忆管理器
        get_memory_manager(project_id)
        
        # 加载项目信息
        project = project_manager.load_project(project_id)
        project_name = project.name if project else "未命名小说"
        genre = project.genre if project else "科幻"
        style = project.style if project else ""
        
        # 构建输入
        input_data = {
            "task": "discuss",
            "topic": request.message,
            "project_name": project_name,
            "genre": genre,
            "style": style,
            "context": "",
        }
        
        # 调用 Agent
        result = await agent.process(input_data)
        
        if result.success:
            return {"response": result.content}
        else:
            return {"response": f"Agent 处理失败: {result.error or '未知错误'}"}
            
    except Exception as e:
        return {"response": f"对话出错: {str(e)}"}

@router.get("/projects/{project_id}/progress")
async def get_progress(project_id: str, user: dict = Depends(require_auth)):
    """获取项目进度"""
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    progress = project_manager.get_progress(project_id)
    workflow_progress = workflow_engine.get_progress() if workflow_engine else {}
    return {
        "project_progress": progress,
        "workflow_progress": workflow_progress
    }
