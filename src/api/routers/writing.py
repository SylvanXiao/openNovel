# -*- coding: utf-8 -*-
"""
写作路由（从 main.py 按域拆分生成，勿手改头部）
"""
import sys
import os
import json
import re
import hashlib
import asyncio
import logging
import time
from collections import OrderedDict
from datetime import datetime
from typing import Optional, Dict, Any, List

from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends, Request, Header
from fastapi.responses import StreamingResponse, JSONResponse
from pydantic import BaseModel, StrictInt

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
from src.utils.chapter_context import build_writing_context
from src.utils.output_cleaner import (
    clean_model_output, check_structural_issues, count_effective_chars,
)
from src.utils.relationships import (
    load_relationships, check_semantic_issues, collect_foreign_names, check_name_drift,
)
from src.utils.chapter_titles import extract_chapter_title
from src.utils.word_stats import strip_chapter_title_line
from src.core.chapter_card import (
    load_card as load_chapter_card,
    save_card as save_chapter_card,
    normalize_card as normalize_chapter_card,
    validate_card as validate_chapter_card,
    compose_outline as compose_card_outline,
    forbidden_block,
    load_known_names,
    check_forbidden_words, check_unknown_named_titles,
)

router = APIRouter(tags=["写作"])
logger = logging.getLogger(__name__)

class WorldBuildingInput(BaseModel):
    """世界观构建输入"""
    project_id: str
    era: Optional[str] = ""
    setting: Optional[str] = ""
    special_notes: Optional[str] = ""

class CharacterDesignInput(BaseModel):
    """角色设计输入"""
    project_id: str
    character_type: str  # protagonist, heroine, supporting, antagonist
    name: Optional[str] = ""
    basic_info: Optional[Dict[str, Any]] = None

class OutlineInput(BaseModel):
    """大纲规划输入"""
    project_id: str
    volume_count: Optional[int] = 5
    volume_theme: Optional[str] = ""
    regenerate: Optional[bool] = False  # 是否重新生成（跳过世界观/角色检查）
    exclude_existing: Optional[bool] = True  # 是否排除已有小说内容
    excluded_content: Optional[str] = ""  # 需要排除的已有内容摘要

class ChapterWrite(BaseModel):
    """章节撰写请求"""
    project_id: str
    volume: int
    chapter: int
    outline: str = ""
    character_info: str = ""
    world_info: str = ""

@router.post("/projects/{project_id}/world-building")
async def build_world(project_id: str, request: WorldBuildingInput, user: dict = Depends(require_auth)):
    """构建世界观"""
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 加载记忆管理器
    get_memory_manager(project_id)
    
    # 切换到世界观构建阶段
    workflow_engine.current_phase = Phase.WORLD_BUILDING
    
    # 世建主导构建
    agent = agents.get("世建")
    result = await agent.process({
        "project_name": project_manager.current_project.name,
        "genre": project_manager.current_project.genre,
        "style": project_manager.current_project.style,
        "era": request.era,
        "setting": request.setting,
        "special_notes": request.special_notes
    })
    
    # 协作验证：科渊和史料参与
    collaboration_notes = []
    if result.success:
        world_content = result.content
        genre = project_manager.current_project.genre or ""
        era = request.era or ""
        
        # 科渊验证科学设定（科幻/玄幻/奇幻类需要）
        sci_genres = ["科幻", "奇幻", "玄幻", "仙侠"]
        if any(g in genre for g in sci_genres):
            keyuan = agents.get("科渊")
            if keyuan:
                keyuan_result = await keyuan.process({
                    "task": "discuss",
                    "content": world_content[:2000],  # 截取前2000字
                    "era": era
                })
                if keyuan_result.success:
                    collaboration_notes.append({
                        "agent": "科渊",
                        "feedback": keyuan_result.content[:500]
                    })
        
        # 史料验证历史设定（历史/都市类需要，或指定了时代）
        history_genres = ["历史", "都市"]
        if any(g in genre for g in history_genres) or era:
            shiliao = agents.get("史料")
            if shiliao:
                shiliao_result = await shiliao.process({
                    "task": "discuss",
                    "content": world_content[:2000],
                    "era": era
                })
                if shiliao_result.success:
                    collaboration_notes.append({
                        "agent": "史料",
                        "feedback": shiliao_result.content[:500]
                    })
    
    if result.success:
        # 保存世界观设定
        project_dir = os.path.join(project_manager.projects_root, project_id)
        materials_dir = os.path.join(project_dir, "创作资料")
        os.makedirs(materials_dir, exist_ok=True)
        
        # 如果有协作反馈，附加到世界观文档
        final_content = result.content
        if collaboration_notes:
            final_content += "\n\n---\n\n## 协作反馈\n\n"
            for note in collaboration_notes:
                final_content += f"### {note['agent']}的建议\n{note['feedback']}\n\n"
        
        with open(os.path.join(materials_dir, "世界观手册.md"), "w", encoding="utf-8") as f:
            f.write(final_content)
    
    return {
        "success": result.success,
        "content": result.content if result.success else None,
        "collaboration_notes": collaboration_notes if collaboration_notes else None,
        "error": result.error
    }

@router.post("/projects/{project_id}/character")
async def design_character(project_id: str, request: CharacterDesignInput, user: dict = Depends(require_auth)):
    """设计角色"""
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 加载记忆管理器
    get_memory_manager(project_id)
    
    workflow_engine.current_phase = Phase.CHARACTER_DESIGN
    
    # 加载主角名字
    project_dir = os.path.join(project_manager.projects_root, project_id)
    names_file = os.path.join(project_dir, "names.json")
    default_names = {"protagonist": "林渊", "heroine": "苏雨柔"}
    if os.path.exists(names_file):
        with open(names_file, "r", encoding="utf-8") as f:
            default_names = json.load(f)
    
    # 人设主导设计
    agent = agents.get("人设")
    result = await agent.process({
        "project_name": project_manager.current_project.name,
        "genre": project_manager.current_project.genre,
        "character_type": request.character_type,
        "name": request.name or default_names.get(request.character_type, request.name),
        "basic_info": request.basic_info or {},
        "style": project_manager.current_project.style
    })
    
    if result.success:
        # 保存角色档案
        materials_dir = os.path.join(project_dir, "创作资料", "角色档案")
        os.makedirs(materials_dir, exist_ok=True)
        
        char_type_names = {
            "protagonist": "主角",
            "heroine": "女主", 
            "supporting": "配角",
            "antagonist": "反派"
        }
        filename = f"{char_type_names.get(request.character_type, '角色')}-{request.name or '未命名'}.md"
        with open(os.path.join(materials_dir, filename), "w", encoding="utf-8") as f:
            f.write(result.content)
    
    return {
        "success": result.success,
        "content": result.content if result.success else None,
        "error": result.error
    }

@router.post("/projects/{project_id}/outline")
async def create_outline(project_id: str, request: OutlineInput, user: dict = Depends(require_auth)):
    """创建大纲"""
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 加载记忆管理器
    get_memory_manager(project_id)
    
    workflow_engine.current_phase = Phase.OUTLINE
    
    # 情策主导规划
    agent = agents.get("情策")
    # 使用请求中的卷数，如果没有则使用项目配置中的卷数
    volume_count = request.volume_count or project_manager.current_project.volume_count or 5
    result = await agent.process({
        "project_name": project_manager.current_project.name,
        "genre": project_manager.current_project.genre,
        "style": project_manager.current_project.style,
        "target_words": project_manager.current_project.target_words,
        "volume_count": volume_count,
        "volume_theme": request.volume_theme,
        "skip_world_check": request.regenerate,  # 重新生成时跳过检查
        "skip_char_check": request.regenerate,   # 重新生成时跳过检查
        "exclude_existing": request.exclude_existing,
        "excluded_content": request.excluded_content,
        "chapter_words": project_manager.current_project.chapter_words or 3000,
    })
    
    if result.success:
        # 保存大纲
        project_dir = os.path.join(project_manager.projects_root, project_id)
        outline_dir = os.path.join(project_dir, "大纲")
        os.makedirs(outline_dir, exist_ok=True)
        
        with open(os.path.join(outline_dir, "总大纲.md"), "w", encoding="utf-8") as f:
            f.write(result.content)
    
    return {
        "success": result.success,
        "content": result.content if result.success else None,
        "error": result.error,
        "needs_input": result.needs_input if hasattr(result, 'needs_input') else False,
        "question": result.question if hasattr(result, 'question') and result.question else None
    }

@router.get("/projects/{project_id}/outline")
async def get_outline(project_id: str, user: dict = Depends(require_auth)):
    """获取项目大纲内容"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    outline_file = os.path.join(project_dir, "大纲", "总大纲.md")
    
    if not os.path.exists(outline_file):
        return {"success": True, "has_outline": False, "content": ""}
    
    with open(outline_file, "r", encoding="utf-8") as f:
        content = f.read()
    
    # 提取摘要
    summary = content[:500] + "..." if len(content) > 500 else content
    
    return {
        "success": True, 
        "has_outline": True, 
        "content": content,
        "summary": summary,
        "word_count": len(content)
    }

@router.get("/projects/{project_id}/outline/list")
async def get_outline_list(project_id: str, user: dict = Depends(require_auth)):
    """获取章节规划列表"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    outline_dir = os.path.join(project_dir, "大纲")
    if not os.path.exists(outline_dir):
        return {"success": True, "outlines": []}
    
    outlines = []
    import re
    
    # 遍历大纲目录中的所有md文件
    for filename in sorted(os.listdir(outline_dir)):
        if filename.endswith('.md'):
            filepath = os.path.join(outline_dir, filename)
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()
            
            # 尝试从文件名解析卷号和章节号
            # 支持格式：第1卷.md, 卷1.md, v1.md, 总大纲.md 等
            volume = 0
            chapter = 0
            title = filename.replace('.md', '')
            
            # 匹配 "第X卷第Y章" 或 "卷X_第Y章" 格式
            match = re.search(r'第?(\d+)卷[_\s]*第?(\d+)章?', filename)
            if match:
                volume = int(match.group(1))
                chapter = int(match.group(2))
            else:
                # 匹配 "第X卷" 格式
                match = re.search(r'[第卷vV](\d+)', filename)
                if match:
                    volume = int(match.group(1))
            
            # 从内容中提取标题
            title_match = re.search(r'^#\s*(.+)$', content, re.MULTILINE)
            if title_match:
                title = title_match.group(1).strip()
            
            outlines.append({
                "filename": filename,
                "volume": volume,
                "chapter": chapter,
                "title": title,
                "summary": content[:300] if content else "",
                "word_count": len(content)
            })
    
    # 按卷号和章节号排序
    outlines.sort(key=lambda x: (x["volume"], x["chapter"]))
    
    return {"success": True, "outlines": outlines}

