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
    
    # 为每个项目计算实际章节字数（统一走 scan_chapter_words，与 /progress、/dashboard 同源）
    from src.utils.word_stats import scan_chapter_words
    for project in projects:
        project_id = project.get('project_id')
        if project_id:
            project_dir = os.path.join(project_manager.projects_root, project_id)
            try:
                scan = scan_chapter_words(project_dir)
                project['actual_words'] = scan["total_words"]
                chapters = scan.get("chapters") or []
                # 真实进度：章数与实际有内容的卷数都从磁盘算，不用 project.json 的静态配置
                project['actual_chapter_count'] = len(chapters)
                project['actual_volume_count'] = len({c.get("volume") for c in chapters if c.get("volume")})
                # project.json 的 status 从创建后就没人更新过（永远 init），
                # 导致写了几十万字仍显示"待初始化"。这里按真实产物给出可核验状态。
                if scan["total_words"] > 0 and (project.get('status') or 'init') == 'init':
                    project['status'] = 'writing'
            except Exception:
                project['actual_words'] = 0
                project['actual_chapter_count'] = 0
                project['actual_volume_count'] = 0
    
    return {"projects": projects}

@router.get("/projects/{project_id}")
async def get_project(project_id: str, user: dict = Depends(require_auth)):
    """获取项目详情"""
    project_id = _validate_project_id(project_id)
    result = project_manager.load_project(project_id)
    if not result:
        raise HTTPException(status_code=404, detail="Project not found")
    data = result.to_dict()
    # 与 /projects 列表同一口径：project.json 的 status 从创建后不再更新，
    # 详情也要按真实产物派生，否则列表显示"写作中"、工作台仍显示"待初始化"。
    try:
        from src.utils.word_stats import scan_chapter_words
        scan = scan_chapter_words(os.path.join(project_manager.projects_root, project_id))
        chapters = scan.get("chapters") or []
        data['actual_words'] = scan["total_words"]
        data['actual_chapter_count'] = len(chapters)
        data['actual_volume_count'] = len({c.get("volume") for c in chapters if c.get("volume")})
        if scan["total_words"] > 0 and (data.get('status') or 'init') == 'init':
            data['status'] = 'writing'
    except Exception:
        pass
    return {"project": data}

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

    # 角色数口径统一：档案卡只覆盖主要角色（本项目 2 个），世界状态里有 16 个。
    # 概览若只数档案，就会和角色面板（16）对不上，这里取两者较大者。
    try:
        truth = get_truth_manager(project_id)
        ws_chars = len([
            n for n, v in (truth.world_state.characters or {}).items()
            if str((v.get("kind") if isinstance(v, dict) else "") or "").strip() != "职务"
        ])
        if ws_chars > character_count:
            character_count = ws_chars
            has_characters = True
    except Exception:
        logging.getLogger(__name__).warning("resources: 角色数合并失败", exc_info=True)
    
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
    review_dirs = [os.path.join(project_dir, "审核记录"), os.path.join(project_dir, "审校记录")]
    has_reviews = any(os.path.isdir(d) for d in review_dirs)
    review_count = 0
    reviewed_chapters = set()
    import re
    for review_dir in review_dirs:
        if not os.path.isdir(review_dir):
            continue
        for _dirpath, _dirs, files in os.walk(review_dir):
            for filename in files:
                if not filename.endswith(('.md', '.json')):
                    continue
                review_count += 1
                # 解析文件名，提取卷号和章节号（审核记录 json 与 审校记录 md 同格式）
                match = re.search(r'卷(\d+)_第(\d+)章', filename)
                if match:
                    reviewed_chapters.add((int(match.group(1)), int(match.group(2))))
    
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
    
    # 角色档案只覆盖少数角色（本项目 2 个），而世界状态里有 16 个。面板按档案渲染，
    # 就会和概览上的角色数对不上（2 vs 16）。这里把未建档的动态角色补进来，
    # 标 source=world_state、type=dynamic，档案卡字段留空以保持前端结构兼容。
    try:
        from src.api.deps import get_truth_manager
        truth = get_truth_manager(project_id)
        existing = {c.get("name") for c in characters}
        for name, v in (truth.world_state.characters or {}).items():
            kind = str((v.get("kind") if isinstance(v, dict) else "") or "").strip()
            if name in existing or kind == "职务":
                continue
            status = v.get("status") if isinstance(v, dict) else ""
            characters.append({
                "filename": "",
                "name": name,
                "type": "dynamic",
                "type_label": "角色（世界状态）",
                "summary": str(status or "")[:200],
                "word_count": 0,
                "content": "",
                "source": "world_state",
            })
    except Exception:
        logging.getLogger(__name__).warning("characters/list: 世界状态合并失败", exc_info=True)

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

