# -*- coding: utf-8 -*-
"""
写作路由（从 main.py 按域拆分生成，勿手改头部）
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

router = APIRouter(tags=["写作"])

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
    default_names = {"protagonist": "萧远行", "heroine": "苏晚晴"}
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
            
            word_count = len(content)
            total_words += word_count
            
            # 提取标题（改进的逻辑 - 更准确地识别真正标题）
            title = ""
            title_found = False
            
            # 辅助函数：检查标题是否有效（不只是章节号）
            def is_valid_title(t):
                if not t or t == "无标题":
                    return False
                # 纯章节号无效（支持中文数字，如"第一章"）
                if re.match(r'^第[0-9一二三四五六七八九十百千零]+章$', t):
                    return False
                # 只有卷和章节号也无效
                if re.match(r'^第[0-9一二三四五六七八九十百千零]+卷\s*第[0-9一二三四五六七八九十百千零]+章$', t):
                    return False
                # 去掉前缀后还有内容才算有效
                clean = re.sub(r'^第[0-9一二三四五六七八九十百千零]+卷[\s]*', '', t)
                clean = re.sub(r'^第[0-9一二三四五六七八九十百千零]+章[：:\s]*', '', clean).strip()
                return len(clean) > 0
            
            # 辅助函数：清理标题前缀
            def clean_title_prefix(t):
                # 去除"第X卷"前缀（支持中文数字）
                t = re.sub(r'^第[0-9一二三四五六七八九十百千零]+卷[\s]*', '', t)
                # 去除"第X章"前缀（可能带冒号，支持中文数字）
                t = re.sub(r'^第[0-9一二三四五六七八九十百千零]+章[：:\s]*', '', t).strip()
                return t
            
            # 优先级1：查找粗体标题格式（**第X卷 第X章：标题** 或 **第X章：标题**）
            # 这是最可靠的标题格式
            bold_title_match = re.search(r'\*\*第\d+卷\s*第\d+章[：:]\s*([^*]+)\*\*', content)
            if bold_title_match:
                title = bold_title_match.group(1).strip()
                title_found = True
            
            if not title_found:
                simple_bold_match = re.search(r'\*\*第\d+章[：:]\s*([^*]+)\*\*', content)
                if simple_bold_match:
                    title = simple_bold_match.group(1).strip()
                    title_found = True
            
            # 优先级2：查找 ## 正文 后面的有效 # 标题行
            if not title_found:
                正文_matches = list(re.finditer(r'##\s*正文\s*\n', content))
                for 正文_match in 正文_matches:
                    after_正文 = content[正文_match.end():]
                    # 跳过可能存在的元数据区域
                    if after_正文.startswith('---'):
                        meta_end = re.search(r'^---\s*\n', after_正文[4:], re.MULTILINE)
                        if meta_end:
                            after_正文 = after_正文[4 + meta_end.end():]
                    
                    # 查找所有 # 标题，找到第一个有效的
                    for header_match in re.finditer(r'^#{1,6}\s+(.+)$', after_正文, re.MULTILINE):
                        potential_title = header_match.group(1).strip()
                        if is_valid_title(potential_title):
                            title = clean_title_prefix(potential_title)
                            title_found = True
                            break
                    
                    if title_found:
                        break
            
            # 优先级3：查找文件中任意位置的有效 # 标题（跳过开头的元数据）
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
            
            # 判断是否为无标题
            is_missing_title = not title_found or not is_valid_title(title)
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
                
                # 计算字数
                word_count = len(content)
                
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
    
    # 提取标题（与列表API保持一致的逻辑）
    import re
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
        "word_count": len(content),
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
    default_names = {"protagonist": "萧远行", "heroine": "苏晚晴"}
    if os.path.exists(names_file):
        with open(names_file, "r", encoding="utf-8") as f:
            default_names = json.load(f)
    
    # 调用笔墨进行修改
    agent = agents.get("笔墨")
    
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
5. 保持字数不少于2000字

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
**字数**：{len(result.content)}字  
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
            "word_count": len(result.content),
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
    default_names = {"protagonist": "萧远行", "heroine": "苏晚晴"}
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
        
        # 移除开头的 # 标题行（如 "# 第1卷 第1章：xxx" 或 "# 第1章"）
        clean_content = re.sub(r'^#\s*第\d+卷[\s]*第\d+章[：:][^\n]*\n*', '', clean_content)
        clean_content = re.sub(r'^#\s*第\d+章[：:]?[^\n]*\n*', '', clean_content)
        clean_content = re.sub(r'^#\s*[^\n]*\n*', '', clean_content, count=1)
        
        # 移除可能存在的 ## 正文 标记
        clean_content = re.sub(r'^##\s*正文\s*\n*', '', clean_content)
        
        # 清理开头多余的空行
        clean_content = clean_content.lstrip('\n')
        
        # 提取或生成章节标题
        chapter_title = result.metadata.get("title", "") if result.metadata else ""
        if not chapter_title:
            # 尝试从原始内容中提取标题
            title_match = re.search(r'第\d+卷[\s]*第\d+章[：:]\s*([^\n*]+)', result.content)
            if title_match:
                chapter_title = title_match.group(1).strip()
        
        # 添加元信息（统一格式）
        content_with_meta = f"""# 第{chapter.chapter:03d}章

---

**卷名**：第{chapter.volume}卷  
**章节**：第{chapter.chapter}章  
**标题**：{chapter_title or '待定'}  
**字数**：{len(clean_content)}字  
**创作日期**：{datetime.now().strftime('%Y-%m-%d')}  
**状态**：待审核