@router.get("/projects/{project_id}/chapters")
async def list_chapters(project_id: str, user: dict = Depends(require_auth)):
    """获取章节列表，包含标题验证和无标题检测"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    chapters_dir = os.path.join(project_dir, "章节")
    if not os.path.exists(chapters_dir):
        return {"success": True, "chapters": [], "total_words": 0, "missing_title_chapters": []}
    
    chapters = []
    total_words = 0
    missing_title_chapters = []  # 无标题章节列表
    import re

    # 章节状态以真实产物为准，不再让前端按"是否当前章节"去猜：
    # 有审核记录 → reviewed；有正文 → draft；没有正文 → empty。
    # 这解决了"同一章选中时显示初稿中、切走后变已完成"的抖动。
    reviewed_chapters = set()
    # 审校产物有两个落点：结构化结果在「审核记录」，定时审校的意见在「审校记录」
    # （含 定时审校/ 子目录，md）。只认前者会让刚跑完审校的章节仍显示「初稿」。
    for sub in ("审核记录", "审校记录"):
        root_dir = os.path.join(project_dir, sub)
        if not os.path.isdir(root_dir):
            continue
        for _dirpath, _dirs, files in os.walk(root_dir):
            for fn in files:
                m = re.match(r"^卷(\d+)_第(\d+)章_.+\.(json|md)$", fn)
                if m:
                    reviewed_chapters.add((int(m.group(1)), int(m.group(2))))

    # 遍历所有卷目录
    for volume_name in sorted(os.listdir(chapters_dir)):
        volume_path = os.path.join(chapters_dir, volume_name)
        if not os.path.isdir(volume_path):
            continue
        
        # 提取卷号
        volume_num = 0
        if volume_name.startswith("卷"):
            try:
                volume_num = int(volume_name[1:])
            except:
                volume_num = 0
        
        # 遍历该卷的所有章节
        for chapter_file in sorted(os.listdir(volume_path)):
            if not chapter_file.endswith('.md'):
                continue
            
            chapter_path = os.path.join(volume_path, chapter_file)
            
            # 提取章节号
            chapter_num = 0
            if chapter_file.startswith("第") and "章" in chapter_file:
                try:
                    chapter_num = int(chapter_file[1:chapter_file.index("章")])
                except:
                    chapter_num = 0
            
            # 读取章节内容获取字数和标题
            with open(chapter_path, "r", encoding="utf-8") as f:
                content = f.read()

            # 字数与章节详情同一口径：剥离首行标题行后的有效字数。
            # 原实现把标题行也算进去，导致列表比详情多 5–8 字（2795 vs 2802、4228 vs 4235）
            word_count = count_effective_chars(strip_chapter_title_line(content))
            total_words += word_count
            
            # 提取标题（统一口径：首行标题行 / Markdown 标题，与 dashboard 一致）
            title = extract_chapter_title(content)
            title_found = bool(title)

            # 判断是否为无标题
            is_missing_title = not title_found
            if is_missing_title:
                title = f"第{chapter_num}章" if chapter_num > 0 else chapter_file.replace('.md', '')
                missing_title_chapters.append({
                    "volume": volume_num,
                    "chapter": chapter_num,
                    "file_path": f"{volume_name}/{chapter_file}",
                    "suggestion": f"建议为第{volume_num}卷第{chapter_num}章添加具体标题"
                })
            
            chapters.append({
                "volume": volume_num,
                "chapter": chapter_num,
                "title": title,
                "word_count": word_count,
                "status": "reviewed" if (volume_num, chapter_num) in reviewed_chapters
                          else ("draft" if word_count > 0 else "empty"),
                "file_path": f"{volume_name}/{chapter_file}",
                "created_at": os.path.getctime(chapter_path),
                "modified_at": os.path.getmtime(chapter_path),
                "has_title": not is_missing_title,
            })
    
    return {
        "success": True,
        "chapters": chapters,
        "total_words": total_words,
        "chapter_count": len(chapters),
        "missing_title_chapters": missing_title_chapters,
        "has_missing_titles": len(missing_title_chapters) > 0
    }

@router.get("/projects/{project_id}/check-protagonist")
async def check_protagonist_name(project_id: str, user: dict = Depends(require_auth)):
    """
    检查所有章节中的主角名字是否正确
    
    遍历所有章节，检查是否使用了错误的主角名字
    """
    project_id = _validate_project_id(project_id)
    import re
    
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    project_dir = os.path.join(project_manager.projects_root, project_id)
    chapters_dir = os.path.join(project_dir, "章节")
    
    # 加载正确的主角名字
    names_file = os.path.join(project_dir, "names.json")
    correct_protagonist = "萧远行"
    if os.path.exists(names_file):
        with open(names_file, "r", encoding="utf-8") as f:
            names = json.load(f)
            correct_protagonist = names.get("protagonist", "萧远行")
    
    if not os.path.exists(chapters_dir):
        return {"success": True, "issues": [], "message": "没有找到章节目录"}
    
    issues = []
    
    # 常见的错误主角名字模式（可根据实际情况扩展）
    wrong_names = ["林小闲", "林远行", "萧行", "萧远", "远行"]
    
    # 遍历所有章节
    for volume_name in sorted(os.listdir(chapters_dir)):
        volume_path = os.path.join(chapters_dir, volume_name)
        if not os.path.isdir(volume_path):
            continue
        
        volume_num = 0
        if volume_name.startswith("卷"):
            try:
                volume_num = int(volume_name[1:])
            except:
                volume_num = 0
        
        for chapter_file in sorted(os.listdir(volume_path)):
            if not chapter_file.endswith('.md'):
                continue
            
            chapter_num = 0
            if chapter_file.startswith("第") and "章" in chapter_file:
                try:
                    chapter_num = int(chapter_file[1:chapter_file.index("章")])
                except:
                    chapter_num = 0
            
            chapter_path = os.path.join(volume_path, chapter_file)
            
            with open(chapter_path, "r", encoding="utf-8") as f:
                content = f.read()
            
            # 检查是否包含错误的主角名字
            for wrong_name in wrong_names:
                if wrong_name in content and wrong_name != correct_protagonist:
                    # 找到错误名字出现的位置
                    lines = content.split('\n')
                    for line_num, line in enumerate(lines):
                        if wrong_name in line:
                            issues.append({
                                "volume": volume_num,
                                "chapter": chapter_num,
                                "wrong_name": wrong_name,
                                "correct_name": correct_protagonist,
                                "line": line_num + 1,
                                "context": line[:100] + "..." if len(line) > 100 else line
                            })
    
    return {
        "success": True,
        "correct_protagonist": correct_protagonist,
        "issues": issues,
        "issue_count": len(issues),
        "message": f"发现 {len(issues)} 处主角名字问题" if issues else "所有章节的主角名字正确"
    }

class FixTitlesRequest(BaseModel):
    """修复章节标题请求"""
    max_chapters: Optional[int] = 0  # 0 表示修复全部
    force: Optional[bool] = False  # 是否强制重新生成所有标题（包括已有标题的章节）

@router.post("/projects/{project_id}/chapters/fix-titles")
async def fix_chapter_titles(project_id: str, request: FixTitlesRequest = FixTitlesRequest()):
    """
    批量修复无标题章节
    
    遍历无标题章节，使用AI生成标题并更新文件
    """
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    project_dir = os.path.join(project_manager.projects_root, project_id)
    chapters_dir = os.path.join(project_dir, "章节")
    
    if not os.path.exists(chapters_dir):
        return {"success": False, "message": "没有找到章节目录", "fixed": 0}
    
    bimo_agent = agents.get("笔墨")
    if not bimo_agent:
        raise HTTPException(status_code=500, detail="笔墨Agent未初始化")
    
    fixed_count = 0
    errors = []
    import re
    
    # 辅助函数：检查标题是否有效（与list_chapters保持一致）
    def is_valid_title(t):
        if not t or t == "无标题":
            return False
        if re.match(r'^第[0-9一二三四五六七八九十百千零]+章$', t):
            return False
        if re.match(r'^第[0-9一二三四五六七八九十百千零]+卷\s*第[0-9一二三四五六七八九十百千零]+章$', t):
            return False
        clean = re.sub(r'^第[0-9一二三四五六七八九十百千零]+卷[\s]*', '', t)
        clean = re.sub(r'^第[0-9一二三四五六七八九十百千零]+章[：:\s]*', '', clean).strip()
        return len(clean) > 0
    
    # 辅助函数：清理标题前缀
    def clean_title_prefix(t):
        t = re.sub(r'^第[0-9一二三四五六七八九十百千零]+卷[\s]*', '', t)
        t = re.sub(r'^第[0-9一二三四五六七八九十百千零]+章[：:\s]*', '', t).strip()
        return t
    
    # 遍历所有卷目录
    for volume_name in sorted(os.listdir(chapters_dir)):
        volume_path = os.path.join(chapters_dir, volume_name)
        if not os.path.isdir(volume_path):
            continue
        
        # 提取卷号
        volume_num = 0
        if volume_name.startswith("卷"):
            try:
                volume_num = int(volume_name[1:])
            except:
                volume_num = 0
        
        # 遍历该卷的所有章节
        for chapter_file in sorted(os.listdir(volume_path)):
            if not chapter_file.endswith('.md'):
                continue
            
            # 检查是否超过最大数量
            if request.max_chapters > 0 and fixed_count >= request.max_chapters:
                break
            
            chapter_path = os.path.join(volume_path, chapter_file)
            
            # 提取章节号
            chapter_num = 0
            if chapter_file.startswith("第") and "章" in chapter_file:
                try:
                    chapter_num = int(chapter_file[1:chapter_file.index("章")])
                except:
                    chapter_num = 0
            
            # 读取章节内容
            with open(chapter_path, "r", encoding="utf-8") as f:
                content = f.read()
            
            # 检查是否需要修复标题（使用与list_chapters一致的逻辑）
            title = ""
            title_found = False
            
            # 优先级1：查找粗体标题格式
            bold_title_match = re.search(r'\*\*第\d+卷\s*第\d+章[：:]\s*([^*]+)\*\*', content)
            if bold_title_match:
                title = bold_title_match.group(1).strip()
                title_found = True
            
            if not title_found:
                simple_bold_match = re.search(r'\*\*第\d+章[：:]\s*([^*]+)\*\*', content)
                if simple_bold_match:
                    title = simple_bold_match.group(1).strip()
                    title_found = True
            
            # 优先级2：查找 ## 正文 后面的有效 # 标题
            if not title_found:
                正文_matches = list(re.finditer(r'##\s*正文\s*\n', content))
                for 正文_match in 正文_matches:
                    after_正文 = content[正文_match.end():]
                    if after_正文.startswith('---'):
                        meta_end = re.search(r'^---\s*\n', after_正文[4:], re.MULTILINE)
                        if meta_end:
                            after_正文 = after_正文[4 + meta_end.end():]
                    
                    for header_match in re.finditer(r'^#{1,6}\s+(.+)$', after_正文, re.MULTILINE):
                        potential_title = header_match.group(1).strip()
                        if is_valid_title(potential_title):
                            title = clean_title_prefix(potential_title)
                            title_found = True
                            break
                    
                    if title_found:
                        break
            
            # 优先级3：查找文件中任意位置的有效 # 标题
            if not title_found:
                content_without_meta = content
                meta_match = re.search(r'^---\s*\n.*?\n---\s*\n', content, re.DOTALL)
                if meta_match:
                    content_without_meta = content[meta_match.end():]
                
                for header_match in re.finditer(r'^#{1,6}\s+(.+)$', content_without_meta, re.MULTILINE):
                    potential_title = header_match.group(1).strip()
                    if is_valid_title(potential_title):
                        title = clean_title_prefix(potential_title)
                        title_found = True
                        break
            
            # 判断是否需要修复
            needs_fix = not title_found or not is_valid_title(title)
            
            # 如果强制模式，则所有章节都需要重新生成标题
            if request.force:
                needs_fix = True
            
            if not needs_fix:
                continue
            
            try:
                # 提取正文内容用于生成标题
                正文_content = content
                
                # 找到最后一个 ## 正文 标记
                正文_matches = list(re.finditer(r'##\s*正文\s*\n', content))
                if 正文_matches:
                    after_正文 = content[正文_matches[-1].end():]
                    
                    # 跳过 # 标题行
                    after_正文 = re.sub(r'^#\s*[^\n]*\n*', '', after_正文, count=1)
                    
                    # 清理开头多余空行和分隔符
                    after_正文 = after_正文.lstrip('\n')
                    if after_正文.startswith('---'):
                        after_正文 = re.sub(r'^---\s*\n', '', after_正文)
                        after_正文 = after_正文.lstrip('\n')
                    
                    正文_content = after_正文
                
                # 移除尾部的元信息（从第一个 --- 开始到结尾）
                if '---' in 正文_content:
                    parts = 正文_content.split('\n---')
                    if len(parts) > 1 and ('本章由' in parts[-1] or '创作团队' in parts[-1] or 'OpenNovel' in parts[-1]):
                        正文_content = '\n---'.join(parts[:-1])
                
                # 移除AI回复语开头
                正文_content = re.sub(r'^好的，我是笔墨[。.][^\n]*\n+', '', 正文_content)
                正文_content = re.sub(r'^我是笔墨[，,。.][^\n]*\n+', '', 正文_content)
                正文_content = re.sub(r'^已收到[^\n]*\n+', '', 正文_content)
                正文_content = re.sub(r'^好的，我[^\n]*\n+', '', 正文_content)
                
                # 清理开头多余空行
                正文_content = 正文_content.strip()
                
                # 取前2000字用于生成标题
                sample_content = 正文_content[:2000] if len(正文_content) > 2000 else 正文_content
                
                if len(sample_content) < 100:
                    errors.append(f"卷{volume_num}第{chapter_num}章: 内容太短，无法生成标题")
                    continue
                
                # 调用AI生成标题
                prompt = f"""请为以下章节内容生成一个简洁有力的标题（4-10个字）。

章节内容摘要：
{sample_content[:1500]}

要求：
1. 标题要体现本章的核心情节或主题
2. 不要包含"第X章"等前缀
3. 直接返回标题文字，不要加引号或其他符号

标题："""

                result = await bimo_agent.call_model(prompt)
                # 注意：call_model返回的内容字段是"response"，不是"content"
                new_title = result.get("response", result.get("content", "")).strip()
                
                if not result.get("success"):
                    errors.append(f"卷{volume_num}第{chapter_num}章: 模型调用失败 - {result.get('error', '未知错误')}")
                    continue
                
                # 清理标题
                new_title = re.sub(r'^["「『]|["」』]$', '', new_title)
                new_title = re.sub(r'^标题[：:]\s*', '', new_title)
                new_title = re.sub(r'^["\']|["\']$', '', new_title)
                new_title = new_title.strip()
                
                # 如果标题包含换行，只取第一行
                if '\n' in new_title:
                    new_title = new_title.split('\n')[0].strip()
                
                if not new_title:
                    errors.append(f"卷{volume_num}第{chapter_num}章: AI返回空标题")
                    continue
                
                # 放宽标题长度限制（4-15字）
                if len(new_title) < 2:
                    errors.append(f"卷{volume_num}第{chapter_num}章: 标题太短: {new_title}")
                    continue
                
                if len(new_title) > 15:
                    # 尝试截断
                    new_title = new_title[:15]
                
                # 更新章节文件 - 同时更新元数据区域的标题和正文中的标题
                new_content = content
                
                # 1. 更新元数据区域的标题：**标题**：xxx
                title_line_exists = re.search(r'\*\*标题\*\*[：:]', new_content)
                if title_line_exists:
                    # 替换已有标题
                    new_content = re.sub(
                        r'\*\*标题\*\*[：:]\s*[^\n]+',
                        f'**标题**：{new_title}',
                        new_content
                    )
                else:
                    # 添加标题行（在状态行后面添加）
                    status_match = re.search(r'(\*\*状态\*\*[：:][^\n]+\n)', new_content)
                    if status_match:
                        new_content = new_content[:status_match.end()] + f'**标题**：{new_title}\n' + new_content[status_match.end():]
                    else:
                        # 在卷名行后面添加
                        vol_match = re.search(r'(\*\*卷名\*\*[：:][^\n]+\n)', new_content)
                        if vol_match:
                            new_content = new_content[:vol_match.end()] + f'**标题**：{new_title}\n' + new_content[vol_match.end():]
                
                # 2. 更新正文标题（优先 ## 正文 标记后；否则文件开头标题，支持 ## 等多级标题）
                anchor_end = 0
                正文_pattern = re.search(r'##\s*正文\s*\n', new_content)
                if 正文_pattern:
                    anchor_end = 正文_pattern.end()
                else:
                    # 跳过文件开头的元数据块
                    meta_match = re.search(r'^---\s*\n.*?\n---\s*\n', new_content, re.DOTALL)
                    if meta_match:
                        anchor_end = meta_match.end()
                body_part = new_content[anchor_end:]
                header_match = re.search(r'^(#{1,6}\s+)(.+)$', body_part, re.MULTILINE)
                if header_match:
                    # 替换已有标题（包括无效标题如"第14章"）
                    old_header = header_match.group(0)
                    new_header = f"{header_match.group(1)}{new_title}"
                    new_content = new_content[:anchor_end] + body_part.replace(old_header, new_header, 1)
                else:
                    # 正文开头没有标题，需要添加
                    new_content = new_content[:anchor_end] + f"# {new_title}\n\n" + body_part
                
                # 写入文件
                with open(chapter_path, "w", encoding="utf-8") as f:
                    f.write(new_content)
                
                fixed_count += 1
                
            except Exception as e:
                errors.append(f"卷{volume_num}第{chapter_num}章: {str(e)}")
        
        if request.max_chapters > 0 and fixed_count >= request.max_chapters:
            break
    
    return {
        "success": True,
        "fixed": fixed_count,
        "errors": errors,
        "message": f"成功修复 {fixed_count} 个章节标题" if fixed_count > 0 else "没有需要修复的章节"
    }

@router.post("/projects/{project_id}/chapters/fix-structure")
async def fix_chapter_structure(project_id: str, user: dict = Depends(require_auth)):
    """
    批量修复章节文件结构
    
    将现有章节文件转换为统一规范格式：
    1. 移除重复的元数据块
    2. 提取章节标题
    3. 清理正文中的冗余标题格式
    4. 统一为标准格式
    """
    project_id = _validate_project_id(project_id)
    import re
    
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    project_dir = os.path.join(project_manager.projects_root, project_id)
    chapters_dir = os.path.join(project_dir, "章节")
    
    if not os.path.exists(chapters_dir):
        return {"success": False, "message": "没有找到章节目录", "fixed": 0}
    
    fixed_count = 0
    errors = []
    
    # 辅助函数：提取标题
    def extract_title(content):
        """从内容中提取标题"""
        # 优先匹配粗体标题格式
        bold_match = re.search(r'\*\*第\d+卷\s*第\d+章[：:]\s*([^*]+)\*\*', content)
        if bold_match:
            return bold_match.group(1).strip()
        
        # 匹配 ## 开头的标题
        header_match = re.search(r'^##\s*第\d+卷\s*第\d+章[：:]\s*(.+)$', content, re.MULTILINE)
        if header_match:
            return header_match.group(1).strip()
        
        # 匹配 # 开头的有效标题（排除纯章节号）
        for match in re.finditer(r'^#\s+(.+)$', content, re.MULTILINE):
            potential = match.group(1).strip()
            # 跳过纯章节号
            if re.match(r'^第\d+章$', potential):
                continue
            if re.match(r'^第\d+卷\s*第\d+章$', potential):
                continue
            # 清理前缀
            clean = re.sub(r'^第\d+卷[\s]*', '', potential)
            clean = re.sub(r'^第\d+章[：:\s]*', '', clean).strip()
            if clean and not re.match(r'^第\d+章$', clean):
                return clean
        
        return None
    
    # 辅助函数：提取纯正文内容
    def extract_content(content):
        """提取纯正文内容"""
        # 找到所有 ## 正文 标记后的内容
        正文_matches = list(re.finditer(r'##\s*正文\s*\n', content))
        
        if 正文_matches:
            # 取最后一个 ## 正文 后的内容
            after_正文 = content[正文_matches[-1].end():]
            
            # 移除可能的元数据区域
            if after_正文.startswith('---'):
                meta_end = re.search(r'^---\s*\n', after_正文[4:], re.MULTILINE)
                if meta_end:
                    after_正文 = after_正文[4 + meta_end.end():]
            
            # 移除开头的标题行（如 # 第1卷 第1章：xxx）
            after_正文 = re.sub(r'^#\s*第\d+卷[\s]*第\d+章[：:][^\n]*\n*', '', after_正文)
            after_正文 = re.sub(r'^#\s*第\d+章[：:]?[^\n]*\n*', '', after_正文)
            
            # 移除开头的粗体书名和标题行
            after_正文 = re.sub(r'^\*\*[^*]+\*\*\s*\n*', '', after_正文)
            after_正文 = re.sub(r'^\*\*第\d+卷\s*第\d+章[：:][^\n]*\n*', '', after_正文)
            
            # 移除AI回复语开头（如"好的，我是笔墨..."）
            after_正文 = re.sub(r'^好的，我是笔墨[。.][^\n]*\n+', '', after_正文)
            after_正文 = re.sub(r'^我是笔墨[，,。.][^\n]*\n+', '', after_正文)
            after_正文 = re.sub(r'^已收到[^\n]*\n+', '', after_正文)
            
            # 移除 ## 开头的章节标题行
            after_正文 = re.sub(r'^##\s*第\d+卷\s*第\d+章[：:][^\n]*\n*', '', after_正文)
            
            # 移除所有开头的 # 标题行（可能有多个）
            after_正文 = re.sub(r'^(#\s+[^\n]*\n*)+', '', after_正文)
            
            # 清理开头多余空行
            after_正文 = after_正文.lstrip('\n')
            
            # 移除结尾的元信息
            if '---' in after_正文:
                # 找到第一个 --- 后面的内容
                parts = after_正文.split('\n---')
                if len(parts) > 1:
                    # 检查是否是尾部信息
                    tail = '\n---' + parts[-1]
                    if '本章由' in tail or '创作团队' in tail or 'OpenNovel' in tail:
                        after_正文 = '\n---'.join(parts[:-1])
            
            return after_正文.strip()
        
        # 如果没有 ## 正文 标记，尝试提取 --- 后的内容
        meta_blocks = list(re.finditer(r'^---\s*\n.*?\n---\s*\n', content, re.DOTALL))
        if meta_blocks:
            after_meta = content[meta_blocks[-1].end():]
            # 清理开头标题
            after_meta = re.sub(r'^#\s*[^\n]*\n*', '', after_meta, count=1)
            return after_meta.strip()
        
        return content
    
    # 遍历所有卷目录
    for volume_name in sorted(os.listdir(chapters_dir)):
        volume_path = os.path.join(chapters_dir, volume_name)
        if not os.path.isdir(volume_path):
            continue
        
        # 提取卷号
        volume_num = 0
        if volume_name.startswith("卷"):
            try:
                volume_num = int(volume_name[1:])
            except:
                volume_num = 0
        
        # 遍历该卷的所有章节
        for chapter_file in sorted(os.listdir(volume_path)):
            if not chapter_file.endswith('.md'):
                continue
            
            chapter_path = os.path.join(volume_path, chapter_file)
            
            # 提取章节号
            chapter_num = 0
            if chapter_file.startswith("第") and "章" in chapter_file:
                try:
                    chapter_num = int(chapter_file[1:chapter_file.index("章")])
                except:
                    chapter_num = 0
            
            try:
                with open(chapter_path, "r", encoding="utf-8") as f:
                    original_content = f.read()
                
                # 提取标题
                title = extract_title(original_content)
                
                # 提取纯正文
                content = extract_content(original_content)
                
                # 计算字数（统一有效字数口径）
                word_count = count_effective_chars(content)
                
                # 如果没有提取到标题，生成一个占位标题
                if not title:
                    title = f"第{chapter_num}章"
                
                # 构建新的规范格式
                new_content = f"""# 第{chapter_num:03d}章