@router.get("/projects/{project_id}/setting-archive")
async def get_setting_archive(project_id: str, user: dict = Depends(require_auth)):
    """获取项目设定档案（各创作阶段生成内容的查看入口）：世界观 / 大纲 / 角色

    现行结构：设定库/世界观.md、设定库/大纲.md、设定库/角色.md（对话/意图生成落点）
    兼容旧结构：创作资料/世界观手册.md、创作资料/角色档案/*.md、大纲/总大纲.md
    """
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")

    def read_if_exists(path: str) -> Optional[str]:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return f.read()
        return None

    worldview = (
        read_if_exists(os.path.join(project_dir, "设定库", "世界观.md"))
        or read_if_exists(os.path.join(project_dir, "创作资料", "世界观手册.md"))
    )
    outline = (
        read_if_exists(os.path.join(project_dir, "设定库", "大纲.md"))
        or read_if_exists(os.path.join(project_dir, "大纲", "总大纲.md"))
    )
    # 兼容章节级大纲：大纲/卷N_第NNN章_大纲.md（与 _project_status 的 has_outline 判定一致）
    if not outline:
        outline_dir = os.path.join(project_dir, "大纲")
        if os.path.isdir(outline_dir):
            parts = []
            for fn in sorted(os.listdir(outline_dir)):
                if fn.endswith(".md"):
                    body = read_if_exists(os.path.join(outline_dir, fn))
                    if body:
                        parts.append(body.rstrip())
            if parts:
                outline = "\n\n---\n\n".join(parts)

    characters = []
    chars_md = read_if_exists(os.path.join(project_dir, "设定库", "角色.md"))
    if chars_md:
        characters.append({"name": "角色设定", "content": chars_md})
    chars_dir = os.path.join(project_dir, "创作资料", "角色档案")
    if os.path.isdir(chars_dir):
        for fn in sorted(os.listdir(chars_dir)):
            if fn.endswith(".md"):
                content = read_if_exists(os.path.join(chars_dir, fn))
                if content:
                    characters.append({"name": fn.replace(".md", ""), "content": content})

    return {
        "success": True,
        "worldview": worldview,
        "outline": outline,
        "characters": characters,
    }