---

## 正文

# {chapter_title if chapter_title else f'第{chapter.chapter}章'}

{clean_content}

---

*本章由 **笔墨** 撰写*

*创作团队：世建、情策、人设、笔墨、校审、科渊、史料*

*生成时间：{datetime.now().isoformat()}*

---

© 2026 OpenNovel v1.0 | Powered by iFlow
"""
        
        filename = f"第{chapter.chapter:03d}章.md"
        with open(os.path.join(chapters_dir, filename), "w", encoding="utf-8") as f:
            f.write(content_with_meta)
        
        # 更新字数统计
        project_manager.current_project.current_words += len(result.content)
        project_manager._save_project()
        
        # ========== 生成章节摘要并更新真相文件 ==========
        try:
            # 生成摘要
            summary_data = await agent.generate_chapter_summary(
                content=result.content,
                chapter=chapter.chapter,
                volume=chapter.volume,
                word_count=len(result.content)
            )
            
            # 保存到真相文件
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
                word_count=len(result.content)
            )
            truth_manager.add_chapter_summary(summary)
            
            # 创建状态快照
            truth_manager.create_snapshot(chapter.chapter, chapter.volume)
            
            # 更新世界状态
            truth_manager.update_world_state(
                current_chapter=chapter.chapter,
                current_volume=chapter.volume
            )
            
        except Exception as e:
            # 摘要生成失败不影响主流程
            print(f"生成章节摘要失败: {e}")
    
    return {
        "success": result.success,
        "content": result.content if result.success else None,
        "word_count": len(result.content) if result.success else 0,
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
    default_names = {"protagonist": "萧远行", "heroine": "苏晚晴"}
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
**字数**：{len(result.content)}字  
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
                total_words += len(result.content)
                
                # 更新字数统计
                project_manager.current_project.current_words += len(result.content)
                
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
    default_names = {"protagonist": "萧远行", "heroine": "苏晚晴"}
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
**字数**：{len(result.content)}字  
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
                total_words += len(result.content)
                
                # 更新字数统计
                project_manager.current_project.current_words += len(result.content)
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
        return {"success": True, "unchanged": True, "word_count": len(content), "message": "内容无变化"}

    # 创建版本备份
    version_dir = os.path.join(project_dir, "版本记录", f"卷{volume}", f"第{chapter:03d}章")
    os.makedirs(version_dir, exist_ok=True)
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

    return {
        "success": True,
        "volume": volume,
        "chapter": chapter,
        "word_count": len(content),
        "version": os.path.basename(version_file),
        "message": "章节已保存",
    }


class ChapterAssistRequest(BaseModel):
    """写作辅助：续写 / 润色"""
    mode: str = "continue"  # continue | polish
    target_text: Optional[str] = ""  # polish: 待润色段落（必填）
    anchor: Optional[str] = ""       # continue: 续写锚点段落（空 = 文末续写）
    instruction: Optional[str] = ""  # 可选补充指令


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
    default_names = {"protagonist": "萧远行", "heroine": "苏晚晴"}
    if os.path.exists(names_file):
        with open(names_file, "r", encoding="utf-8") as f:
            default_names = json.load(f)

    agent = agents.get("笔墨")
    if agent is None:
        raise HTTPException(status_code=503, detail="笔墨 Agent 未就绪")

    instruction = (request.instruction or "").strip()
    mode = request.mode if request.mode in ("continue", "polish") else "continue"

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

    try:
        result = await agent.process({
            "project_name": project_manager.current_project.name if project_manager.current_project else "未命名",
            "volume": volume,
            "chapter": chapter,
            "outline": prompt,
            "style": project_manager.current_project.style if project_manager.current_project else "硬核科幻",
            "protagonist_name": default_names.get("protagonist", "萧远行"),
            "heroine_name": default_names.get("heroine", "苏晚晴"),
            "skip_missing_check": True,
        })
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"AI 服务调用失败: {e}")

    if not result.success:
        raise HTTPException(status_code=502, detail=result.error or "AI 生成失败")

    # 落盘审校记录：润色 / 续写产出持久化（含原文片段，可追溯）
    record_dir = os.path.join(project_dir, "审校记录", f"卷{volume}")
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
            "mode": mode,
            "target": ((request.target_text or "")[:200] if mode == "polish" else (request.anchor or "")[:200]),
            "result": result.content,
            "word_count": len(result.content),
        })
        with open(record_file, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2)
        saved = True
        saved_to = os.path.join("审校记录", f"卷{volume}", f"第{chapter:03d}章.json")
    except Exception:
        saved, saved_to = False, ""

    return {
        "success": True,
        "mode": mode,
        "text": result.content,
        "word_count": len(result.content),
        "saved": saved,
        "saved_to": saved_to,
    }


@router.get("/projects/{project_id}/chapters/{volume}/{chapter}/assist-records")
async def chapter_assist_records(project_id: str, volume: int, chapter: int,
                                 user: dict = Depends(require_auth)):
    """读取章节审校记录（润色 / 续写历史，含时间与原文片段）。"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    record_file = os.path.join(project_dir, "审校记录", f"卷{volume}", f"第{chapter:03d}章.json")
    if not os.path.exists(record_file):
        return {"success": True, "records": []}
    try:
        with open(record_file, "r", encoding="utf-8") as f:
            records = json.load(f)
    except Exception:
        records = []
    return {"success": True, "records": records}