---

**卷名**：第{volume_num}卷  
**章节**：第{chapter_num}章  
**标题**：{title}  
**字数**：{word_count}字  
**创作日期**：{datetime.now().strftime('%Y-%m-%d')}  
**状态**：已修订

---

## 正文

# {title}

{content}

---

*本章由 **笔墨** 撰写*

*创作团队：世建、情策、人设、笔墨、校审、科渊、史料*

*生成时间：{datetime.now().isoformat()}*

---

© 2026 OpenNovel v1.0 | Powered by iFlow
"""
                
                # 只有当内容确实需要修复时才写入
                if new_content != original_content:
                    with open(chapter_path, "w", encoding="utf-8") as f:
                        f.write(new_content)
                    fixed_count += 1
            
            except Exception as e:
                errors.append(f"卷{volume_num}第{chapter_num}章: {str(e)}")
    
    return {
        "success": True,
        "fixed": fixed_count,
        "errors": errors,
        "message": f"成功修复 {fixed_count} 个章节结构" if fixed_count > 0 else "所有章节结构已符合规范"
    }

@router.get("/projects/{project_id}/chapters/{volume}/{chapter}")
async def get_chapter(project_id: str, volume: int, chapter: int, user: dict = Depends(require_auth)):
    """获取单个章节内容"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    chapter_file = os.path.join(project_dir, "章节", f"卷{volume}", f"第{chapter:03d}章.md")
    
    if not os.path.exists(chapter_file):
        # 尝试其他可能的文件名格式
        alternative_files = [
            os.path.join(project_dir, "章节", f"卷{volume}", f"第{chapter}章.md"),
            os.path.join(project_dir, "章节", f"第{volume}卷", f"第{chapter:03d}章.md"),
        ]
        for alt_file in alternative_files:
            if os.path.exists(alt_file):
                chapter_file = alt_file
                break
        else:
            raise HTTPException(status_code=404, detail=f"Chapter {volume}-{chapter} not found")
    
    with open(chapter_file, "r", encoding="utf-8") as f:
        content = f.read()
    
    # 提取标题：首行 `# 第NNN章 标题` 优先（新版落盘格式，正文无 ## 正文 包装），其余沿用旧优先级
    import re
    _first_line = content.split("\n", 1)[0].strip()
    _m_first = re.match(r"^#\s*第\d+章\s+([^\n#]+)$", _first_line)
    if _m_first:
        title = _m_first.group(1).strip()
    else:
        title = os.path.basename(chapter_file).replace('.md', '')

        # 优先级1：查找正文中的粗体标题格式（**第X卷 第X章：标题**）
        bold_title_match = re.search(r'\*\*第\d+卷\s*第\d+章[：:]\s*([^*]+)\*\*', content)
        if bold_title_match:
            title = bold_title_match.group(1).strip()
        # 优先级2：查找 ## 正文 后面的 # 标题行（实际章节标题）
        elif re.search(r'##\s*正文', content):
            正文_pos = content.find('## 正文')
            if 正文_pos == -1:
                正文_pos = content.find('##正文')
            if 正文_pos != -1:
                after_正文 = content[正文_pos:]
                header_match = re.search(r'^#\s*(.+)$', after_正文, re.MULTILINE)
                if header_match:
                    title = header_match.group(1).strip()
        # 优先级3：查找粗体格式的简单章节标题（**第X章：标题**）
        else:
            simple_bold_match = re.search(r'\*\*第\d+章[：:]\s*([^*]+)\*\*', content)
            if simple_bold_match:
                title = simple_bold_match.group(1).strip()
    
    # 去除标题中的"第X卷 第X章"前缀，避免重复显示
    title = re.sub(r'^第\d+卷[\s]*', '', title)
    title = re.sub(r'^第\d+章[：:\s]*', '', title).strip()
    if not title:
        title = "无标题"
    
    return {
        "success": True,
        "volume": volume,
        "chapter": chapter,
        "title": title,
        "content": content,
        # 统一口径：有效字数（去掉标题行与元信息块），与 PUT/generate 接口一致
        "word_count": count_effective_chars(strip_chapter_title_line(content)),
        "raw_length": len(content),
        "file_path": chapter_file
    }

class RenameTitleRequest(BaseModel):
    """重命名章节标题请求"""
    new_title: str

@router.put("/projects/{project_id}/chapters/{volume}/{chapter}/title")
async def rename_chapter_title(project_id: str, volume: int, chapter: int, request: RenameTitleRequest, user: dict = Depends(require_auth)):
    """
    重命名单个章节标题
    
    同时更新元数据区域的标题和正文中的标题
    """
    project_id = _validate_project_id(project_id)
    import re
    
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    project_dir = os.path.join(project_manager.projects_root, project_id)
    chapter_file = os.path.join(project_dir, "章节", f"卷{volume}", f"第{chapter:03d}章.md")
    
    if not os.path.exists(chapter_file):
        # 尝试其他格式
        for fmt in [f"第{chapter}章.md"]:
            alt_file = os.path.join(project_dir, "章节", f"卷{volume}", fmt)
            if os.path.exists(alt_file):
                chapter_file = alt_file
                break
        else:
            raise HTTPException(status_code=404, detail=f"Chapter {volume}-{chapter} not found")
    
    new_title = request.new_title.strip()
    if not new_title:
        raise HTTPException(status_code=400, detail="标题不能为空")
    
    if len(new_title) > 20:
        new_title = new_title[:20]
    
    # 读取章节内容
    with open(chapter_file, "r", encoding="utf-8") as f:
        content = f.read()
    
    # 更新元数据区域的标题
    new_content = re.sub(
        r'\*\*标题\*\*[：:]\s*[^\n]+',
        f'**标题**：{new_title}',
        content
    )
    
    # 更新 ## 正文 后面的 # 标题
    正文_pattern = re.search(r'##\s*正文\s*\n', new_content)
    if 正文_pattern:
        after_正文 = new_content[正文_pattern.end():]
        header_match = re.search(r'^(#\s+)(.+)$', after_正文, re.MULTILINE)
        if header_match:
            old_header = header_match.group(0)
            new_header = f"# {new_title}"
            new_content = new_content[:正文_pattern.end()] + after_正文.replace(old_header, new_header, 1)
    else:
        # 纯正文文件（无 ## 正文 标记）：文件开头若无标题结构，则插入"第X章 标题"标题行（与 extract_chapter_title 口径一致）
        header_match = re.match(r'^#?\s*第[0-9一二三四五六七八九十百千零]+章', new_content)
        if not header_match:
            new_content = f"# 第{chapter:03d}章 {new_title}\n\n" + new_content
    
    # 写入文件
    with open(chapter_file, "w", encoding="utf-8") as f:
        f.write(new_content)
    
    return {
        "success": True,
        "volume": volume,
        "chapter": chapter,
        "old_title": re.search(r'\*\*标题\*\*[：:]\s*([^\n]+)', content).group(1) if re.search(r'\*\*标题\*\*[：:]\s*([^\n]+)', content) else "",
        "new_title": new_title,
        "message": f"标题已更新为「{new_title}」"
    }

class ChapterModify(BaseModel):
    """章节修改请求"""
    project_id: str
    volume: int
    chapter: int
    modify_instruction: str

@router.put("/projects/{project_id}/chapters/{volume}/{chapter}/modify")
async def modify_chapter(project_id: str, volume: int, chapter: int, request: ChapterModify, user: dict = Depends(require_auth)):
    """修改章节内容"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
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
    
    # 读取原文
    with open(chapter_file, "r", encoding="utf-8") as f:
        original_content = f.read()
    
    # 加载记忆管理器
    get_memory_manager(project_id)
    
    # 加载角色名字
    names_file = os.path.join(project_dir, "names.json")
    default_names = {"protagonist": "林渊", "heroine": "苏雨柔"}
    if os.path.exists(names_file):
        with open(names_file, "r", encoding="utf-8") as f:
            default_names = json.load(f)
    
    # 调用笔墨进行修改
    agent = agents.get("笔墨")

    # 字数口径与 R7 一致：去标题行后的有效字数，修改不得比原文短
    orig_words = count_effective_chars(strip_chapter_title_line(original_content))
    min_words = max(2000, orig_words)

    # 构建修改提示
    modify_prompt = f"""你需要修改以下章节内容。

## 原文内容
{original_content}

## 修改要求
{request.modify_instruction}

## 修改原则
1. 保持原有风格和叙事基调
2. 保留核心情节和人物设定
3. 只针对用户提出的具体要求进行修改
4. 修改后确保文章连贯流畅
5. 修改后正文有效字数不得少于 {min_words} 字（原文为 {orig_words} 字，只增不减）

请输出修改后的完整章节内容（包含所有原有的格式和标记）："""

    result = await agent.process({
        "project_name": project_manager.current_project.name if project_manager.current_project else "未命名",
        "volume": volume,
        "chapter": chapter,
        "outline": modify_prompt,
        "style": project_manager.current_project.style if project_manager.current_project else "硬核科幻",
        "protagonist_name": default_names.get("protagonist", "萧远行"),
        "heroine_name": default_names.get("heroine", "苏晚晴"),
        "skip_missing_check": True  # 跳过角色检查，因为这是修改任务
    })
    
    if result.success:
        # 保存修改后的内容
        content_with_meta = f"""# 第{chapter:03d}章

---

**卷名**：卷{volume}  
**章节**：第{chapter:03d}章  
**字数**：{count_effective_chars(strip_chapter_title_line(result.content))}字  
**创作日期**：{datetime.now().strftime('%Y-%m-%d')}  
**状态**：已修改
**修改说明**：{request.modify_instruction}

---

## 正文

{result.content}

---

*本章由 **笔墨** 修改*

*创作团队：世建、情策、人设、笔墨、校审、科渊、史料*

*修改时间：{datetime.now().isoformat()}*

---