@router.put("/projects/{project_id}/setting-archive")
async def update_setting_archive(project_id: str, request: dict, user: dict = Depends(require_auth)):
    """修改项目设定档案：覆写 设定库/世界观.md、大纲.md、角色.md（修改前自动备份）"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")

    kind = (request.get("kind") or "").strip()
    content = (request.get("content") or "").strip()
    kind_file = {"worldview": "世界观.md", "outline": "大纲.md", "character": "角色.md"}
    if kind not in kind_file:
        raise HTTPException(status_code=400, detail="kind 必须为 worldview / outline / character")
    if not content:
        raise HTTPException(status_code=400, detail="content 不能为空")

    setting_dir = os.path.join(project_dir, "设定库")
    os.makedirs(setting_dir, exist_ok=True)
    target = os.path.join(setting_dir, kind_file[kind])

    # 修改前自动备份（设定库/备份/<kind>_<时间戳>.md）
    import shutil
    if os.path.exists(target):
        backup_dir = os.path.join(setting_dir, "备份")
        os.makedirs(backup_dir, exist_ok=True)
        stamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        backup_path = os.path.join(backup_dir, f"{kind}_{stamp}.md")
        shutil.copy2(target, backup_path)

    with open(target, "w", encoding="utf-8") as f:
        f.write(content)

    return {"success": True, "kind": kind, "file": kind_file[kind], "word_count": len(content)}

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

_DEMO_SEED_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
    "seed", "demo",
)
_DEMO_MARKER = "is_demo"  # 写入 project.json 的标记，用于防重复


@router.post("/projects/demo/load")
async def load_demo_project(user: dict = Depends(require_auth)):
    """一键载入示例项目《长夜将明》。

    零门槛体验入口：直接使用内置种子数据创建一个内容完整的示例项目，
    无需任何模型 API Key。重复调用时复用当前用户已有的示例项目，不重复创建。
    """
    seed_dir = _DEMO_SEED_DIR
    if not os.path.isdir(seed_dir):
        raise HTTPException(status_code=500, detail="示例项目种子数据缺失（seed/demo）")

    # 防重复：当前用户已有示例项目则直接返回，不重复创建
    allowed = set(get_user_projects(user["id"]))
    for pid in allowed:
        meta_path = os.path.join(project_manager.projects_root, pid, "project.json")
        try:
            if os.path.exists(meta_path):
                with open(meta_path, "r", encoding="utf-8") as f:
                    meta = json.load(f)
                if meta.get(_DEMO_MARKER):
                    existing = next(
                        (p for p in project_manager.list_projects()
                         if p.get("project_id") == pid),
                        meta,
                    )
                    return {
                        "success": True,
                        "project": existing,
                        "reused": True,
                        "message": "示例项目已存在，已为你打开",
                    }
        except Exception:
            continue

    try:
        # 读取种子元数据
        with open(os.path.join(seed_dir, "project.json"), "r", encoding="utf-8") as f:
            meta = json.load(f)
        meta[_DEMO_MARKER] = True
        meta["name"] = meta.get("name") or "示例项目·长夜将明"

        # 复用既有导入逻辑建项目（强制新 id + 字段白名单 + 枚举校验）
        result = project_manager.import_project(meta)
        project_dir = os.path.join(project_manager.projects_root, result.project_id)

        # import_project 按 ProjectInfo 白名单过滤字段，is_demo 会被丢弃；
        # 显式写回磁盘，作为后续防重复判断的依据。
        meta_path = os.path.join(project_dir, "project.json")
        with open(meta_path, "r", encoding="utf-8") as f:
            saved_meta = json.load(f)
        saved_meta[_DEMO_MARKER] = True
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(saved_meta, f, ensure_ascii=False, indent=2)

        # 复制种子目录下全部文本文件（保留相对目录结构）
        copied = []
        for root, _dirs, files in os.walk(seed_dir):
            for filename in files:
                if filename == "project.json":
                    continue
                src_path = os.path.join(root, filename)
                rel = os.path.relpath(src_path, seed_dir)
                dst_path = os.path.join(project_dir, rel)
                os.makedirs(os.path.dirname(dst_path), exist_ok=True)
                with open(src_path, "r", encoding="utf-8") as src, \
                        open(dst_path, "w", encoding="utf-8") as dst:
                    dst.write(src.read())
                copied.append(rel)

        # 关联到当前用户（多用户隔离）
        add_project_to_user(user["id"], result.project_id)
        return {
            "success": True,
            "project": result.to_dict(),
            "reused": False,
            "files": len(copied),
            "message": f"示例项目《{result.name}》已载入（{len(copied)} 个文件）",
        }
    except HTTPException:
        raise
    except Exception as e:
        logging.getLogger(__name__).exception("载入示例项目失败")
        raise HTTPException(status_code=500, detail=f"载入示例项目失败：{e}")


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


# ═══════════════ 封面：生成 / 修改 / 读取（v1.55） ═══════════════

_COVER_DIR = "封面"


def _cover_path(project_dir: str) -> Optional[str]:
    """定位项目封面文件（封面/cover.* 或项目根 cover.*）。"""
    d = os.path.join(project_dir, _COVER_DIR)
    for name in ("cover.png", "cover.jpg", "cover.jpeg", "cover.webp"):
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    for name in ("cover.png", "cover.jpg", "cover.jpeg", "cover.webp"):
        p = os.path.join(project_dir, name)
        if os.path.exists(p):
            return p
    return None


def _set_project_cover(project_id: str, cover_ref: str) -> None:
    """更新 project.json 的 cover 字段（并同步已发布书籍 cover）。空串 = 移除。"""
    info = project_manager._read_project(project_id)
    if info:
        info.cover = cover_ref or None
        with project_manager._lock:
            project_manager._save_project(info)
    try:
        from src.core import platform_store
        for bid, b in platform_store.list_all("books").items():
            if b.get("project_id") == project_id and b.get("cover") != cover_ref:
                b["cover"] = cover_ref
                platform_store.put("books", bid, b)
    except Exception:  # noqa: BLE001
        pass


async def _download_to_file(url: str, dest: str) -> bool:
    """把远程图片 URL 下载到本地文件（封面 AI 生成结果落地）。
    async 版：供 FastAPI async 路由直接 await，避免 sync 包装里
    run_until_complete 在运行中事件循环上报错。"""
    import aiohttp
    try:
        timeout = aiohttp.ClientTimeout(total=300, sock_read=180)
        async with aiohttp.ClientSession(timeout=timeout, trust_env=True) as s:
            async with s.get(url) as r:
                if r.status != 200:
                    return False
                data = await r.read()
                with open(dest, "wb") as f:
                    f.write(data)
                return True
    except Exception:  # noqa: BLE001
        return False


def _local_cover_fallback(project_dir: str, name: str, genre: str, style: str) -> Optional[str]:
    """本地离线封面：Pillow 绘制 3:4 标题封面（无外部依赖，开源 / 无媒体 Key 兜底）。"""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        return None
    try:
        w, h = 600, 800
        # 渐变底（按 genre 取色系）
        palette = {
            "玄幻": [(74, 47, 108), (24, 16, 48)], "仙侠": [(46, 84, 132), (10, 24, 48)],
            "都市": [(66, 96, 118), (18, 28, 38)], "科幻": [(28, 56, 84), (4, 12, 24)],
            "悬疑": [(60, 48, 58), (16, 12, 16)], "言情": [(132, 62, 84), (40, 16, 28)],
            "历史": [(96, 78, 48), (28, 20, 12)], "游戏": [(42, 84, 66), (8, 24, 18)],
        }
        c1, c2 = palette.get(genre, [(52, 66, 96), (14, 20, 34)])
        img = Image.new("RGB", (w, h), c1)
        px = img.load()
        for y in range(h):
            t = y / h
            r = int(c1[0] + (c2[0] - c1[0]) * t)
            g = int(c1[1] + (c2[1] - c1[1]) * t)
            b = int(c1[2] + (c2[2] - c1[2]) * t)
            for x in range(w):
                px[x, y] = (r, g, b)
        d = ImageDraw.Draw(img)
        # 顶部类型 / 风格标签
        try:
            f_tag = ImageFont.truetype("msyh.ttc", 30)
            f_title = ImageFont.truetype("msyhbd.ttc", 60)
            f_sub = ImageFont.truetype("msyh.ttc", 28)
        except Exception:  # noqa: BLE001
            f_tag = f_title = f_sub = ImageFont.load_default()
        tag = f"{genre} · {style}".strip(" ·") or "小说"
        # 注意：ImageDraw 在 RGB 图上会丢弃 fill 的 alpha，写 (255,255,255,30) 会变成实心纯白，
        # 白底配近白文字等于白字压白底。这里直接用实色底 + 深色字保证可读。
        d.rounded_rectangle([36, 40, 36 + len(tag) * 30 + 40, 92], radius=26, fill=(255, 255, 255))
        d.text((56, 52), tag, fill=(74, 47, 108), font=f_tag)
        # 书名（自动换行，最多 2 行）
        name = name or "未命名小说"
        line = ""
        lines = []
        for ch in name:
            if len(line) >= 7:
                lines.append(line)
                line = ""
            line += ch
        lines.append(line)
        lines = lines[:2]
        cy = 300
        for ln in lines:
            d.text((60, cy), ln, fill=(255, 255, 255), font=f_title)
            cy += 84
        # 分隔线 + 占位插画区示意
        d.line([60, cy + 40, w - 60, cy + 40], fill=(255, 255, 255, 60), width=2)
        d.rounded_rectangle([120, cy + 70, w - 120, h - 180], radius=16, outline=(255, 255, 255, 90), width=3)
        # 文案居中：原来固定 x=150，长文案会压出边框右侧。
        caption = "OpenNovel · AI 小说创作"
        tw = d.textlength(caption, font=f_sub)
        box_top, box_bottom = cy + 70, h - 180
        d.text(((w - tw) / 2, (box_top + box_bottom) / 2 - 16), caption, fill=(235, 235, 255), font=f_sub)
        os.makedirs(os.path.join(project_dir, _COVER_DIR), exist_ok=True)
        dest = os.path.join(project_dir, _COVER_DIR, "cover.png")
        img.save(dest, "PNG")
        return dest
    except Exception:  # noqa: BLE001
        return None


@router.get("/projects/{project_id}/cover")
async def get_cover(project_id: str):
    """读取项目封面图片（公开：供 <img> 与市场展示直接加载）。"""
    from fastapi.responses import FileResponse
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    path = _cover_path(project_dir)
    if not path:
        raise HTTPException(status_code=404, detail="项目暂无封面")
    return FileResponse(path, media_type="image/png")


class CoverIn(BaseModel):
    url: Optional[str] = None   # 指定外部封面 URL（或 /projects/{id}/cover 本地引用）


@router.post("/projects/{project_id}/cover")
async def set_cover(project_id: str, request: Request, user: dict = Depends(require_auth)):
    """修改封面：上传图片文件（multipart）或 JSON 指定外部 URL。"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    content_type = (request.headers.get("content-type") or "").lower()
    if "multipart/form-data" in content_type:
        form = await request.form()
        up = form.get("file")
        if up is None or not getattr(up, "filename", None):
            raise HTTPException(status_code=400, detail="请选择要上传的图片文件")
        data = await up.read()
        if len(data) > 10 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="图片超过 10MB")
        os.makedirs(os.path.join(project_dir, _COVER_DIR), exist_ok=True)
        ext = os.path.splitext(up.filename)[1].lower()
        ext = ext if ext in (".png", ".jpg", ".jpeg", ".webp") else ".png"
        dest = os.path.join(project_dir, _COVER_DIR, f"cover{ext}")
        with open(dest, "wb") as f:
            f.write(data)
        # 清理其它扩展名旧封面
        for old in ("cover.png", "cover.jpg", "cover.jpeg", "cover.webp"):
            p = os.path.join(project_dir, _COVER_DIR, old)
            if p != dest and os.path.exists(p):
                try:
                    os.remove(p)
                except OSError:
                    pass
        ref = f"/projects/{project_id}/cover"
        _set_project_cover(project_id, ref)
        return {"ok": True, "cover": ref, "source": "upload"}
    body = await request.json()
    url = (body or {}).get("url")
    if url is not None:
        # 空字符串 = 移除封面；非空 = 指定外部 URL
        _set_project_cover(project_id, url or "")
        return {"ok": True, "cover": url or "", "source": "url" if url else "clear"}
    raise HTTPException(status_code=400, detail="请上传图片文件或提供 url")