© 2026 OpenNovel v1.0 | Powered by iFlow
"""
        
        with open(chapter_file, "w", encoding="utf-8") as f:
            f.write(content_with_meta)
        
        return {
            "success": True,
            "volume": volume,
            "chapter": chapter,
            "content": result.content,
            "word_count": count_effective_chars(strip_chapter_title_line(result.content)),
            "modify_instruction": request.modify_instruction
        }
    else:
        return {
            "success": False,
            "error": result.error or "修改失败"
        }

@router.post("/projects/{project_id}/chapters")
async def write_chapter(project_id: str, chapter: ChapterWrite, user: dict = Depends(require_auth)):
    """撰写章节"""
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 加载记忆管理器
    get_memory_manager(project_id)
    
    workflow_engine.current_phase = Phase.WRITING
    
    # 加载角色名字
    project_dir = os.path.join(project_manager.projects_root, project_id)
    names_file = os.path.join(project_dir, "names.json")
    default_names = {"protagonist": "林渊", "heroine": "苏雨柔"}
    if os.path.exists(names_file):
        with open(names_file, "r", encoding="utf-8") as f:
            default_names = json.load(f)
    
    # 笔墨主笔撰写
    agent = agents.get("笔墨")
    result = await agent.process({
        "project_name": project_manager.current_project.name,
        "volume": chapter.volume,
        "chapter": chapter.chapter,
        "outline": chapter.outline,
        "character_info": chapter.character_info,
        "world_info": chapter.world_info,
        "style": project_manager.current_project.style,
        "protagonist_name": default_names.get("protagonist", "萧远行"),
        "heroine_name": default_names.get("heroine", "苏晚晴")
    })
    
    if result.success:
        # 保存章节
        chapters_dir = os.path.join(project_dir, "章节", f"卷{chapter.volume}")
        os.makedirs(chapters_dir, exist_ok=True)
        
        # 清理AI生成内容中可能存在的标题格式（模板统一控制结构）
        import re
        clean_content = result.content

        # P0-2 深度清洗：剥离模型思考链 / 自述 / 元数据残留（先于标题行清理）
        clean_content = clean_model_output(clean_content)

        # 移除开头的 # 标题行（如 "# 第1卷 第1章：xxx" 或 "# 第1章"）
        clean_content = re.sub(r'^#\s*第\d+卷[\s]*第\d+章[：:][^\n]*\n*', '', clean_content)
        clean_content = re.sub(r'^#\s*第\d+章[：:]?[^\n]*\n*', '', clean_content)
        clean_content = re.sub(r'^#\s*[^\n]*\n*', '', clean_content, count=1)

        # 移除可能存在的 ## 正文 标记
        clean_content = re.sub(r'^##\s*正文\s*\n*', '', clean_content)

        # 清理开头多余的空行
        clean_content = clean_content.lstrip('\n').strip()

        # 提取或生成章节标题
        chapter_title = result.metadata.get("title", "") if result.metadata else ""
        if not chapter_title:
            # 尝试从清洗后的正文中提取标题
            title_match = re.search(r'第\d+卷[\s]*第\d+章[：:]\s*([^\n*]+)', clean_content)
            if title_match:
                chapter_title = title_match.group(1).strip()

        # 落盘格式与既有章节一致：有标题 → 首行标题行 + 正文；无标题 → 纯正文
        # （P2-6：去掉模板头 / 重复 # 标题 / 署名块，P2-7：字数按清洗后正文统计）
        if chapter_title:
            content_with_meta = f"第{chapter.volume}卷 第{chapter.chapter}章：{chapter_title}\n\n{clean_content}\n"
        else:
            content_with_meta = clean_content + "\n"

        filename = f"第{chapter.chapter:03d}章.md"
        with open(os.path.join(chapters_dir, filename), "w", encoding="utf-8") as f:
            f.write(content_with_meta)

        # 更新字数统计（F17：按有效字数口径）
        project_manager.current_project.current_words += count_effective_chars(clean_content)
        project_manager._save_project()
        
        # ========== 生成章节摘要并更新真相文件 ==========
        try:
            # 生成摘要（基于清洗后正文，P2-7：字数按有效字数口径）
            summary_words = count_effective_chars(clean_content)
            summary_data = await agent.generate_chapter_summary(
                content=clean_content,
                chapter=chapter.chapter,
                volume=chapter.volume,
                word_count=summary_words
            )
            
            # 保存到真相文件
            if summary_data.get("error"):
                raise RuntimeError(f"摘要生成失败，跳过写入：{summary_data['error']}")
            from src.core.tracking_manager import ChapterSummary
            truth_manager = get_truth_manager(project_id)
            
            summary = ChapterSummary(
                chapter=chapter.chapter,
                volume=chapter.volume,
                title=summary_data.get("title", f"第{chapter.chapter}章"),
                characters_appeared=summary_data.get("characters_appeared", []),
                key_events=summary_data.get("key_events", []),
                state_changes=summary_data.get("state_changes", []),
                hooks_planted=summary_data.get("hooks_planted", []),
                hooks_resolved=summary_data.get("hooks_resolved", []),
                word_count=summary_words
            )
            truth_manager.add_chapter_summary(summary)
            
            # 创建状态快照
            truth_manager.create_snapshot(chapter.chapter, chapter.volume)
            
            # 更新世界状态
            truth_manager.update_world_state(
                current_chapter=chapter.chapter,
                current_volume=chapter.volume
            )

            # 回写伏笔账本：摘要 → 伏笔追踪 → 下一章召回形成闭环
            # 去重 + 模糊回收，避免重写同章时伏笔无限累积。
            from difflib import SequenceMatcher

            tracking = get_tracking_manager(project_id)
            existing = {f.description.strip(): f for f in tracking.foreshadows.values()}
            for hook in summary_data.get("hooks_planted", []):
                if not isinstance(hook, str):
                    continue
                description = hook.strip()
                if not description or description in existing:
                    continue
                existing[description] = tracking.add_foreshadow(
                    description,
                    chapter.chapter,
                    f"第{chapter.chapter}章自动提取",
                )

            unresolved = [
                f for f in tracking.foreshadows.values()
                if getattr(f.status, "value", f.status) != "resolved"
            ]
            for hook in summary_data.get("hooks_resolved", []):
                if not isinstance(hook, str) or not hook.strip():
                    continue
                text = hook.strip()
                candidate = next(
                    (f for f in unresolved if f.description.strip() == text), None
                )
                if candidate is None and unresolved:
                    # 中文短句下 SequenceMatcher 单靠阈值易误命中：
                    # 提高阈值到 0.75，并要求存在公共汉字，双条件才回收伏笔。
                    text_chars = set(text)
                    ratio, best = max(
                        (
                            (SequenceMatcher(None, text, f.description).ratio(), f)
                            for f in unresolved
                        ),
                        key=lambda item: item[0],
                    )
                    has_overlap = bool(text_chars & set(best.description)) if best else False
                    candidate = best if (ratio >= 0.75 and has_overlap) else None
                if candidate is None:
                    continue
                tracking.resolve_foreshadow(
                    candidate.id,
                    chapter.chapter,
                    f"第{chapter.chapter}章自动回收",
                )
                unresolved.remove(candidate)

        except Exception as e:
            # 摘要生成失败不影响主流程
            print(f"生成章节摘要失败: {e}")
    
    body = result.content if result.success else None
    return {
        "success": result.success,
        "content": body,
        "text": body,        # 与 auto-chapter 的 text 对齐（同一语义，两个别名）
        "word_count": count_effective_chars(body) if body else 0,
        "error": result.error
    }

class BatchWriteRequest(BaseModel):
    """批量写作请求"""
    start_volume: Optional[int] = 1
    start_chapter: Optional[int] = 1

async def batch_write_generator(project_id: str, start_volume: int, start_chapter: int):
    """
    SSE流式生成器 - 批量撰写章节
    
    每完成一章就推送一个事件
    """
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        yield f"data: {json.dumps({'event': 'error', 'message': 'Project not found'}, ensure_ascii=False)}\n\n"
        return
    
    # 加载记忆管理器
    get_memory_manager(project_id)
    
    workflow_engine.current_phase = Phase.WRITING
    
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    # 加载角色名字
    names_file = os.path.join(project_dir, "names.json")
    default_names = {"protagonist": "林渊", "heroine": "苏雨柔"}
    if os.path.exists(names_file):
        with open(names_file, "r", encoding="utf-8") as f:
            default_names = json.load(f)
    
    # 读取大纲获取章节信息
    outline_file = os.path.join(project_dir, "大纲", "总大纲.md")
    if not os.path.exists(outline_file):
        yield f"data: {json.dumps({'event': 'error', 'message': '请先生成大纲'}, ensure_ascii=False)}\n\n"
        return
    
    with open(outline_file, "r", encoding="utf-8") as f:
        outline_content = f.read()
    
    # 解析大纲获取卷和章节信息
    import re
    volumes_info = []
    
    # 中文数字映射
    chinese_nums = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9, '十': 10}
    
    def parse_chinese_num(text):
        """解析中文数字"""
        if text in chinese_nums:
            return chinese_nums[text]
        # 处理"十一"、"十二"等
        if text.startswith('十'):
            if len(text) == 1:
                return 10
            return 10 + chinese_nums.get(text[1], 0)
        return 0
    
    # 卷模式：支持"第一卷"、"卷1"、"第1卷"等格式
    volume_patterns = [
        r'第([一二三四五六七八九十\d]+)卷[：:\s]*([^\n（(]+)',  # 第一卷：标题
        r'卷(\d+)[：:\s]*([^\n（(]+)',  # 卷1：标题
    ]
    
    # 章节范围模式：第1–34章、第1-34章
    chapter_range_pattern = r'第(\d+)[–\-—~至](\d+)章[：:\s]*([^\n]+)'
    # 单章模式：第1章
    chapter_single_pattern = r'第(\d+)章[：:\s]*([^\n]+)'
    
    lines = outline_content.split('\n')
    current_volume = None
    global_chapter_counter = 1  # 全局章节计数器
    
    for line in lines:
        # 尝试匹配卷
        vol_num = None
        vol_title = None
        for vp in volume_patterns:
            vol_match = re.search(vp, line)
            if vol_match:
                num_str = vol_match.group(1)
                if num_str.isdigit():
                    vol_num = int(num_str)
                else:
                    vol_num = parse_chinese_num(num_str)
                vol_title = vol_match.group(2).strip()
                break
        
        if vol_num:
            current_volume = {
                "volume": vol_num,
                "title": vol_title,
                "chapters": []
            }
            volumes_info.append(current_volume)
            continue
        
        # 尝试匹配章节范围
        range_match = re.search(chapter_range_pattern, line)
        if range_match and current_volume:
            start_ch = int(range_match.group(1))
            end_ch = int(range_match.group(2))
            ch_title = range_match.group(3).strip()
            # 展开章节范围
            for ch in range(start_ch, end_ch + 1):
                current_volume["chapters"].append({
                    "chapter": ch,
                    "title": f"{ch_title}" if start_ch == end_ch else f"{ch_title}（第{ch}章）"
                })
            continue
        
        # 尝试匹配单章节
        chap_match = re.search(chapter_single_pattern, line)
        if chap_match and current_volume:
            chap_num = int(chap_match.group(1))
            chap_title = chap_match.group(2).strip()
            # 避免重复添加
            if not any(c["chapter"] == chap_num for c in current_volume["chapters"]):
                current_volume["chapters"].append({
                    "chapter": chap_num,
                    "title": chap_title
                })
    
    # 如果解析失败，根据大纲中的总章节数生成默认结构
    if not volumes_info or all(len(v["chapters"]) == 0 for v in volumes_info):
        # 尝试从大纲中提取总章节数
        total_match = re.search(r'约(\d+)章|共(\d+)章|(\d+)章', outline_content)
        total_chapters = 167  # 默认
        if total_match:
            total_chapters = int(total_match.group(1) or total_match.group(2) or total_match.group(3))
        
        # 按字数目标计算卷数
        target_words = project_manager.current_project.target_words or 500000
        words_per_chapter = project_manager.current_project.chapter_words or 3000
        total_chapters = total_chapters or (target_words // words_per_chapter)
        
        # 生成默认5卷结构
        chapters_per_volume = total_chapters // 5
        for vol in range(1, 6):
            volumes_info.append({
                "volume": vol,
                "title": f"第{vol}卷",
                "chapters": [
                    {"chapter": (vol-1) * chapters_per_volume + ch, "title": f"第{(vol-1) * chapters_per_volume + ch}章"} 
                    for ch in range(1, chapters_per_volume + 1)
                ]
            })
    
    # 获取已完成的章节列表
    chapters_dir = os.path.join(project_dir, "章节")
    completed_chapters = set()
    if os.path.exists(chapters_dir):
        for vol_name in os.listdir(chapters_dir):
            vol_path = os.path.join(chapters_dir, vol_name)
            if os.path.isdir(vol_path):
                vol_num = 0
                if vol_name.startswith("卷"):
                    try:
                        vol_num = int(vol_name[1:])
                    except:
                        pass
                for chap_file in os.listdir(vol_path):
                    if chap_file.endswith('.md'):
                        chap_num = 0
                        if chap_file.startswith("第"):
                            try:
                                chap_num = int(chap_file[1:chap_file.index("章")])
                            except:
                                pass
                        if vol_num and chap_num:
                            completed_chapters.add((vol_num, chap_num))
    
    # 确定要写的章节
    chapters_to_write = []
    for vol_info in volumes_info:
        for chap_info in vol_info["chapters"]:
            vol = vol_info["volume"]
            chap = chap_info["chapter"]
            if (vol, chap) in completed_chapters:
                continue
            if vol < start_volume:
                continue
            if vol == start_volume and chap < start_chapter:
                continue
            chapters_to_write.append({
                "volume": vol,
                "chapter": chap,
                "title": chap_info["title"],
                "volume_title": vol_info["title"]
            })
    
    total_planned = len(chapters_to_write)
    
    if not chapters_to_write:
        yield f"data: {json.dumps({'event': 'complete', 'message': '所有章节已完成', 'written_count': 0, 'total_words': 0}, ensure_ascii=False)}\n\n"
        return
    
    # 发送开始事件
    yield f"data: {json.dumps({'event': 'start', 'total': total_planned, 'message': f'开始批量写作，共{total_planned}章待写'}, ensure_ascii=False)}\n\n"
    
    # 笔墨主笔撰写
    agent = agents.get("笔墨")
    written_count = 0
    total_words = 0
    errors = []
    
    for i, chap_info in enumerate(chapters_to_write):
        try:
            result = await agent.process({
                "project_name": project_manager.current_project.name,
                "volume": chap_info["volume"],
                "chapter": chap_info["chapter"],
                "outline": f"{chap_info['volume_title']} - {chap_info['title']}",
                "character_info": "",
                "world_info": "",
                "style": project_manager.current_project.style,
                "protagonist_name": default_names.get("protagonist", "萧远行"),
                "heroine_name": default_names.get("heroine", "苏晚晴")
            })
            
            if result.success:
                # 保存章节
                chap_dir = os.path.join(project_dir, "章节", f"卷{chap_info['volume']}")
                os.makedirs(chap_dir, exist_ok=True)
                
                content_with_meta = f"""# 第{chap_info['chapter']:03d}章

---

**卷名**：{chap_info['volume_title']}  
**章节**：第{chap_info['chapter']:03d}章 {chap_info['title']}  
**字数**：{count_effective_chars(strip_chapter_title_line(result.content))}字  
**创作日期**：{datetime.now().strftime('%Y-%m-%d')}  
**状态**：待审核

---

## 正文

{result.content}

---

*本章由 **笔墨** 撰写*

*创作团队：世建、情策、人设、笔墨、校审、科渊、史料*

*生成时间：{datetime.now().isoformat()}*

---

© 2026 OpenNovel v1.0 | Powered by iFlow
"""
                
                filename = f"第{chap_info['chapter']:03d}章.md"
                with open(os.path.join(chap_dir, filename), "w", encoding="utf-8") as f:
                    f.write(content_with_meta)
                
                written_count += 1
                total_words += count_effective_chars(result.content)
                
                # 更新字数统计
                project_manager.current_project.current_words += count_effective_chars(result.content)
                
                # 发送章节完成事件
                event_data = {
                    'event': 'chapter_complete',
                    'volume': chap_info['volume'],
                    'chapter': chap_info['chapter'],
                    'title': chap_info['title'],
                    'words': len(result.content),
                    'progress': written_count,
                    'total': total_planned,
                    'message': f"卷{chap_info['volume']}第{chap_info['chapter']}章完成，{len(result.content)}字"
                }
                yield f"data: {json.dumps(event_data, ensure_ascii=False)}\n\n"
            else:
                error_msg = f"卷{chap_info['volume']}第{chap_info['chapter']}章: {result.error}"
                errors.append(error_msg)
                error_event = {
                    'event': 'chapter_error',
                    'volume': chap_info['volume'],
                    'chapter': chap_info['chapter'],
                    'error': error_msg,
                    'progress': i + 1,
                    'total': total_planned
                }
                yield f"data: {json.dumps(error_event, ensure_ascii=False)}\n\n"
        except Exception as e:
            error_msg = f"卷{chap_info['volume']}第{chap_info['chapter']}章: {str(e)}"
            errors.append(error_msg)
            error_event = {
                'event': 'chapter_error',
                'volume': chap_info['volume'],
                'chapter': chap_info['chapter'],
                'error': error_msg,
                'progress': i + 1,
                'total': total_planned
            }
            yield f"data: {json.dumps(error_event, ensure_ascii=False)}\n\n"
    
    # 保存项目
    project_manager._save_project()
    
    # 发送完成事件
    complete_event = {
        'event': 'complete',
        'written_count': written_count,
        'total_words': total_words,
        'total_planned': total_planned,
        'errors': errors if errors else None,
        'message': f"批量写作完成：{written_count}/{total_planned}章，共{total_words}字"
    }
    yield f"data: {json.dumps(complete_event, ensure_ascii=False)}\n\n"

@router.post("/projects/{project_id}/chapters/batch")
async def batch_write_chapters(project_id: str, request: BatchWriteRequest, user: dict = Depends(require_auth)):
    """
    批量撰写所有剩余章节 (SSE流式响应)
    
    从指定位置开始，一次性写完所有未完成的章节
    使用Server-Sent Events实时推送进度
    """
    project_id = _validate_project_id(project_id)
    return StreamingResponse(
        batch_write_generator(project_id, request.start_volume, request.start_chapter),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )

@router.post("/projects/{project_id}/chapters/batch-sync")
async def batch_write_chapters_sync(project_id: str, request: BatchWriteRequest, user: dict = Depends(require_auth)):
    """
    批量撰写所有剩余章节（同步版本）
    
    从指定位置开始，一次性写完所有未完成的章节
    """
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 加载记忆管理器
    get_memory_manager(project_id)
    
    workflow_engine.current_phase = Phase.WRITING
    
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    # 加载角色名字
    names_file = os.path.join(project_dir, "names.json")
    default_names = {"protagonist": "林渊", "heroine": "苏雨柔"}
    if os.path.exists(names_file):
        with open(names_file, "r", encoding="utf-8") as f:
            default_names = json.load(f)
    
    # 读取大纲获取章节信息
    outline_file = os.path.join(project_dir, "大纲", "总大纲.md")
    if not os.path.exists(outline_file):
        raise HTTPException(status_code=400, detail="请先生成大纲")
    
    with open(outline_file, "r", encoding="utf-8") as f:
        outline_content = f.read()
    
    # 解析大纲获取卷和章节信息
    import re
    volumes_info = []
    
    # 中文数字映射
    chinese_nums = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9, '十': 10}
    
    def parse_chinese_num(text):
        """解析中文数字"""
        if text in chinese_nums:
            return chinese_nums[text]
        # 处理"十一"、"十二"等
        if text.startswith('十'):
            if len(text) == 1:
                return 10
            return 10 + chinese_nums.get(text[1], 0)
        return 0
    
    # 卷模式：支持"第一卷"、"卷1"、"第1卷"等格式
    volume_patterns = [
        r'第([一二三四五六七八九十\d]+)卷[：:\s]*([^\n（(]+)',  # 第一卷：标题
        r'卷(\d+)[：:\s]*([^\n（(]+)',  # 卷1：标题
    ]
    
    # 章节范围模式：第1–34章、第1-34章
    chapter_range_pattern = r'第(\d+)[–\-—~至](\d+)章[：:\s]*([^\n]+)'
    # 单章模式：第1章
    chapter_single_pattern = r'第(\d+)章[：:\s]*([^\n]+)'
    
    lines = outline_content.split('\n')
    current_volume = None
    
    for line in lines:
        # 尝试匹配卷
        vol_num = None
        vol_title = None
        for vp in volume_patterns:
            vol_match = re.search(vp, line)
            if vol_match:
                num_str = vol_match.group(1)
                if num_str.isdigit():
                    vol_num = int(num_str)
                else:
                    vol_num = parse_chinese_num(num_str)
                vol_title = vol_match.group(2).strip()
                break
        
        if vol_num:
            current_volume = {
                "volume": vol_num,
                "title": vol_title,
                "chapters": []
            }
            volumes_info.append(current_volume)
            continue
        
        # 尝试匹配章节范围
        range_match = re.search(chapter_range_pattern, line)
        if range_match and current_volume:
            start_ch = int(range_match.group(1))
            end_ch = int(range_match.group(2))
            ch_title = range_match.group(3).strip()
            # 展开章节范围
            for ch in range(start_ch, end_ch + 1):
                current_volume["chapters"].append({
                    "chapter": ch,
                    "title": f"{ch_title}" if start_ch == end_ch else f"{ch_title}（第{ch}章）"
                })
            continue
        
        # 尝试匹配单章节
        chap_match = re.search(chapter_single_pattern, line)
        if chap_match and current_volume:
            chap_num = int(chap_match.group(1))
            chap_title = chap_match.group(2).strip()
            # 避免重复添加
            if not any(c["chapter"] == chap_num for c in current_volume["chapters"]):
                current_volume["chapters"].append({
                    "chapter": chap_num,
                    "title": chap_title
                })
    
    # 如果解析失败，根据大纲中的总章节数生成默认结构
    if not volumes_info or all(len(v["chapters"]) == 0 for v in volumes_info):
        # 尝试从大纲中提取总章节数
        total_match = re.search(r'约(\d+)章|共(\d+)章|(\d+)章', outline_content)
        total_chapters = 167  # 默认
        if total_match:
            total_chapters = int(total_match.group(1) or total_match.group(2) or total_match.group(3))
        
        # 按字数目标计算卷数
        target_words = project_manager.current_project.target_words or 500000
        words_per_chapter = project_manager.current_project.chapter_words or 3000
        total_chapters = total_chapters or (target_words // words_per_chapter)
        
        # 生成默认5卷结构
        chapters_per_volume = total_chapters // 5
        for vol in range(1, 6):
            volumes_info.append({
                "volume": vol,
                "title": f"第{vol}卷",
                "chapters": [
                    {"chapter": (vol-1) * chapters_per_volume + ch, "title": f"第{(vol-1) * chapters_per_volume + ch}章"} 
                    for ch in range(1, chapters_per_volume + 1)
                ]
            })
    
    # 获取已完成的章节列表
    chapters_dir = os.path.join(project_dir, "章节")
    completed_chapters = set()
    if os.path.exists(chapters_dir):
        for vol_name in os.listdir(chapters_dir):
            vol_path = os.path.join(chapters_dir, vol_name)
            if os.path.isdir(vol_path):
                vol_num = 0
                if vol_name.startswith("卷"):
                    try:
                        vol_num = int(vol_name[1:])
                    except:
                        pass
                for chap_file in os.listdir(vol_path):
                    if chap_file.endswith('.md'):
                        chap_num = 0
                        if chap_file.startswith("第"):
                            try:
                                chap_num = int(chap_file[1:chap_file.index("章")])
                            except:
                                pass
                        if vol_num and chap_num:
                            completed_chapters.add((vol_num, chap_num))
    
    # 确定要写的章节
    chapters_to_write = []
    for vol_info in volumes_info:
        for chap_info in vol_info["chapters"]:
            vol = vol_info["volume"]
            chap = chap_info["chapter"]
            # 跳过已完成的章节
            if (vol, chap) in completed_chapters:
                continue
            # 跳过起始位置之前的章节
            if vol < request.start_volume:
                continue
            if vol == request.start_volume and chap < request.start_chapter:
                continue
            chapters_to_write.append({
                "volume": vol,
                "chapter": chap,
                "title": chap_info["title"],
                "volume_title": vol_info["title"]
            })
    
    if not chapters_to_write:
        return {
            "success": True,
            "message": "所有章节已完成，无需写作",
            "written_count": 0,
            "total_words": 0
        }
    
    # 笔墨主笔撰写
    agent = agents.get("笔墨")
    written_count = 0
    total_words = 0
    errors = []
    
    for chap_info in chapters_to_write:
        try:
            result = await agent.process({
                "project_name": project_manager.current_project.name,
                "volume": chap_info["volume"],
                "chapter": chap_info["chapter"],
                "outline": f"{chap_info['volume_title']} - {chap_info['title']}",
                "character_info": "",
                "world_info": "",
                "style": project_manager.current_project.style,
                "protagonist_name": default_names.get("protagonist", "萧远行"),
                "heroine_name": default_names.get("heroine", "苏晚晴")
            })
            
            if result.success:
                # 保存章节
                chap_dir = os.path.join(project_dir, "章节", f"卷{chap_info['volume']}")
                os.makedirs(chap_dir, exist_ok=True)
                
                content_with_meta = f"""# 第{chap_info['chapter']:03d}章

---

**卷名**：{chap_info['volume_title']}  
**章节**：第{chap_info['chapter']:03d}章 {chap_info['title']}  
**字数**：{count_effective_chars(strip_chapter_title_line(result.content))}字  
**创作日期**：{datetime.now().strftime('%Y-%m-%d')}  
**状态**：待审核

---

## 正文

{result.content}

---

*本章由 **笔墨** 撰写*

*创作团队：世建、情策、人设、笔墨、校审、科渊、史料*

*生成时间：{datetime.now().isoformat()}*

---

© 2026 OpenNovel v1.0 | Powered by iFlow
"""
                
                filename = f"第{chap_info['chapter']:03d}章.md"
                with open(os.path.join(chap_dir, filename), "w", encoding="utf-8") as f:
                    f.write(content_with_meta)
                
                written_count += 1
                total_words += count_effective_chars(result.content)
                
                # 更新字数统计
                project_manager.current_project.current_words += count_effective_chars(result.content)
            else:
                errors.append(f"卷{chap_info['volume']}第{chap_info['chapter']}章: {result.error}")
        except Exception as e:
            errors.append(f"卷{chap_info['volume']}第{chap_info['chapter']}章: {str(e)}")
    
    # 保存项目
    project_manager._save_project()
    
    return {
        "success": True,
        "written_count": written_count,
        "total_words": total_words,
        "total_planned": len(chapters_to_write),
        "errors": errors if errors else None,
        "message": f"已完成 {written_count}/{len(chapters_to_write)} 章的撰写，共 {total_words} 字"
    }


class ChapterContentUpdate(BaseModel):
    """手动保存章节内容请求（用户编辑）"""
    content: str


@router.put("/projects/{project_id}/chapters/{volume}/{chapter}/content")
async def update_chapter_content(
    project_id: str, volume: int, chapter: int,
    request: ChapterContentUpdate, user: dict = Depends(require_auth),
):
    """手动保存章节内容（前端编辑器保存）"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")

    content = request.content or ""
    if not content.strip():
        raise HTTPException(status_code=400, detail="章节内容不能为空")

    # 查找章节文件（与 get_chapter 一致）
    chapter_file = os.path.join(project_dir, "章节", f"卷{volume}", f"第{chapter:03d}章.md")
    if not os.path.exists(chapter_file):
        for alt in (os.path.join(project_dir, "章节", f"卷{volume}", f"第{chapter}章.md"),
                    os.path.join(project_dir, "章节", f"第{volume}卷", f"第{chapter:03d}章.md")):
            if os.path.exists(alt):
                chapter_file = alt
                break
        else:
            raise HTTPException(status_code=404, detail=f"Chapter {volume}-{chapter} not found")

    # 读取旧内容
    with open(chapter_file, "r", encoding="utf-8") as f:
        original = f.read()
    if original.strip() == content.strip():
        # 内容确实没变：不标 stale（否则会触发一次无谓的摘要重建）
        return {"success": True, "unchanged": True,
                "word_count": count_effective_chars(strip_chapter_title_line(content)),
                "message": "内容无变化"}

    # 创建版本备份
    # 同一章节 5 分钟内的连续保存合并为一个版本：光标停顿 2s 自动保存会反复触发，
    # 若每次都落一份完整正文，版本列表会被大量几十秒的快照淹没，作者反而找不到可回退的节点。
    version_dir = os.path.join(project_dir, "版本记录", f"卷{volume}", f"第{chapter:03d}章")
    os.makedirs(version_dir, exist_ok=True)
    existing_versions = sorted(
        (p for p in os.listdir(version_dir) if p.startswith("v_") and p.endswith(".md")),
        key=lambda p: os.path.getmtime(os.path.join(version_dir, p)),
    )
    last_version = os.path.join(version_dir, existing_versions[-1]) if existing_versions else None
    # 窗口内沿用既有版本文件（本次改动并入该版本），窗口外才新建。
    # 注意 version_file 必须在两个分支都有值：返回值里要用它，之前只在新建分支赋值，
    # 二次保存走合并分支时直接 UnboundLocalError → 500。
    version_file = last_version
    if not version_file or (time.time() - os.path.getmtime(version_file)) >= 300:
        version_file = os.path.join(version_dir, f"v_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md")
        with open(version_file, "w", encoding="utf-8") as f:
            f.write(original)

    # 写回章节文件（原子写入）
    from src.utils.atomic_io import atomic_write_text
    atomic_write_text(chapter_file, content)

    # 记录修改日志
    logs_dir = os.path.join(project_dir, "修改记录")
    os.makedirs(logs_dir, exist_ok=True)
    log_file = os.path.join(logs_dir, "modifications.json")
    logs = []
    if os.path.exists(log_file):
        with open(log_file, "r", encoding="utf-8") as f:
            try:
                logs = json.load(f)
            except (json.JSONDecodeError, TypeError):
                logs = []
    logs.append({
        "timestamp": datetime.now().isoformat(),
        "volume": volume,
        "chapter": chapter,
        "action": "manual_save",
        "user": user.get("username", "unknown"),
        "length_before": len(original),
        "length_after": len(content),
    })
    with open(log_file, "w", encoding="utf-8") as f:
        json.dump(logs, f, ensure_ascii=False, indent=2)

    # 正文已变：该章摘要及其派生的角色/事件记忆与正文分叉，标记失效待重建。
    # 不在这里同步重跑模型——保存是高频动作，重建单章要几十秒。
    summary_stale = False
    try:
        from src.core.tracking_manager import TruthFileManager  # noqa: F401  (类型提示用)
        tm = get_truth_manager(project_id)
        summary_stale = tm.mark_summary_stale(volume, chapter, reason="manual_save")
    except Exception as e:
        logger.warning("标记摘要失效失败：%s", e)

    # 创作日志：手动保存也是一次真实落盘，与自动生成同记一条
    try:
        from src.utils.chapter_titles import extract_chapter_title
        from src.utils.creation_log import append_creation_log
        append_creation_log(project_dir, volume=volume, chapter=chapter,
                            title=extract_chapter_title(content) or "",
                            words=count_effective_chars(strip_chapter_title_line(content)),
                            mode="manual_save", source="editor")
    except Exception as e:
        logger.warning("创作日志写入失败（不影响保存）：%s", e)

    return {
        "success": True,
        "volume": volume,
        "chapter": chapter,
        "word_count": count_effective_chars(strip_chapter_title_line(content)),
        "chars": len(content),
        "version": os.path.basename(version_file),
        "summary_stale": summary_stale,
        "message": "章节已保存" + ("（该章摘要已标为待重建）" if summary_stale else ""),
    }

@router.post("/projects/{project_id}/chapters/{volume}/{chapter}/summary/rebuild")
async def rebuild_chapter_summary_endpoint(project_id: str, volume: int, chapter: int,
                                           user: dict = Depends(require_auth)):
    """改稿后重建该章摘要与角色记忆，并清掉 stale 标记。

    与 /truth/regenerate 共用 src/core/truth_rebuild.py 里的同一份实现。
    失败返回 502 且保留 stale 标记（不把"没重建"伪装成成功）。
    """
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    agent = agents.get("笔墨")
    if agent is None:
        raise HTTPException(status_code=503, detail="笔墨Agent未初始化")

    from src.core.truth_rebuild import rebuild_chapter_summary

    tm = get_truth_manager(project_id)
    result = await rebuild_chapter_summary(project_dir, volume, chapter, agent, tm)
    if not result.get("ok"):
        raise HTTPException(status_code=502, detail=f"摘要重建失败：{result.get('error')}")

    # 重建的是最新章时才刷新快照；重建历史章不动当前指针（truth_rebuild 内部已还原）
    try:
        if int(getattr(tm.world_state, "current_chapter", 0) or 0) == chapter:
            tm.create_snapshot(chapter, volume)
    except Exception as e:
        logger.warning("重建后创建快照失败：%s", e)

    summary = result.get("summary") or {}
    return {
        "success": True,
        "rebuilt": True,
        "volume": volume,
        "chapter": chapter,
        "word_count": result.get("word_count"),
        "title": summary.get("title"),
        "key_events": len(summary.get("key_events") or []),
        "characters_written": result.get("characters_written") or [],
    }


class ChapterAssistRequest(BaseModel):
    """写作辅助：续写 / 润色"""
    mode: str = "continue"  # continue | polish
    target_text: Optional[str] = ""  # polish: 待润色段落（必填）
    anchor: Optional[str] = ""       # continue: 续写锚点段落（空 = 文末续写）
    instruction: Optional[str] = ""  # 可选补充指令
    save_to_chapter: Optional[StrictInt] = None  # 续写/润色结果追加写入的目标章节号；None=追加到当前章节（默认落盘正文）


def _bump_project_words(project_dir: str, project_id: str, delta: int) -> None:
    """
    F17：按有效字数增量校准项目统计。

    直接改写项目 project.json，避免依赖全局 current_project 造成跨项目污染；
    若该项目的 ProjectInfo 正好在内存中，同步更新内存值。
    """
    if delta <= 0:
        return
    meta_file = os.path.join(project_dir, "project.json")
    if os.path.exists(meta_file):
        try:
            with open(meta_file, "r", encoding="utf-8") as f:
                meta = json.load(f)
            meta["current_words"] = int(meta.get("current_words", 0) or 0) + delta
            with open(meta_file, "w", encoding="utf-8") as f:
                json.dump(meta, f, ensure_ascii=False, indent=2)
        except Exception:
            pass
    try:
        cur = getattr(project_manager, "current_project", None)
        if cur is not None and getattr(cur, "project_id", "") == project_id:
            cur.current_words = int(getattr(cur, "current_words", 0) or 0) + delta
    except Exception:
        pass


@router.post("/projects/{project_id}/chapters/{volume}/{chapter}/assist")
async def chapter_assist(
    project_id: str, volume: int, chapter: int,
    request: ChapterAssistRequest, user: dict = Depends(require_auth),
):
    """段落级写作辅助：续写 / 润色（复用笔墨 Agent，DeepSeek 链路）"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")

    chapter_file = os.path.join(project_dir, "章节", f"卷{volume}", f"第{chapter:03d}章.md")
    if not os.path.exists(chapter_file):
        for alt in (os.path.join(project_dir, "章节", f"卷{volume}", f"第{chapter}章.md"),
                    os.path.join(project_dir, "章节", f"第{volume}卷", f"第{chapter:03d}章.md")):
            if os.path.exists(alt):
                chapter_file = alt
                break
        else:
            raise HTTPException(status_code=404, detail=f"Chapter {volume}-{chapter} not found")

    with open(chapter_file, "r", encoding="utf-8") as f:
        original_content = f.read()

    names_file = os.path.join(project_dir, "names.json")
    default_names = {"protagonist": "林渊", "heroine": "苏雨柔"}
    if os.path.exists(names_file):
        with open(names_file, "r", encoding="utf-8") as f:
            default_names = json.load(f)

    # 从目标项目的 project.json 读取风格/题材（避免误用 current_project 的全局当前项目）
    project_meta = {}
    project_meta_file = os.path.join(project_dir, "project.json")
    if os.path.exists(project_meta_file):
        with open(project_meta_file, "r", encoding="utf-8") as f:
            project_meta = json.load(f)

    agent = agents.get("笔墨")
    if agent is None:
        raise HTTPException(status_code=503, detail="笔墨 Agent 未就绪")

    instruction = (request.instruction or "").strip()
    mode = request.mode if request.mode in ("continue", "polish") else "continue"

    # F10：目标章节校验前置（StrictInt 已拒绝布尔/字符串；此处校验范围与存在性）
    target_chapter = request.save_to_chapter if request.save_to_chapter is not None else chapter
    if target_chapter < 1 or target_chapter > chapter + 1:
        raise HTTPException(status_code=400, detail={
            "message": f"save_to_chapter 超出允许范围 [1, {chapter + 1}]",
            "requested": target_chapter,
        })
    target_dir = os.path.join(project_dir, "章节", f"卷{volume}")
    target_file = os.path.join(target_dir, f"第{target_chapter:03d}章.md")
    if target_chapter != chapter and not os.path.exists(target_file):
        raise HTTPException(status_code=400, detail={
            "message": f"目标章节 第{target_chapter:03d}章 不存在，禁止写入非当前章节",
            "requested": target_chapter,
        })

    if mode == "polish":
        target = (request.target_text or "").strip()
        if not target:
            raise HTTPException(status_code=400, detail="润色需要提供目标段落（target_text）")
        prompt = f"""请润色下面这段小说段落，保持原意、人物口吻与叙事风格，使表达更生动流畅。