@router.post("/projects/{project_id}/cover/generate")
async def generate_cover(project_id: str, user: dict = Depends(require_auth)):
    """自动生成封面：配置 AGNES_API_KEY 时走真实文生图（agnes-image-2.5-flash），
    否则本地 Pillow 生成标题封面（离线可用）。生成后更新项目 cover 并同步已发布书籍。"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    info = project_manager._read_project(project_id)
    name = info.name if info else "未命名小说"
    genre = info.genre if info else "科幻"
    style = info.style if info else ""
    os.makedirs(os.path.join(project_dir, _COVER_DIR), exist_ok=True)
    dest = os.path.join(project_dir, _COVER_DIR, "cover.png")
    source = "ai"
    if getattr(media_generator, "configured", False):
        try:
            prompt = (f"小说封面设计，竖版图书封面 3:4。书名主题：{name}；题材：{genre}；"
                      f"风格：{style or '大气'}。画面有强烈氛围与视觉冲击，构图适合放书名，"
                      f"无文字、无水印、无印章。")
            img = await media_generator.generate_image(prompt, size="1K", ratio="3:4")
            img_url = img.get("url")
            logging.getLogger("src.api.routers.projects").info("cover/generate ai url=%s", img_url)
            if img_url and await _download_to_file(img_url, dest):
                source = "ai"
            else:
                source = "ai_failed"
                logging.getLogger("src.api.routers.projects").warning("cover/generate ai url empty or download failed")
                if not _local_cover_fallback(project_dir, name, genre, style):
                    raise HTTPException(status_code=502, detail="封面生成失败（AI 无返回且本地兜底不可用）")
        except Exception as e:  # noqa: BLE001
            source = "ai_failed"
            logging.getLogger("src.api.routers.projects").exception(
                "cover/generate ai error: %s | base_url=%s | env_AGNES_BASE_URL=%r", e,
                getattr(media_generator, "base_url", "?"),
                os.environ.get("AGNES_BASE_URL"))
            if not _local_cover_fallback(project_dir, name, genre, style):
                raise HTTPException(status_code=502, detail=f"封面生成失败：{str(e)[:120]}")
    else:
        source = "local"
        if not _local_cover_fallback(project_dir, name, genre, style):
            raise HTTPException(status_code=502, detail="本地封面生成不可用（缺 Pillow）")
    ref = f"/projects/{project_id}/cover"
    _set_project_cover(project_id, ref)
    return {"ok": True, "cover": ref, "source": source, "project_id": project_id}


# ── 项目Wiki ──

@router.get("/projects/{project_id}/wiki")
async def get_project_wiki(project_id: str,
                             format: str = "json",
                             user: dict = Depends(require_auth)):
    """获取项目Wiki（自动生成的项目索引）"""
    from src.core.project_wiki import scan_project, generate_wiki_markdown
    
    project_id = _validate_project_id(project_id)
    wiki_data = scan_project(project_id, project_manager.projects_root)
    
    if format == "markdown":
        return {"markdown": generate_wiki_markdown(wiki_data)}
    
    return wiki_data