## 待润色段落
{target}

## 补充要求
{instruction if instruction else "无，按上述要求润色即可"}

请只输出润色后的段落本身，不要解释、不要加标题。"""
    else:
        anchor_text = (request.anchor or "").strip()
        if anchor_text:
            marker = anchor_text[-30:]
            idx = original_content.find(marker)
            prefix = original_content[:idx + len(marker)] if idx >= 0 else original_content
            hint = "\n请从上方内容（锚点段落之后）继续续写，与锚点段落自然衔接。"
        else:
            prefix = original_content
            hint = "\n请直接从文末继续续写。"
        prompt = f"""请续写下面这部小说章节，保持原有风格、人物与节奏，情节自然推进。

## 已有内容
{prefix}

## 续写要求
{hint}
{instruction if instruction else "续写约 300-500 字，与上文无缝衔接。"}

请只输出续写的新内容（不要重复已有内容、不要输出标题和解释）。"""

    BLOCKING_TYPES = {
        "json_residue", "json_braces", "english_line", "reasoning_line",
        "markdown_residue", "placeholder_end", "empty",
    }
    base_payload = {
        "project_name": project_meta.get("name", "未命名"),
        "volume": volume,
        "chapter": chapter,
        "style": project_meta.get("style", "热血爽文"),
        "genre": project_meta.get("genre", "玄幻"),
        "protagonist_name": default_names.get("protagonist", "林渊"),
        "heroine_name": default_names.get("heroine", "苏雨柔"),
        "min_words": 300,  # 续写/润色为段落级产出，字数门槛放宽
        "skip_missing_check": True,
    }

    # F11：结构层命中自动重试 1 次（附问题清单），两次失败终止且不落盘正文
    clean_text = ""
    issues: List[dict] = []
    blocking: List[dict] = []
    attempts_used = 0
    result = None
    for attempt in range(2):
        payload = dict(base_payload, outline=prompt)
        if attempt == 1:
            payload["outline"] = prompt + (
                "\n\n【格式重试】上一次输出未通过格式检查，请严格只输出纯正文，"
                "禁止 JSON 结构、标题、解释、整行英文。需修正：\n"
                + "\n".join(f"- {i['detail']}" for i in blocking)
            )
        try:
            result = await agent.process(payload)
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"AI 服务调用失败: {e}")
        if not result.success:
            # 502 必须能说明为什么失败：把自检 issues 透出来，否则只剩"已尝试3次"
            review_issues = (result.metadata or {}).get("issues") or []
            detail = result.error or "AI 生成失败"
            if review_issues:
                detail += "｜" + "；".join(str(i) for i in review_issues[:5])
            raise HTTPException(status_code=502, detail=detail)
        attempts_used = attempt + 1
        clean_text = clean_model_output(result.content)
        issues = check_structural_issues(clean_text)
        blocking = [i for i in issues if i["type"] in BLOCKING_TYPES]
        if not blocking:
            break

    # F14：审校记录全链路快照（与落盘目标同源，按 target_chapter 存放）
    record_dir = os.path.join(project_dir, "审校记录", f"卷{volume}")
    try:
        os.makedirs(record_dir, exist_ok=True)
        record_file = os.path.join(record_dir, f"第{target_chapter:03d}章.json")
        records: List[dict] = []
        if os.path.exists(record_file):
            try:
                with open(record_file, "r", encoding="utf-8") as f:
                    records = json.load(f)
            except Exception:
                records = []
        records.append({
            "time": datetime.now().isoformat(),
            "mode": mode,
            "target": ((request.target_text or "")[:200] if mode == "polish" else (request.anchor or "")[:200]),
            "instruction": (request.instruction or "")[:300],
            "requested_save_to_chapter": request.save_to_chapter,
            "target_chapter": target_chapter,
            "target_file": target_file,
            "attempts": attempts_used,
            "result": result.content,
            "clean_result": clean_text,
            "raw_word_count": len(result.content),
            "effective_word_count": count_effective_chars(clean_text),
            "structural_issues": blocking,
        })
        with open(record_file, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2)
        saved = True
        saved_to = os.path.join("审校记录", f"卷{volume}", f"第{target_chapter:03d}章.json")
    except Exception:
        saved, saved_to = False, ""

    raw_chars = len(clean_text)
    effective_words = count_effective_chars(clean_text)

    # 两次尝试仍命中断言：不落盘，结果与问题清单均已在审校记录中可追溯
    if blocking:
        raise HTTPException(status_code=422, detail={
            "message": "AI 输出未通过结构质量检查（已自动重试 1 次），未写入章节；原始结果已保存到审校记录",
            "issues": blocking,
            "record": saved_to if saved else None,
            "attempts": attempts_used,
        })

    # F12 语义层（关系/称呼 + 串名）：只标记不改写，不阻断落盘（作家主权）
    rel_map = load_relationships(project_dir)
    legal_names = {v for v in (default_names or {}).values() if isinstance(v, str)}
    for speaker, spec in (rel_map or {}).items():
        legal_names.add(speaker)
        for target in ((spec or {}).get("relations") or {}):
            legal_names.add(target)
    semantic_issues = check_semantic_issues(clean_text, rel_map) + check_name_drift(
        clean_text,
        collect_foreign_names(project_manager.projects_root, project_id, legal_names),
    )

    # 追加写入目标章节文件 + 写后回读校验（F09 L3 / F13）
    saved_to_chapter = None
    new_sha = None
    chapter_save_error = None
    try:
        os.makedirs(target_dir, exist_ok=True)
        old_content = None
        if os.path.exists(target_file):
            with open(target_file, "r", encoding="utf-8") as f:
                old_content = f.read()
            combined = old_content.rstrip() + "\n\n" + clean_text + "\n"
        else:
            combined = clean_text + "\n"
        with open(target_file, "w", encoding="utf-8") as f:
            f.write(combined)
        # 回读：内容必须与写入完全一致，否则回滚
        with open(target_file, "r", encoding="utf-8") as f:
            written = f.read()
        if written != combined:
            if old_content is not None:
                with open(target_file, "w", encoding="utf-8") as f:
                    f.write(old_content)
            else:
                os.remove(target_file)
            raise RuntimeError("写后回读内容不一致，已回滚")
        new_sha = hashlib.sha256(written.encode("utf-8")).hexdigest()
        saved_to_chapter = os.path.join("章节", f"卷{volume}", f"第{target_chapter:03d}章.md")
        # F17：落盘成功后同步项目统计（有效字数增量）
        _bump_project_words(project_dir, project_id, effective_words)
    except Exception as e:
        chapter_save_error = str(e)
        saved_to_chapter = None

    return {
        "success": True,
        "mode": mode,
        "text": clean_text,
        "word_count": effective_words,   # 兼容字段：改为有效字数口径
        "raw_chars": raw_chars,
        "saved": saved,
        "saved_to": saved_to,
        "saved_to_chapter": saved_to_chapter,
        "new_sha": new_sha,
        "attempts": attempts_used,
        "quality_warnings": [
            i for i in issues
            if i["type"] in ("double_punct", "duplicate_word", "missing_predicate", "below_min_words")
        ] + semantic_issues,
        "needs_review": bool(semantic_issues),
        "chapter_save_error": chapter_save_error,
    }


class AutoChapterRequest(BaseModel):
    """F18 一键整章：大纲 → 正文 → 自审 → 评分 → 落盘"""
    outline: Optional[str] = ""
    character_info: Optional[str] = ""
    world_info: Optional[str] = ""
    instruction: Optional[str] = ""
    save: bool = True                 # False 时只生成并评分，不落盘
    overwrite: bool = False           # 章节已存在且非空时默认拒绝覆盖
    score: bool = True                # 是否调用校审 Agent 评分
    summarize: bool = True            # 落盘后是否生成章节摘要并写真相文件
    min_words: Optional[int] = None   # 不传时：有章节卡就取卡的 target_words，否则 1200
    ending_at: Optional[str] = ""     # 结尾落点：正文必须写到这个画面即止（结构化约束）


# 落点前不该出现的"收束/离场"词：出现即视为"先离场、再把落点句贴到最后"
# 只留强信号。「转身/迈步/走向/前往」这类是普通动作（转身递给协理执事、转身回到账房），
# 在落点前出现不等于离场收场（实测 028 第 4 稿就因此被误判）。
ENDING_EXIT_WORDS = (
    "离开", "离去", "背影", "渐行渐远", "告辞", "退出", "走出",
    "新的篇章", "新的故事", "才刚刚开始", "踏出",
)

# 落点前 40 字内的场景硬切换词：说明落点句是从另一个画面"切"过去的，不是停在那里
ENDING_SWITCH_WORDS = ("与此同时", "同一时间", "另一边", "而在", "就在这时", "忽然", "然而")


def _check_ending(text: str, ending_at: str) -> Dict[str, Any]:
    """检查正文是否"停在"声明的结尾画面。只做标记，不改写正文。

    旧判据只看落点二元组是否出现在末 400 字——对"先写转身/走向新篇章，再把落点句
    贴到最后一行"是宽容的，hit=True 并不代表落点收住。这里补两条硬判据，三条全满足才算 hit：
      1) tail_ok：落点句末端之后不得再有实质内容（允许 ≤10 个标点/空白）；
      2) exit_words：落点句起点前 60 字（约 1 句）内不得出现离场/预告词。
         留 150 字会把上一段里的动作也算进来（"转身递给协理执事"距落点两段），误判成离场。
    """
    tail = (text or "").strip()[-400:]
    grams = [ending_at[i:i + 2] for i in range(max(0, len(ending_at) - 1))]
    grams = [g for g in grams if re.fullmatch(r"[\u4e00-\u9fa5]{2}", g)]
    if not grams:
        return {"declared": ending_at, "hit": None, "ratio": None, "tail": tail}
    uniq = set(grams)
    ratio = sum(1 for g in uniq if g in tail) / len(uniq)

    # 落点句末端：最后一个命中二元组的位置
    last_pos = -1
    for g in uniq:
        p = tail.rfind(g)
        if p > last_pos:
            last_pos = p
    residual = re.sub(r"[\s\W_]", "", tail[last_pos + 2:]) if last_pos >= 0 else ""
    tail_ok = last_pos >= 0 and len(residual) <= 10

    # 落点句起点（按声明长度回退），检查它之前是否已在收场
    start = max(0, last_pos - max(0, len(ending_at) - 2)) if last_pos >= 0 else 0
    before = tail[max(0, start - 60):start]
    exit_words = [w for w in ENDING_EXIT_WORDS if w in before]
    near = tail[max(0, start - 40):start]
    switch_words = [w for w in ENDING_SWITCH_WORDS if w in near]

    if ratio < 0.5:
        reason = f"落点未命中（ratio={ratio:.2f}）"
    elif not tail_ok:
        reason = f"落点句之后仍有 {len(residual)} 字内容"
    elif exit_words:
        reason = "落点前出现离场过渡：" + "／".join(exit_words)
    elif switch_words:
        reason = "落点句由另一个画面硬切过来：" + "／".join(switch_words)
    else:
        reason = "ok"

    return {
        "declared": ending_at,
        "hit": bool(ratio >= 0.5 and tail_ok and not exit_words and not switch_words),
        "ratio": round(ratio, 2),
        "tail_ok": tail_ok,
        "residual_chars": len(residual),
        "exit_words": exit_words,
        "switch_words": switch_words,
        "reason": reason,
        "tail": tail,
    }


SEMANTIC_ENDING_PROMPT = """你在做小说结尾判定。只判断，不改写，不评价文笔。

【声明的结尾画面】
「{ending_at}」

【正文最后 400 字】
{tail}

按顺序做四步：
1. 在最后 400 字里找到「声明的结尾画面」出现的位置。
2. 把紧挨在这个画面**之前**的那一句话，原样抄出来。
3. 判断这两句的接续关系：
   - 「同场景」：前句在**推进动作或对话**（谁做了什么、谁说了什么、谁看向哪里），结尾画面接着这批人在同一地点继续。
   - 「硬接」：前句是**描写或收束**——气氛变得如何、景象如何、名字/器物呈现什么状态、众人如何感慨、对后文的预告或总结；场景已经停住，而结尾画面突然另起一个动作或人物。
   - 判断依据是前句在"做事"还是在"描写/收束"，不是主语是谁。
4. 看结尾画面之后还有没有别的内容。

只输出一个 JSON，不要解释：
{{"prev_line": "原样抄出的前一句", "previous_is_same_scene": true 或 false, "stops_at_ending": true 或 false, "reason": "20 字以内"}}
其中 stops_at_ending 只有在「previous_is_same_scene 为 true」且「画面之后没有别的内容」时才为 true。"""


def _salvage_verdict(raw: str) -> Dict[str, Any]:
    """从被截断的 JSON 里按字段捞结论。

    语义复核要求模型回抄前一句，长句 + 模型输出上限（部分模型 4096 tokens）会把 JSON
    断在中间，`_extract_json_object` 因此拿不到平衡对象、整段判为「输出无法解析」而转人工。
    这里只捞已经明确输出的布尔字段，不改判定语义；两个字段不齐仍按未核实处理。
    """
    out: Dict[str, Any] = {}
    for key in ("stops_at_ending", "previous_is_same_scene"):
        m = re.search(rf'"{key}"\s*:\s*(true|false)', raw or "", re.I)
        if m:
            out[key] = m.group(1).lower() == "true"
    exec_ = re.search(r'"reason"\s*:\s*"([^"]{0,60})', raw or "")
    if exec_:
        out["reason"] = exec_.group(1)
    return out


async def _check_ending_semantic(agent, text: str, ending_at: str) -> Dict[str, Any]:
    """一次轻量 LLM 判定：正文是否停在该画面。只标记，不改写。

    词表法抓不到「纯描写但仍是另一个画面」，这里补的就是这类漏判。
    任何失败（超时/通道/解析）都返回 checked=False，让调用方退回规则判定，不阻塞主流程。
    通道走"自动调度"会落到不同模型（实测出现过 nemotron / agnes），单次判定不稳，
    因此失败重试一次，两次都拿不到结论才降级。
    """
    tail = (text or "").strip()[-400:]
    prompt = SEMANTIC_ENDING_PROMPT.format(ending_at=ending_at, tail=tail)

    # 两次判定必须落在同一个模型上。agents 的 model_name 常是「自动调度」，交给路由器会在
    # 两次调用之间落到不同模型（实测 nemotron / agnes），结论天然不一致 → 每次都只能转人工。
    # 先把「自动调度」解析成具体模型并固化，再以 temperature=0 调两次做一致性校验。
    fixed_model = (getattr(getattr(agent, "config", None), "model_name", "") or "").strip()
    router = None
    try:
        router = getattr(agent.model_manager, "router", None)
        if router is not None and fixed_model in ("", "自动调度", "auto"):
            picked = router.select_model(task_type="chapter_write")
            if picked:
                fixed_model = picked
                logger.info("语义复核固化模型：自动调度 -> %s", picked)
    except Exception as e:  # noqa: BLE001  解析失败不阻塞，退回自动调度
        logger.warning("语义复核固化模型失败，退回自动调度：%s", e)

    attempts_all: List[Dict[str, Any]] = []
    models_seen: List[str] = []
    errors: List[str] = []

    async def _probe(model_name: str) -> Optional[Dict[str, Any]]:
        """同一个模型连跑两次：两次都拿到结论且一致，才算这个模型给出了判定。"""
        verdicts: List[bool] = []
        details: List[Dict[str, Any]] = []
        used: List[str] = []
        first_used = ""
        err = ""
        for attempt in range(2):
            # 第二次锁定第一次实际使用的模型，避免路由 fallback 让两次落在不同模型上
            prefer = first_used or model_name
            try:
                resp = await asyncio.wait_for(
                    agent.model_manager.call_model(
                        # 300 会被推理型模型的自省段吃光，只剩围栏「```」，判据无法解析（实测两次）
                        prefer, prompt, max_tokens=1500, temperature=0.0
                    ),
                    # 30s 会让部分模型正好卡在边界超时（实测每 4 次尝试约 2 次），放到 45s
                    timeout=45,
                )
            except Exception as e:
                err = f"{type(e).__name__}: {e}"
                continue
            if not resp or not resp.get("success"):
                err = (resp or {}).get("error") or "模型调用失败"
                continue

            # ModelManager 返回 {"success", "response", ...}；兼容 content 键
            raw = resp.get("response") or resp.get("content") or ""
            used_name = resp.get("model_used") or prefer
            if attempt == 0:
                first_used = used_name
            used.append(used_name)
            data = _extract_json_object(raw)
            salvaged = False
            if not isinstance(data.get("stops_at_ending"), bool):
                salv = _salvage_verdict(raw)
                if isinstance(salv.get("stops_at_ending"), bool):
                    data = salv
                    salvaged = True
            stops = data.get("stops_at_ending")
            same_scene = data.get("previous_is_same_scene")
            if not isinstance(stops, bool):
                err = "输出无法解析"
                details.append({"attempt": attempt + 1, "raw": raw[:120]})
                continue

            verdicts.append(stops)
            details.append({
                "attempt": attempt + 1,
                "stops_at_ending": stops,
                "previous_is_same_scene": same_scene if isinstance(same_scene, bool) else None,
                "prev_line": str(data.get("prev_line") or "")[:120],
                "reason": str(data.get("reason") or "")[:60],
                "model_used": resp.get("model_used") or "",
                "truncated_salvaged": salvaged,
            })

        attempts_all.extend(details)
        models_seen.extend(used)
        if err:
            errors.append(err)
        if len(verdicts) == 2 and verdicts[0] != verdicts[1]:
            errors.append("两次判定结论不一致")
            return None
        if len(verdicts) != 2 or len(set(used)) != 1:
            # 只拿到一次结论（或两次落到不同模型）→ 不构成一致性校验
            return None
        return details[-1]

    verdict = await _probe(fixed_model)
    if verdict is None and router is not None:
        # 主模型持续给不出可用结论时（实测 glm-5.2 两次只回围栏「```」），换一个模型再试两次；
        # 一致性仍在同一模型内部校验，不拿两个模型的判断互相背书。
        fallback = ""
        try:
            fallback = router.select_model(
                task_type="chapter_write",
                exclude_models=sorted(set(models_seen)) or [fixed_model],
            )
        except Exception as e:  # noqa: BLE001
            logger.warning("语义复核挑选备用模型失败：%s", e)
        if fallback and fallback not in set(models_seen):
            logger.warning("语义复核 %s 未给出可用结论，换 %s 重试", fixed_model, fallback)
            verdict = await _probe(fallback)

    if verdict is None:
        return {
            "checked": False,
            "error": errors[-1] if errors else "语义判定失败",
            "models_used": sorted(set(models_seen)),
            "attempts": attempts_all,
        }

    return {
        "checked": True,
        "stops_at_ending": verdict["stops_at_ending"],
        "previous_is_same_scene": verdict.get("previous_is_same_scene"),
        "prev_line": verdict.get("prev_line", ""),
        "reason": verdict.get("reason", ""),
        "model_used": verdict.get("model_used", ""),
        "attempts": len(attempts_all),
        "samples": 2,
    }


def _suggest_ending_cut(text: str, ending_at: str) -> Dict[str, Any]:
    """给出"可删除的过渡段"建议。只建议，不改写正文，供人工/UI 一键处置。

    只在语义判定「前一句不是同一场景」时才有意义：那个前段就是被硬接上来的另一个画面。
    """
    paras = [p.strip() for p in re.split(r"\n+", text or "") if p.strip()]
    if len(paras) < 2:
        return {}
    last = paras[-1]
    key = (ending_at or "").strip()[:12]
    if not key or key not in last:
        # 落点句不在末段（跨段或后面还有字），不做整段删除建议
        return {}
    prev = paras[-2]
    if len(prev) < 20:
        return {}
    return {
        "position": "落点句前一段",
        "text": prev,
        "chars": len(prev),
        "note": "仅为建议：删除该段后需人工确认结尾衔接，系统不改写正文",
    }


def _apply_ending_semantic(ending_check: Dict[str, Any], sem: Dict[str, Any],
                           text: str, ending_at: str) -> Dict[str, Any]:
    """把语义结论合并进 ending_check。

    保底原则：语义只做标记、绝不改写 hit——
      - 判到位且认为贴尾：semantic_suspect，给删除建议，要求人工复核；
      - 判到位且认为收住了：不加任何标记；
      - 没判成（两次不一致 / 全部通道失败 / 解析失败 / 抛异常）：semantic_unverified，
        同样要求人工复核。**模型没复核成功时不能当默认通过。**
    """
    ending_check["semantic"] = sem

    if not sem.get("checked"):
        ending_check["semantic_unverified"] = True
        ending_check["manual_review_required"] = True
        ending_check["semantic_note"] = (
            "语义复核未成功，已转人工复核：" + (sem.get("error") or "未知原因")
        )
        return ending_check

    if sem.get("stops_at_ending") is False:
        ending_check["semantic_suspect"] = True
        ending_check["manual_review_required"] = True
        ending_check["semantic_note"] = "语义存疑（未据此改判）：" + (sem.get("reason") or "")
        if sem.get("previous_is_same_scene") is False:
            sug = _suggest_ending_cut(text, ending_at)
            if sug:
                ending_check["suggested_cut"] = sug
    return ending_check


async def _run_ending_semantic(agent, ending_check: Dict[str, Any], text: str, ending_at: str) -> None:
    """规则命中后跑语义，并合并结果。任何异常都落到「未复核成功 → 人工复核」。"""
    try:
        sem = await _check_ending_semantic(agent, text, ending_at)
    except Exception as e:
        sem = {"checked": False, "error": f"{type(e).__name__}: {e}"}
    _apply_ending_semantic(ending_check, sem, text, ending_at)


def _notify_manual_review(project_id: str, volume: int, chapter: int,
                          ending_check: Dict[str, Any]) -> None:
    """保底：结尾需人工复核时写一条站内通知（按其通知设置尝试邮件/桌面）。

    任何异常只记 warning，不影响生成本身。
    """
    try:
        from src.api.routers.notifications import (  # 延迟导入，避免启动期循环
            NS, TYPE_TASK, _get_settings, _dnd_active, _deliver_mark, _send_mail,
        )
        from src.core import platform_store

        s = _get_settings()
        muted = bool(s.get("dnd_enabled")) and _dnd_active(
            str(s.get("dnd_start", "22:00")), str(s.get("dnd_end", "08:00"))
        )
        dm = _deliver_mark(muted)
        ec = ending_check or {}
        reason = ec.get("semantic_note") or "结尾需复核"
        cut = ec.get("suggested_cut") or {}
        body = f"第{volume}卷第{chapter}章结尾：{reason}"
        if ec.get("semantic_unverified"):
            body += "（模型未完成复核，按未通过处理）"
        if cut.get("text"):
            body += f"\n建议删除落点前一段（{cut.get('chars')}字）：{str(cut.get('text'))[:80]}…"

        key = f"chapter_{project_id}_{volume}_{chapter}_ending_review"
        ev = {
            "type": TYPE_TASK, "title": "章节结尾需人工复核", "body": body,
            "time": datetime.utcnow().isoformat(), "read": False,
            "target": "/projects",  # 前端无章节详情路由，指向项目列表，章节信息在 body 里
            **dm,
        }
        ev["email_delivered"] = _send_mail(ev)
        ev["desktop_state"] = "trigger" if dm.get("desktop_push") else "off"
        platform_store.put(NS, key, ev)
        logger.warning("[R9] 章节结尾转人工复核 %s-%s-%s：%s", project_id, volume, chapter, reason)
    except Exception as e:
        logger.warning("人工复核通知写入失败（不影响生成）：%s", e)


def _extract_json_object(text: str) -> Dict[str, Any]:
    """从模型输出中截取首个平衡的 JSON 对象（容忍前导说明、```围栏、尾部噪声）。"""
    if not isinstance(text, str) or not text.strip():
        return {}
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*", "", t)
    t = re.sub(r"\s*```$", "", t)
    start = t.find("{")
    if start < 0:
        return {}
    depth, in_str, esc = 0, False, False
    for i in range(start, len(t)):
        ch = t[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        data = json.loads(t[start:i + 1], strict=False)
                    except Exception:
                        return {}
                    return data if isinstance(data, dict) else {}
    return {}


async def _score_chapter(project_id: str, project_dir: str, content: str) -> Dict[str, Any]:
    """
    F18 评分步骤：复用校审 Agent，返回 {score, issues, summary}。
    任何失败都返回 {"error": ...}，不阻断已落盘的正文。
    """
    agent = agents.get("校审")
    if agent is None:
        return {"error": "校审 Agent 未就绪"}
    names_file = os.path.join(project_dir, "names.json")
    names = {"protagonist": "林渊", "heroine": "苏雨柔"}
    if os.path.exists(names_file):
        try:
            with open(names_file, "r", encoding="utf-8") as f:
                names = json.load(f)
        except Exception:
            pass
    prompt = f"""## 审核任务
对以下章节做一次全面审核，只输出 JSON。

## 章节内容
{content[:6000]}

## 章节信息
- 主角：{names.get('protagonist')}
- 女主：{names.get('heroine')}

## 审核要求
1. 角色问题：人名错误、性格不一致、行为逻辑问题
2. 剧情问题：逻辑漏洞、前后矛盾、节奏问题
3. 文风问题：重复用词、句式单一、AI 痕迹
4. 一致性问题：与已有设定冲突

## 输出格式
{{"score": 85, "issues": [{{"type": "error|warning|suggestion", "category": "角色|剧情|文风|一致性", "location": "", "original": "", "suggested": "", "reason": ""}}], "summary": "整体评价"}}
直接输出 JSON，不要有其他内容。"""
    try:
        raw = agent.call_model(prompt)
        if asyncio.iscoroutine(raw):
            raw = await raw
        if isinstance(raw, dict) and not raw.get("success", True) and not raw.get("response"):
            return {"error": raw.get("error") or "校审模型调用失败"}
        text = raw.get("response", raw.get("content", "")) if isinstance(raw, dict) else str(raw)
        data = _extract_json_object(text)
        if not data:
            return {"error": "无法解析审核结果", "raw_response": (text or "")[:300]}
        return {
            "score": data.get("score"),
            "issues": data.get("issues") or [],
            "summary": data.get("summary", ""),
        }
    except Exception as e:
        return {"error": str(e)}


async def _summarize_and_commit(project_id: str, project_dir: str, clean_text: str,
                                chapter: int, volume: int, title: str,
                                effective_words: int, agent) -> Dict[str, Any]:
    """生成章节摘要并写入真相文件；失败只返回 error，不影响已落盘正文。"""
    try:
        # 摘要在与评分并发时容易撞上模型限流/推理耗尽，失败重试一次（串行、无并发压力）
        summary_data = {}
        for attempt in range(2):
            summary_data = await agent.generate_chapter_summary(
                content=clean_text,
                chapter=chapter,
                volume=volume,
                word_count=effective_words,
            )
            if not summary_data.get("error"):
                break
            if attempt == 0:
                await asyncio.sleep(1.5)
        if summary_data.get("error"):
            return {"saved": False, "error": summary_data["error"],
                    "raw_head": summary_data.get("raw_head", "")}
        from src.core.tracking_manager import ChapterSummary
        truth_manager = get_truth_manager(project_id)
        summary = ChapterSummary(
            chapter=chapter,
            volume=volume,
            # 标题权威来源是落盘正文首行（读者/章节列表看到的都是它）。
            # 摘要模型会自拟一个标题（第 22 章「夜火残符」/第 24 章「第一百块碑」），
            # 若优先用它就会出现「摘要标题 ≠ 正文标题」；因此标题非空时以正文标题为准。
            title=(title or "").strip() or (summary_data.get("title") or "").strip() or f"第{chapter}章",
            characters_appeared=summary_data.get("characters_appeared") or [],
            key_events=summary_data.get("key_events") or [],
            state_changes=summary_data.get("state_changes") or [],
            hooks_planted=summary_data.get("hooks_planted") or [],
            hooks_resolved=summary_data.get("hooks_resolved") or [],
            word_count=effective_words,
        )
        truth_manager.add_chapter_summary(summary)
        truth_manager.create_snapshot(chapter, volume)
        truth_manager.update_world_state(current_chapter=chapter, current_volume=volume)
        return {
            "saved": True,
            "title": summary.title,
            "characters_appeared": summary.characters_appeared,
            "key_events": summary.key_events,
            "hooks_planted": summary.hooks_planted,
            "hooks_resolved": summary.hooks_resolved,
        }
    except Exception as e:
        return {"saved": False, "error": str(e)}


@router.post("/projects/{project_id}/chapters/{volume}/{chapter}/auto-chapter")
async def auto_chapter(project_id: str, volume: int, chapter: int,
                       request: AutoChapterRequest,
                       user: dict = Depends(require_auth)):
    """
    F18 一键整章流水线。

    一条链完成：生成正文 → 结构守门（命中自动重试 1 次）→ 语义标记 →
    落盘 + 回读校验 → 评分 → 审校记录快照，并返回分段耗时。
    """
    t_start = time.perf_counter()
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    if volume < 1 or chapter < 1:
        raise HTTPException(status_code=400, detail="volume / chapter 必须为正整数")

    chapters_dir = os.path.join(project_dir, "章节", f"卷{volume}")
    os.makedirs(chapters_dir, exist_ok=True)
    chapter_file = os.path.join(chapters_dir, f"第{chapter:03d}章.md")

    # 防毁稿：已存在且非空时需显式 overwrite
    exists_nonempty = False
    if os.path.exists(chapter_file):
        with open(chapter_file, "r", encoding="utf-8") as f:
            exists_nonempty = bool(f.read().strip())
    if exists_nonempty and not request.overwrite:
        raise HTTPException(status_code=409, detail={
            "message": f"第{chapter:03d}章 已存在且非空，如需覆盖请传 overwrite=true",
            "file": os.path.join("章节", f"卷{volume}", f"第{chapter:03d}章.md"),
        })

    names_file = os.path.join(project_dir, "names.json")
    default_names = {"protagonist": "林渊", "heroine": "苏雨柔"}
    if os.path.exists(names_file):
        with open(names_file, "r", encoding="utf-8") as f:
            default_names = json.load(f)

    project_meta = {}
    meta_file = os.path.join(project_dir, "project.json")
    if os.path.exists(meta_file):
        with open(meta_file, "r", encoding="utf-8") as f:
            project_meta = json.load(f)

    agent = agents.get("笔墨")
    if agent is None:
        raise HTTPException(status_code=503, detail="笔墨 Agent 未就绪")

    # 写前自检：前面有章节被改过、摘要还停在旧正文时，先把记忆补上，
    # 否则这一章会承接"已不存在的剧情"。失败不阻断写作，但要在响应里可见。
    stale_rebuilt = []
    try:
        from src.core.truth_rebuild import rebuild_chapter_summary
        tm = get_truth_manager(project_id)
        for s in tm.list_stale_summaries():
            if s.chapter >= chapter:
                continue
            r = await rebuild_chapter_summary(project_dir, s.volume, s.chapter, agent, tm)
            stale_rebuilt.append({
                "chapter": s.chapter,
                "ok": bool(r.get("ok")),
                "error": r.get("error") if not r.get("ok") else "",
            })
            logger.info("写前重建第%s章摘要：ok=%s", s.chapter, r.get("ok"))
    except Exception as e:
        logger.warning("写前摘要重建失败：%s", e)
        stale_rebuilt.append({"chapter": None, "ok": False, "error": str(e)})

    # 章节卡：项目内持久化的章纲 + 禁写项。优先级低于显式请求参数，但禁写项始终生效。
    card = None
    card_error = None
    card_source = "none"
    try:
        card = load_chapter_card(project_dir, volume, chapter)
    except Exception as e:
        card_error = f"{type(e).__name__}: {e}"
        logger.warning("读取章节卡失败 ch=%s：%s", chapter, e)

    known_names = set(load_known_names(project_dir))
    for v in (default_names or {}).values():
        if isinstance(v, str) and v:
            known_names.add(v)
    if card:
        for b in card.get("beats") or []:
            known_names.update(b.get("who") or [])

    # 篇幅：请求显式给了就用请求的，否则用卡里的 target_words，再退回 1200。
    # 上一轮 028 卡渲染成 2500-4000、实际却只写了 1701 字，根因就是这里恒用请求默认值。
    effective_min = int(request.min_words or 0)
    if not effective_min and card:
        effective_min = int(card.get("target_words") or 0)
    if not effective_min:
        effective_min = 1200

    outline = (request.outline or "").strip()
    if outline:
        card_source = "request"
        if card:
            block = forbidden_block(card)
            if block:
                outline += "\n\n" + block
    elif card:
        outline = compose_card_outline(card, effective_min)
        card_source = "card"
    else:
        outline = (
            f"请撰写第{volume}卷第{chapter}章完整正文，承接前文情节自然推进，"
            f"本章需有明确冲突与结尾钩子，约 {effective_min}-{int(effective_min * 1.6)} 字。"
        )
    if request.instruction:
        outline += f"\n\n补充要求：{request.instruction}"

    # 结尾落点交给笔墨 Agent 渲染成独立硬指标段：
    # 实测只塞进 outline 时模型当参考，写到落点后继续铺（出塔/黄昏/誓言），1263 字即收尾。
    ending_at = (request.ending_at or "").strip()
    if not ending_at and card:
        ending_at = (card.get("ending_at") or "").strip()


    BLOCKING_TYPES = {
        "json_residue", "json_braces", "english_line", "reasoning_line",
        "markdown_residue", "placeholder_end", "empty",
    }
    # 上下文由调用方注入：笔墨 Agent 的 memory 检索是平台级单例，读不到本项目文件，
    # 只有 outline 时模型会自造场面（实测第 25 章写出与丹心塔无关的"宗门广场丹比"）。
    # 请求里显式给了 character_info/world_info 时以请求为准，其余取项目真实数据。
    ctx = build_writing_context(project_dir, volume, chapter)
    base_payload = {
        "project_name": project_meta.get("name", "未命名"),
        "volume": volume,
        "chapter": chapter,
        "style": project_meta.get("style", "热血爽文"),
        "genre": project_meta.get("genre", "玄幻"),
        "protagonist_name": default_names.get("protagonist", "林渊"),
        "heroine_name": default_names.get("heroine", "苏雨柔"),
        "character_info": request.character_info or ctx["character_info"],
        "world_info": request.world_info or ctx["world_info"],
        "previous_summary": ctx["previous_summary"],
        "foreshadows": ctx["foreshadows"],
        "min_words": effective_min,
        "ending_at": ending_at,
        "skip_missing_check": True,
    }

    t_gen = time.perf_counter()
    clean_text = ""
    issues: List[dict] = []
    blocking: List[dict] = []
    attempts_used = 0
    result = None
    title = ""
    card_issues: List[dict] = []
    for attempt in range(2):
        payload = dict(base_payload, outline=outline)
        if attempt == 1:
            payload["outline"] = outline + (
                "\n\n【格式重试】上一次输出未通过格式检查，请严格只输出纯正文，"
                "禁止 JSON 结构、标题、解释、整行英文。需修正：\n"
                + "\n".join(f"- {i['detail']}" for i in blocking)
            )
        try:
            result = await agent.process(payload)
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"AI 服务调用失败: {e}")
        if not result.success:
            # 502 必须能说明为什么失败：把自检 issues 透出来，否则只剩"已尝试3次"
            review_issues = (result.metadata or {}).get("issues") or []
            detail = result.error or "AI 生成失败"
            if review_issues:
                detail += "｜" + "；".join(str(i) for i in review_issues[:5])
            raise HTTPException(status_code=502, detail=detail)
        attempts_used = attempt + 1
        clean_text = clean_model_output(result.content)
        title = ((result.metadata or {}).get("title") or "").strip()
        issues = check_structural_issues(clean_text)
        # 字数下限只标记不重试：bimo 自检按原始字符数、这里按有效字（番茄口径），
        # 实测三稿都偏短（1240/1719/1718 字符），重试只会把能落盘的稿子拖成 502。
        _min = int(effective_min or 0)
        _wc = count_effective_chars(clean_text)
        if _min > 0 and _wc < _min:
            issues.append({
                "type": "below_min_words",
                "detail": f"有效字数 {_wc}，低于下限 {_min}",
                "context": "",
            })
        blocking = [i for i in issues if i["type"] in BLOCKING_TYPES]
        # 章节卡硬校验：禁写词 + 未登记角色名。命中即废稿，不让它覆盖已有正文。
        card_hits: List[dict] = []
        if card:
            card_hits += check_forbidden_words(clean_text, card)
            if (card.get("forbidden") or {}).get("new_characters") is False:
                card_hits += check_unknown_named_titles(clean_text, known_names)
        if card_hits:
            card_issues.extend(card_hits)
            blocking = blocking + card_hits
        if not blocking:
            break
    gen_ms = int((time.perf_counter() - t_gen) * 1000)

    # 语义层：只标记不改写
    rel_map = load_relationships(project_dir)
    legal_names = {v for v in (default_names or {}).values() if isinstance(v, str)}
    for speaker, spec in (rel_map or {}).items():
        legal_names.add(speaker)
        for target in ((spec or {}).get("relations") or {}):
            legal_names.add(target)
    semantic_issues = check_semantic_issues(clean_text, rel_map) + check_name_drift(
        clean_text, collect_foreign_names(project_manager.projects_root, project_id, legal_names),
    )

    effective_words = count_effective_chars(clean_text)
    raw_chars = len(clean_text)

    # R9：结尾落点检查。用回落后的 ending_at（卡里的落点也要查），
    # 上一版只查 request.ending_at，卡里写了落点却从不校验，等于没约束。
    ending_check = _check_ending(clean_text, ending_at) if ending_at else None
    # 规则判过之后再用一次 LLM 语义判定：词表抓不到"纯描写但仍是另一个画面"。
    # 只在规则命中时调用，省一次开销；判定失败退回规则结果，不影响主流程。
    if ending_check is not None and ending_check.get("hit"):
        await _run_ending_semantic(agent, ending_check, clean_text, ending_at)
    # 保底：模型没复核成功、或语义存疑，都转人工复核并落一条通知
    if ending_check is not None and ending_check.get("manual_review_required"):
        _notify_manual_review(project_id, volume, chapter, ending_check)


    # 审校记录：阻断与成功都留痕（与落盘目标同源）
    # 例外：演练（save=False）且未阻断时不留档——目标章节可能尚不存在，
    # 留档会让 /assist-records 列出指向空章节的记录（本轮 dry_run 连跑 4 次即累积 4 条）。
    record_dir = os.path.join(project_dir, "审校记录", f"卷{volume}")
    record_saved = False
    # 演练（save=False）且未阻断时不留档：目标章节可能尚不存在，留档会让
    # /assist-records 列出指向空章节的记录（本轮 dry_run 连跑 4 次即累积 4 条）。
    if request.save or blocking:
        try:
            os.makedirs(record_dir, exist_ok=True)
            record_file = os.path.join(record_dir, f"第{chapter:03d}章.json")
            records: List[dict] = []
            if os.path.exists(record_file):
                try:
                    with open(record_file, "r", encoding="utf-8") as f:
                        records = json.load(f)
                except Exception:
                    records = []
            records.append({
                "time": datetime.now().isoformat(),
                "mode": "auto_chapter",
                "instruction": (request.instruction or "")[:300],
                "outline": outline[:300],
                "target_chapter": chapter,
                "target_file": chapter_file,
                "attempts": attempts_used,
                "result": result.content,
                "clean_result": clean_text,
                "raw_word_count": len(result.content),
                "effective_word_count": effective_words,
                "structural_issues": blocking,
                "structural_warnings": [
                    i for i in issues if i["type"] not in BLOCKING_TYPES
                ],
                "semantic_issues": semantic_issues,
                "ending_check": ending_check,
                "title": title,
            })
            with open(record_file, "w", encoding="utf-8") as f:
                json.dump(records, f, ensure_ascii=False, indent=2)
            record_saved = True
        except Exception:
            pass

    if blocking:
        raise HTTPException(status_code=422, detail={
            "message": "AI 输出未通过结构质量检查（已自动重试 1 次），未写入章节；原始结果已保存到审校记录",
            "issues": blocking,
            "record": os.path.join("审校记录", f"卷{volume}", f"第{chapter:03d}章.json") if record_saved else None,
            "attempts": attempts_used,
            "card_issues": card_issues,
        })

    # 落盘（或仅返回）
    saved_to_chapter = None
    new_sha = None
    chapter_save_error = None
    if request.save:
        try:
            old_content = None
            if os.path.exists(chapter_file):
                with open(chapter_file, "r", encoding="utf-8") as f:
                    old_content = f.read()
                # overwrite=False 的拦截在上游（第 2969 行 409），能走到这里说明是覆盖：
                # 覆盖前留存旧版快照，否则重写即丢历史
                try:
                    vdir = os.path.join(project_dir, "版本记录", f"卷{volume}", f"第{chapter:03d}章")
                    os.makedirs(vdir, exist_ok=True)
                    vpath = os.path.join(vdir, f"v_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md")
                    with open(vpath, "w", encoding="utf-8") as f:
                        f.write(old_content)
                except Exception as e:
                    logger.warning("覆盖前版本快照失败：%s", e)
            # 章节卡里作者填的章名是权威：卡写「第一张炉单」，正文首行就该是它。
            # 原先只用模型自拟的 metadata.title，导致卡与正文标题长期不一致（第028章即如此）。
            card_title = (card.get("title") or "").strip() if card else ""
            head_title = card_title or title
            head = f"# 第{chapter:03d}章 {head_title}".rstrip() if head_title else f"# 第{chapter:03d}章"
            if card_title and title and card_title != title:
                logger.info("章节卡标题与模型标题不一致，采用卡：%s / %s（第%s章）", card_title, title, chapter)
            combined = f"{head}\n\n{clean_text}\n"
            with open(chapter_file, "w", encoding="utf-8") as f:
                f.write(combined)
            with open(chapter_file, "r", encoding="utf-8") as f:
                written = f.read()
            if written != combined:
                if old_content is not None:
                    with open(chapter_file, "w", encoding="utf-8") as f:
                        f.write(old_content)
                else:
                    os.remove(chapter_file)
                raise RuntimeError("写后回读内容不一致，已回滚")
            new_sha = hashlib.sha256(written.encode("utf-8")).hexdigest()
            saved_to_chapter = os.path.join("章节", f"卷{volume}", f"第{chapter:03d}章.md")
            _bump_project_words(project_dir, project_id, effective_words)
            from src.utils.creation_log import append_creation_log
            append_creation_log(project_dir, volume=volume, chapter=chapter, title=title,
                                words=effective_words, mode="auto_chapter", source="writing")
        except Exception as e:
            chapter_save_error = str(e)
            saved_to_chapter = None
            new_sha = None

    # 评分与摘要：都只依赖成稿，并行执行；各自失败互不影响已落盘正文
    score_data: Dict[str, Any] = {}
    summary_result: Dict[str, Any] = {"saved": False, "skipped": True}
    post_ms = 0
    do_summary = bool(request.summarize and request.save and saved_to_chapter)
    if request.score or do_summary:
        t_post = time.perf_counter()
        if request.score and do_summary:
            score_data, summary_result = await asyncio.gather(
                _score_chapter(project_id, project_dir, clean_text),
                _summarize_and_commit(project_id, project_dir, clean_text,
                                      chapter, volume, title, effective_words, agent),
            )
        elif request.score:
            score_data = await _score_chapter(project_id, project_dir, clean_text)
        else:
            summary_result = await _summarize_and_commit(
                project_id, project_dir, clean_text,
                chapter, volume, title, effective_words, agent,
            )
        post_ms = int((time.perf_counter() - t_post) * 1000)

    # 标题回填：模型没按 JSON 信封返回时 metadata.title 为空，落盘首行只剩「# 第NNN章」。
    # 摘要刚生成过、手里有真实标题，这里补回标题行，避免章节列表/导出全靠"无标题"。
    if saved_to_chapter and not title:
        _sum_title = (summary_result.get("title") or "").strip()
        if _sum_title:
            try:
                with open(chapter_file, "r", encoding="utf-8") as f:
                    cur = f.read()
                first = cur.splitlines()[0] if cur else ""
                if first.strip() == f"# 第{chapter:03d}章":
                    fixed = f"# 第{chapter:03d}章 {_sum_title}\n" + cur[len(first):]
                    with open(chapter_file, "w", encoding="utf-8") as f:
                        f.write(fixed)
                    with open(chapter_file, "r", encoding="utf-8") as f:
                        if not f.read().startswith(f"# 第{chapter:03d}章 {_sum_title}"):
                            raise RuntimeError("回读校验失败")
                    title = _sum_title
                    logger.info("第%s章标题回填：%s", chapter, _sum_title)
            except Exception as e:
                logger.warning("章节标题回填失败：%s", e)

    total_ms = int((time.perf_counter() - t_start) * 1000)
    return {
        "success": chapter_save_error is None,
        "text": clean_text,
        "content": clean_text,   # 兼容 write_chapter 的字段名（两者同义，未来统一为 content）
        "title": title,
        "word_count": effective_words,
        "raw_chars": raw_chars,
        "saved": saved_to_chapter is not None,
        "saved_to_chapter": saved_to_chapter,
        "new_sha": new_sha,
        "attempts": attempts_used,
        "summary_saved": bool(summary_result.get("saved")),
        "summary": ({"title": summary_result.get("title"),
                     "key_events": summary_result.get("key_events"),
                     "hooks_planted": summary_result.get("hooks_planted"),
                     "hooks_resolved": summary_result.get("hooks_resolved")}
                    if summary_result.get("saved") else None),
        "truth_error": summary_result.get("error"),
        # needs_review 为 True 时必须能看出为什么：落点检查的判据与结论都回给调用方，
        # 否则前端只显示「需人工复核」而没有任何可核对的依据。
        "ending_check": ({
            "declared": ending_check.get("declared"),
            "hit": ending_check.get("hit"),
            "ratio": ending_check.get("ratio"),
            "tail_ok": ending_check.get("tail_ok"),
            "residual_chars": ending_check.get("residual_chars"),
            "exit_words": ending_check.get("exit_words"),
            "switch_words": ending_check.get("switch_words"),
            "reason": ending_check.get("reason"),
            "semantic": ending_check.get("semantic"),
            "manual_review_required": ending_check.get("manual_review_required"),
            "semantic_note": ending_check.get("semantic_note"),
            "suggested_cut": ending_check.get("suggested_cut"),
            "tail": ending_check.get("tail"),
        } if ending_check else None),
        "quality_warnings": [
            i for i in issues
            if i["type"] in ("double_punct", "duplicate_word", "missing_predicate", "below_min_words")
        ] + semantic_issues,
        "needs_review": (bool(semantic_issues) or bool(score_data.get("issues"))
                         or any(not x["ok"] for x in stale_rebuilt)
                         or (ending_check is not None and ending_check.get("hit") is False)
                         or (ending_check is not None and bool(ending_check.get("manual_review_required")))),
        "stale_rebuilt": stale_rebuilt,
        "chapter_card": ({
            "source": card_source,
            "path": (os.path.join("章节卡", f"卷{volume}", f"第{chapter:03d}章.json")
                     if card else None),
            "forbidden_words": (card.get("forbidden") or {}).get("words") or [],
            "continuity_refs": card.get("continuity_refs") or [],
            "error": card_error,
        } if (card or card_error) else None),
        "card_issues": card_issues,
        "ending_check": ending_check,
        "score": score_data.get("score"),
        "score_issues": score_data.get("issues", []),
        "score_summary": score_data.get("summary", ""),
        "score_error": score_data.get("error"),
        "record_saved": record_saved,
        "chapter_save_error": chapter_save_error,
        "timings_ms": {
            "generate": gen_ms,
            "score": post_ms if request.score else 0,
            "summary": post_ms if do_summary else 0,
            "post": post_ms,
            "total": total_ms,
        },
    }


@router.get("/projects/{project_id}/chapters/{volume}/{chapter}/assist-records")
async def chapter_assist_records(project_id: str, volume: int, chapter: int,
                                 target_chapter: Optional[int] = None,
                                 user: dict = Depends(require_auth)):
    """
    读取章节审校记录。

    F14 记录按「正文落盘目标」存放，故这里按 target_chapter 反查：
    默认查本章被写入的审校记录，可用 target_chapter 指定其他章节。
    """
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")

    want = target_chapter if target_chapter is not None else chapter
    record_dir = os.path.join(project_dir, "审校记录", f"卷{volume}")
    main_file = os.path.join(record_dir, f"第{chapter:03d}章.json")
    records: List[dict] = []

    def _load(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, list) else []
        except Exception:
            return []

    if os.path.exists(main_file):
        for r in _load(main_file):
            # 旧格式无 target_chapter：视为属于本文件对应的章节
            if r.get("target_chapter", chapter) == want:
                records.append(r)

    if os.path.isdir(record_dir):
        for fn in os.listdir(record_dir):
            if not fn.endswith(".json"):
                continue
            path = os.path.join(record_dir, fn)
            if os.path.abspath(path) == os.path.abspath(main_file):
                continue
            for r in _load(path):
                if r.get("target_chapter") == want:
                    records.append(r)

    records.sort(key=lambda r: r.get("time", ""))
    return {"success": True, "records": records, "target_chapter": want}
