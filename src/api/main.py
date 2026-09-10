# -*- coding: utf-8 -*-
"""
OpenNovel API - AI小说家后端服务

提供完整的小说创作工作流API
"""
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
import sys
import os
import json
import re
from datetime import datetime
import asyncio
import logging
from collections import OrderedDict

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 加载项目根目录下的 .env（API Key、代理等环境变量），需在任何配置读取之前执行
try:
    from dotenv import load_dotenv
    _project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    load_dotenv(os.path.join(_project_root, ".env"))
except ImportError:
    pass

from src.core import (
    ProjectManager, ModelManager, WorkflowEngine, 
    Phase, PhaseResult, CreationMode, ProjectStatus, MemoryManager,
    MediaGenerator, MediaError
)
from src.core.auth import (
    UserRegister, UserLogin, User,
    register_user, login_user, get_user_by_token, add_project_to_user
)
from src.agents import (
    ShijianAgent, QingceAgent, RensheAgent, BimoAgent,
    JiaoshenAgent, KeyuanAgent, ShiliaoAgent
)
from fastapi import Header, Depends, Request
from starlette.middleware.base import BaseHTTPMiddleware
import re
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from src.core.rate_limiter import limiter, rate_limit_exceeded_handler

# ============== 安全中间件 ==============

# 不需要认证的路径
PUBLIC_PATHS = {
    "/", "/health",
    "/auth/register", "/auth/login", "/auth/me",
    "/models/config",
    "/docs", "/openapi.json", "/redoc",
}

async def _is_public_path(path: str) -> bool:
    """检查路径是否为公开路径"""
    if path in PUBLIC_PATHS:
        return True
    # 匹配静态资源
    if path.startswith("/static/") or path.startswith("/favicon"):
        return True
    return False

class AuthMiddleware(BaseHTTPMiddleware):
    """认证中间件 — 自动保护所有非公开端点"""
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        
        # 公开路径跳过认证
        if await _is_public_path(path):
            return await call_next(request)
        
        # 验证 token
        authorization = request.headers.get("authorization")
        if not authorization:
            from fastapi.responses import JSONResponse
            return JSONResponse(status_code=401, content={"detail": "未提供认证信息"})
        
        token = authorization.replace("Bearer ", "") if authorization.startswith("Bearer ") else authorization
        user = get_user_by_token(token)
        
        if not user:
            from fastapi.responses import JSONResponse
            return JSONResponse(status_code=401, content={"detail": "无效的认证信息"})
        
        # 将用户信息注入 request state
        request.state.user = user
        return await call_next(request)

def _validate_project_id(project_id: str) -> str:
    """
    验证并清理项目ID，防止路径遍历攻击
    
    只允许字母、数字、连字符和下划线，长度1-64
    """
    if not project_id:
        raise HTTPException(status_code=400, detail="项目ID不能为空")
    if not re.match(r'^[a-zA-Z0-9_-]{1,64}$', project_id):
        raise HTTPException(status_code=400, detail="项目ID格式无效：只允许字母、数字、连字符和下划线，长度1-64")
    return project_id

# 保留 require_auth 作为可选的 FastAPI 依赖（兼容已有端点）
async def require_auth(request: Request) -> dict:
    """验证用户认证token，返回用户信息字典（FastAPI 依赖）"""
    user = getattr(request.state, 'user', None)
    if not user:
        raise HTTPException(status_code=401, detail="无效的认证信息")
    if hasattr(user, 'model_dump'):
        return user.model_dump()
    if isinstance(user, dict):
        return user
    return {"id": getattr(user, 'id', ''), "username": getattr(user, 'username', '')}

app = FastAPI(
    title="OpenNovel API",
    description="AI小说家 - 多Agent协同创作系统",
    version="1.0.0"
)

# 添加限流器状态
app.state.limiter = limiter

# 添加限流异常处理器
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

# 添加认证中间件（在 CORS 之前）
app.add_middleware(AuthMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:3001", "http://127.0.0.1:3001"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# 全局实例
project_manager = ProjectManager(projects_root="./projects")
model_manager = ModelManager(config_path="config/agent-config.json")
# Agnes 媒体生成（图像 / 视频），从 AGNES_API_KEY 读取凭证
media_generator = MediaGenerator()
workflow_engine: Optional[WorkflowEngine] = None
agents: Dict[str, Any] = {}
MAX_MEMORY_MANAGERS = 50  # 最多缓存50个项目
memory_managers: OrderedDict[str, MemoryManager] = OrderedDict()  # LRU缓存

def init_agents():
    """初始化所有Agent"""
    global agents, workflow_engine
    agents = {
        "世建": ShijianAgent(model_manager=model_manager),
        "情策": QingceAgent(model_manager=model_manager),
        "人设": RensheAgent(model_manager=model_manager),
        "笔墨": BimoAgent(model_manager=model_manager),
        "校审": JiaoshenAgent(model_manager=model_manager),
        "科渊": KeyuanAgent(model_manager=model_manager),
        "史料": ShiliaoAgent(model_manager=model_manager),
    }
    workflow_engine = WorkflowEngine(agents, project_manager)

def get_memory_manager(project_id: str) -> MemoryManager:
    """获取或创建项目的记忆管理器 (LRU淘汰)"""
    if project_id in memory_managers:
        memory_managers.move_to_end(project_id)
        return memory_managers[project_id]

    project_dir = os.path.join(project_manager.projects_root, project_id)
    memory_managers[project_id] = MemoryManager(project_dir)

    # LRU 淘汰 - 超过上限时移除最旧的
    if len(memory_managers) > MAX_MEMORY_MANAGERS:
        memory_managers.popitem(last=False)

    for agent in agents.values():
        agent.set_memory_manager(memory_managers[project_id])
    return memory_managers[project_id]

init_agents()

# ============== 请求模型 ==============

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

class BookNameConfirm(BaseModel):
    """书名确认请求"""
    project_id: str
    book_name: str
    platform_names: Optional[Dict[str, str]] = None

class BookNameCheck(BaseModel):
    """书名检查请求"""
    book_name: str

class NamesConfirm(BaseModel):
    """主角名字确认请求"""
    project_id: str
    protagonist_name: str = "萧远行"
    heroine_name: str = "苏晚晴"
    save_as_preference: bool = False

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

class PhaseConfirm(BaseModel):
    """阶段确认请求"""
    project_id: str
    phase: str
    confirmed: bool = True
    feedback: Optional[str] = ""

class ReviewInput(BaseModel):
    """审核输入"""
    project_id: Optional[str] = None  # 可选，URL路径中已包含
    volume: int
    chapter: int
    review_type: str  # character, plot, worldview, text

# ============== 基础API ==============

@app.get("/")
async def root():
    """API根路径"""
    return {
        "message": "OpenNovel API v1.0", 
        "status": "running",
        "agents": list(agents.keys())
    }

# ============== 用户认证API ==============

@app.post("/auth/register")
async def register(request: UserRegister):
    """用户注册"""
    result = register_user(request.username, request.password, request.email)
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["error"])
    return result

@app.post("/auth/login")
async def login(request: UserLogin):
    """用户登录"""
    result = login_user(request.username, request.password)
    if not result["success"]:
        raise HTTPException(status_code=401, detail=result["error"])
    return result

@app.get("/auth/me")
async def get_current_user(authorization: Optional[str] = Header(None)):
    """获取当前登录用户"""
    if not authorization:
        raise HTTPException(status_code=401, detail="未提供认证信息")
    
    token = authorization.replace("Bearer ", "") if authorization.startswith("Bearer ") else authorization
    user = get_user_by_token(token)
    
    if not user:
        raise HTTPException(status_code=401, detail="无效的认证信息")
    
    return {"success": True, "user": user.model_dump()}

@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy", "agents_loaded": len(agents)}


# ============== 模型配置API ==============

class ModelConfigRequest(BaseModel):
    """模型配置请求"""
    role_model_mapping: Optional[Dict[str, str]] = None

@app.get("/models/config")
async def get_model_config():
    """获取当前模型配置"""
    return {
        "success": True,
        "role_model_mapping": model_manager.role_model_map,
        "available_models": model_manager.get_available_models()
    }

@app.post("/models/config")
async def update_model_config(request: ModelConfigRequest):
    """更新模型配置"""
    global model_manager
    
    if request.role_model_mapping:
        # 更新内存中的配置
        model_manager.role_model_map.update(request.role_model_mapping)
        
        # 持久化到配置文件
        try:
            config_path = "config/agent-config.json"
            with open(config_path, "r", encoding="utf-8-sig") as f:
                config = json.load(f)
            
            config["role_model_mapping"] = model_manager.role_model_map
            
            with open(config_path, "w", encoding="utf-8") as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
            
            return {"success": True, "role_model_mapping": model_manager.role_model_map}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    return {"success": True}

# ============== 后台任务 ==============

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

# ============== 项目管理API ==============

@app.post("/projects")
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

@app.get("/projects")
async def list_projects(user: dict = Depends(require_auth)):
    """列出所有项目，包含实际章节字数"""
    projects = project_manager.list_projects()
    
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

@app.get("/projects/{project_id}")
async def get_project(project_id: str, user: dict = Depends(require_auth)):
    """获取项目详情"""
    project_id = _validate_project_id(project_id)
    result = project_manager.load_project(project_id)
    if not result:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"project": result.to_dict()}

@app.get("/projects/{project_id}/resources")
async def get_project_resources(project_id: str, user: dict = Depends(require_auth)):
    """获取项目资源状态"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 检查角色档案
    characters_dir = os.path.join(project_dir, "创作资料", "角色档案")
    has_characters = os.path.exists(characters_dir)
    character_count = 0
    if has_characters:
        character_files = [f for f in os.listdir(characters_dir) if f.endswith('.md')]
        character_count = len(character_files)
    
    # 检查世界观设定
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
    
    # 检查大纲
    outline_dir = os.path.join(project_dir, "大纲")
    has_outline = False
    outline_chapters = 0
    if os.path.exists(outline_dir):
        outline_files = [f for f in os.listdir(outline_dir) if f.endswith('.md')]
        outline_chapters = len(outline_files)
        has_outline = outline_chapters > 0
    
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

@app.get("/projects/{project_id}/characters/list")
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
    
    return {"success": True, "characters": characters}

@app.get("/projects/{project_id}/worldview")
async def get_worldview(project_id: str, user: dict = Depends(require_auth)):
    """获取世界观设定内容"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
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

@app.get("/projects/{project_id}/idea")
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

@app.get("/projects/{project_id}/book-name")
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

@app.get("/projects/{project_id}/materials")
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

@app.delete("/projects/{project_id}")
async def delete_project(project_id: str, user: dict = Depends(require_auth)):
    """删除项目"""
    project_id = _validate_project_id(project_id)
    # 先检查项目是否存在
    result = project_manager.load_project(project_id)
    if not result:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 删除项目
    success = project_manager.delete_project(project_id)
    if success:
        return {"success": True, "message": f"项目 {project_id} 已删除"}
    else:
        raise HTTPException(status_code=500, detail="删除项目失败")


class ChatRequest(BaseModel):
    """对话请求"""
    agent_id: str
    message: str
    project_id: Optional[str] = None


@app.post("/projects/{project_id}/chat")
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


@app.get("/projects/{project_id}/progress")
async def get_progress(project_id: str, user: dict = Depends(require_auth)):
    """获取项目进度"""
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    progress = project_manager.get_progress()
    workflow_progress = workflow_engine.get_progress() if workflow_engine else {}
    return {
        "project_progress": progress,
        "workflow_progress": workflow_progress
    }

# ============== Phase 1: 项目初始化 ==============

class GenerateIdeasRequest(BaseModel):
    """生成灵感请求"""
    count: int = 5
    genre: Optional[str] = None

async def _duckduckgo_search(query: str, num_results: int = 5) -> list:
    """
    使用 DuckDuckGo 进行互联网搜索
    
    免费无需API Key的搜索方案
    """
    import httpx
    import urllib.parse
    
    results = []
    
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            # 使用 DuckDuckGo HTML 搜索
            encoded_query = urllib.parse.quote(query)
            url = f"https://html.duckduckgo.com/html/?q={encoded_query}"
            
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "text/html",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            }
            
            response = await client.get(url, headers=headers, follow_redirects=True)
            
            if response.status_code == 200:
                # 解析HTML提取搜索结果
                import re
                html = response.text
                
                # 提取搜索结果标题和摘要
                # DuckDuckGo HTML 格式
                result_pattern = r'<a[^>]*class="result__a"[^>]*>([^<]+)</a>.*?<a[^>]*class="result__snippet"[^>]*>([^<]*)</a>'
                matches = re.findall(result_pattern, html, re.DOTALL)
                
                for title, snippet in matches[:num_results]:
                    # 清理HTML实体
                    title = re.sub(r'<[^>]+>', '', title).strip()
                    snippet = re.sub(r'<[^>]+>', '', snippet).strip()
                    if title:
                        results.append({
                            "title": title,
                            "snippet": snippet[:200] if snippet else "",
                        })
                        
    except Exception as e:
        logger.warning(f"DuckDuckGo搜索失败 {query}: {e}")
    
    return results


@app.post("/generate-ideas")
async def generate_ideas(request: GenerateIdeasRequest, user: dict = Depends(require_auth)):
    """
    AI生成创作灵感
    
    先搜索互联网热门题材，再基于热点生成创意灵感
    """
    import re
    
    # 热门题材搜索关键词
    search_queries = [
        "2026年网文热门题材趋势",
        "起点中文网热门小说类型排行",
        "番茄小说畅销题材",
    ]
    
    # 收集热门题材信息
    hot_trends = []
    search_context = ""
    
    try:
        # 使用 DuckDuckGo 搜索热门题材
        for query in search_queries:
            try:
                results = await _duckduckgo_search(query, num_results=3)
                if results:
                    for item in results[:3]:
                        title = item.get("title", "")
                        snippet = item.get("snippet", "")
                        search_context += f"{title}\n{snippet}\n\n"
                        hot_trends.append(title)
            except Exception as e:
                logger.warning(f"搜索失败 {query}: {e}")
                continue
    except Exception as e:
        logger.warning(f"热门题材搜索出错: {e}")
    
    # 调用世建Agent生成灵感，带上搜索到的热门趋势作为上下文
    shijian = agents.get("世建")
    if not shijian:
        raise HTTPException(status_code=500, detail="Agent not available")
    
    # 构建任务，包含热门趋势信息
    task_data = {
        "task": "generate_ideas",
        "count": request.count,
        "genre": request.genre,
    }
    
    if search_context:
        task_data["market_trends"] = search_context
        task_data["hot_keywords"] = hot_trends[:10]
    
    result = await shijian.process(task_data)
    
    if result.success:
        # 解析生成的灵感
        ideas = []
        lines = result.content.split('\n')
        for line in lines:
            line = line.strip()
            if line and len(line) > 10:
                # 移除编号前缀
                cleaned = re.sub(r'^[\d]+[.、)\]]\s*', '', line)
                if cleaned:
                    ideas.append(cleaned)
        
        return {
            "ideas": ideas[:request.count],
            "market_trends": hot_trends[:5] if hot_trends else [],
            "source": "ai_with_web_search"
        }
    else:
        # 返回预设灵感
        default_ideas = [
            "一个程序员意外穿越到修仙世界，用代码思维修炼功法，发现代码可以改写天道规则",
            "现代中医穿越到古代，用现代医学知识救死扶伤，却卷入宫廷阴谋",
            "普通大学生获得系统，可以穿越各个小说世界完成任务，逐渐发现世界真相",
            "退役特种兵重生回到高中时代，用前世记忆改变命运，却在关键时刻发现重生并非偶然",
            "职场小白获得「读心术」能力，在商界纵横捭阖，却发现这能力背后有惊天秘密",
            "科学家穿越到魔法世界，用科学解析魔法，引发魔法工业革命",
            "古代将军穿越到现代娱乐圈，成为功夫巨星，却发现自己只是棋子",
            "未来星际指挥官重生到现代，改写人类命运，却发现改变历史需要付出代价",
        ]
        return {
            "ideas": default_ideas[:request.count],
            "market_trends": [],
            "source": "fallback"
        }


class ValidateIdeaRequest(BaseModel):
    """验证创意请求"""
    idea: str
    genre: Optional[str] = None

@app.post("/validate-idea")
async def validate_idea(request: ValidateIdeaRequest, user: dict = Depends(require_auth)):
    """
    验证用户创意的可行性和独特性
    
    分析创意的市场潜力，提供改进建议
    """
    try:
        # 调用世建和情策共同分析
        shijian = agents.get("世建")
        qingce = agents.get("情策")
        
        analysis = {
            "is_unique": True,
            "similar_works": [],
            "suggestion": "",
            "market_potential": "medium",
            "strengths": [],
            "improvements": [],
        }
        
        # 世建分析世界观独特性
        if shijian:
            result = await shijian.process({
                "task": "analyze_idea",
                "idea": request.idea,
                "genre": request.genre,
                "perspective": "世界观"
            })
            if result.success:
                # 解析分析结果
                content = result.content.lower()
                if "相似" in content or "类似" in content:
                    analysis["is_unique"] = False
                # 提取建议
                lines = result.content.split('\n')
                for line in lines:
                    line = line.strip()
                    if "建议" in line or "推荐" in line:
                        analysis["suggestion"] = line
                        break
                if not analysis["suggestion"]:
                    analysis["suggestion"] = "创意具有潜力，建议进一步明确故事核心冲突和主角成长线"
        
        # 情策分析剧情潜力
        if qingce:
            result = await qingce.process({
                "task": "analyze_idea",
                "idea": request.idea,
                "genre": request.genre,
                "perspective": "剧情"
            })
            if result.success:
                content = result.content
                # 简单判断市场潜力
                if "高" in content or "潜力" in content:
                    analysis["market_potential"] = "high"
                # 提取优点和改进点
                if "优点" in content or "亮点" in content:
                    analysis["strengths"].append("创意切入点独特")
                if "改进" in content or "注意" in content:
                    analysis["improvements"].append("建议增加明确的冲突点")
        
        # 如果没有获取到AI分析，使用默认值
        if not analysis["suggestion"]:
            analysis["suggestion"] = "您的创意聚焦点很有特色，建议进一步明确主角的成长目标和核心冲突。"
        
        return {"success": True, "analysis": analysis}
        
    except Exception as e:
        # 出错时返回基本验证结果
        return {
            "success": True,
            "analysis": {
                "is_unique": True,
                "similar_works": [],
                "suggestion": "创意验证通过，可以继续创作。",
                "market_potential": "medium",
                "strengths": ["创意有潜力"],
                "improvements": ["建议明确故事主线"],
            }
        }

class BookNameDiscuss(BaseModel):
    """书名讨论请求"""
    project_id: str
    user_idea: Optional[str] = ""  # 用户自己的想法（可选）
    context: Optional[str] = ""    # 额外背景信息

class GenerateBookNamesInput(BaseModel):
    """独立生成书名请求（不需要项目ID）"""
    context: Optional[str] = ""
    user_idea: Optional[str] = ""
    genre: Optional[str] = ""
    style: Optional[str] = ""
    protagonist: Optional[str] = "萧远行"
    heroine: Optional[str] = "苏晚晴"
    idea: Optional[str] = ""
    outline: Optional[dict] = None

def extract_book_name(content: str) -> str:
    """从AI回复中提取书名"""
    # 尝试匹配书名号中的内容
    import re
    match = re.search(r'《([^》]+)》', content)
    if match:
        return match.group(1)
    # 尝试匹配引号中的内容
    match = re.search(r'["「『]([^"」』]+)["」』]', content)
    if match:
        return match.group(1)
    # 返回前20个字符作为书名
    return content[:20].strip()

@app.post("/generate-book-names")
async def generate_book_names(request: GenerateBookNamesInput, user: dict = Depends(require_auth)):
    """
    独立生成书名建议（不需要项目ID）
    
    用于项目创建前的书名预生成
    """
    suggestions = []
    
    # 构建上下文
    context_parts = []
    if request.genre:
        context_parts.append(f"类型：{request.genre}")
    if request.style:
        context_parts.append(f"风格：{request.style}")
    if request.idea:
        context_parts.append(f"构思：{request.idea}")
    if request.protagonist:
        context_parts.append(f"主角：{request.protagonist}")
    if request.heroine:
        context_parts.append(f"女主：{request.heroine}")
    
    context = " | ".join(context_parts) if context_parts else request.context
    
    try:
        # 1. 世建从世界观角度建议
        shijian = agents.get("世建")
        if shijian:
            shijian_result = await shijian.process({
                "task": "suggest_book_name",
                "genre": request.genre,
                "style": request.style,
                "project_idea": request.idea or request.context,
                "user_idea": request.user_idea,
                "protagonist": request.protagonist,
                "heroine": request.heroine,
                "perspective": "世界观"
            })
            if shijian_result.success:
                suggestions.append({
                    "name": extract_book_name(shijian_result.content),
                    "reason": shijian_result.content[:100] if len(shijian_result.content) > 100 else shijian_result.content,
                    "agent": "世建"
                })
        
        # 2. 情策从剧情角度建议
        qingce = agents.get("情策")
        if qingce:
            qingce_result = await qingce.process({
                "task": "suggest_book_name",
                "genre": request.genre,
                "style": request.style,
                "project_idea": request.idea or request.context,
                "user_idea": request.user_idea,
                "protagonist": request.protagonist,
                "heroine": request.heroine,
                "perspective": "剧情"
            })
            if qingce_result.success:
                suggestions.append({
                    "name": extract_book_name(qingce_result.content),
                    "reason": qingce_result.content[:100] if len(qingce_result.content) > 100 else qingce_result.content,
                    "agent": "情策"
                })
        
        # 3. 笔墨从写作风格角度建议
        bimo = agents.get("笔墨")
        if bimo:
            bimo_result = await bimo.process({
                "task": "suggest_book_name",
                "genre": request.genre,
                "style": request.style,
                "project_idea": request.idea or request.context,
                "user_idea": request.user_idea,
                "protagonist": request.protagonist,
                "heroine": request.heroine,
                "perspective": "写作风格"
            })
            if bimo_result.success:
                suggestions.append({
                    "name": extract_book_name(bimo_result.content),
                    "reason": bimo_result.content[:100] if len(bimo_result.content) > 100 else bimo_result.content,
                    "agent": "笔墨"
                })
        
        # 如果没有获取到建议，生成默认建议
        if not suggestions:
            hero = request.protagonist or "主角"
            suggestions = [
                {"name": f"{hero}传奇", "reason": "经典叙事风格", "agent": "世建"},
                {"name": f"{request.genre or '奇幻'}世界：{hero}", "reason": "点明题材", "agent": "情策"},
                {"name": f"{hero}的故事", "reason": "简洁直白", "agent": "笔墨"},
            ]
            
    except Exception as e:
        # 如果AI调用失败，返回基础建议
        hero = request.protagonist or "主角"
        suggestions = [
            {"name": f"{hero}传奇", "reason": "经典叙事风格", "agent": "世建"},
            {"name": f"{request.genre or '奇幻'}纪元", "reason": "结合题材设定", "agent": "情策"},
            {"name": f"{request.style or '轻松'}版{hero}", "reason": "符合风格", "agent": "笔墨"},
        ]
    
    return {"suggestions": suggestions}

@app.post("/projects/{project_id}/discuss-book-name")
async def discuss_book_name(project_id: str, request: BookNameDiscuss, user: dict = Depends(require_auth)):
    """
    AI团队讨论书名
    
    世建、情策、人设等Agent根据项目设定讨论生成书名建议
    """
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 加载记忆管理器
    get_memory_manager(project_id)
    
    # 读取创作构思
    project_dir = os.path.join(project_manager.projects_root, project_id)
    idea_file = os.path.join(project_dir, "idea.txt")
    project_idea = ""
    if os.path.exists(idea_file):
        with open(idea_file, "r", encoding="utf-8") as f:
            project_idea = f.read()
    
    # 收集各Agent的书名建议
    suggestions = []
    discussion_log = []
    
    # 1. 世建从世界观角度建议
    shijian = agents.get("世建")
    shijian_result = await shijian.process({
        "task": "suggest_book_name",
        "project_name": project_manager.current_project.name,
        "genre": project_manager.current_project.genre,
        "style": project_manager.current_project.style,
        "project_idea": project_idea or request.context,
        "user_idea": request.user_idea,
        "perspective": "世界观"
    })
    if shijian_result.success:
        suggestions.append({
            "name": extract_book_name(shijian_result.content),
            "reason": shijian_result.content,
            "agent": "世建",
            "perspective": "世界观"
        })
        discussion_log.append(f"【世建】：{shijian_result.content}")
    
    # 2. 情策从剧情角度建议
    qingce = agents.get("情策")
    qingce_result = await qingce.process({
        "task": "suggest_book_name",
        "project_name": project_manager.current_project.name,
        "genre": project_manager.current_project.genre,
        "style": project_manager.current_project.style,
        "project_idea": project_idea or request.context,
        "user_idea": request.user_idea,
        "perspective": "剧情"
    })
    if qingce_result.success:
        suggestions.append({
            "name": extract_book_name(qingce_result.content),
            "reason": qingce_result.content,
            "agent": "情策",
            "perspective": "剧情"
        })
        discussion_log.append(f"【情策】：{qingce_result.content}")
    
    # 3. 人设从角色角度建议
    renshe = agents.get("人设")
    renshe_result = await renshe.process({
        "task": "suggest_book_name",
        "project_name": project_manager.current_project.name,
        "genre": project_manager.current_project.genre,
        "style": project_manager.current_project.style,
        "project_idea": project_idea or request.context,
        "user_idea": request.user_idea,
        "perspective": "角色"
    })
    if renshe_result.success:
        suggestions.append({
            "name": extract_book_name(renshe_result.content),
            "reason": renshe_result.content,
            "agent": "人设",
            "perspective": "角色"
        })
        discussion_log.append(f"【人设】：{renshe_result.content}")
    
    # 4. 综合讨论 - 情策汇总各Agent建议，给出最终推荐
    final_result = await qingce.process({
        "task": "finalize_book_names",
        "suggestions": suggestions,
        "genre": project_manager.current_project.genre,
        "style": project_manager.current_project.style,
        "project_idea": project_idea or request.context,
        "user_idea": request.user_idea
    })
    
    final_names = []
    if final_result.success:
        final_names = parse_book_name_list(final_result.content)
        discussion_log.append(f"【综合讨论】：{final_result.content}")
    
    return {
        "success": True,
        "suggestions": suggestions,
        "final_recommendations": final_names,
        "discussion_log": discussion_log
    }

def extract_book_name(content: str) -> str:
    """从Agent响应中提取书名"""
    import re
    # 尝试匹配书名格式
    patterns = [
        r'书名[：:]\s*["「『]([^"」』]+)["」』]',
        r'推荐书名[：:]\s*["「『]([^"」』]+)["」』]',
        r'["「『]([^"」』]+)["」』]',
    ]
    for pattern in patterns:
        match = re.search(pattern, content)
        if match:
            return match.group(1)
    # 如果没有匹配到，返回第一行
    return content.split('\n')[0][:20]

def parse_book_name_list(content: str) -> List[Dict[str, str]]:
    """解析最终书名推荐列表"""
    import re
    names = []
    # 匹配编号列表
    pattern = r'(\d+)[\.、]\s*(.+?)(?=\d+[\.、]|$)'
    matches = re.findall(pattern, content, re.DOTALL)
    for num, text in matches:
        # 提取书名和理由
        name_match = re.search(r'["「『]([^"」』]+)["」』]', text)
        if name_match:
            names.append({
                "name": name_match.group(1),
                "reason": text.strip(),
                "rank": int(num)
            })
    # 如果解析失败，返回原始内容作为参考
    if not names:
        names = [{"name": content[:30], "reason": content, "rank": 1}]
    return names

@app.post("/book-name/check")
async def check_book_name(request: BookNameCheck, user: dict = Depends(require_auth)):
    """
    检查书名唯一性
    
    搜索起点、番茄、晋江、飞卢等平台，检查书名是否已存在
    """
    from src.utils.book_name_checker import check_book_name_unique
    
    try:
        result = await check_book_name_unique(request.book_name)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/book-name/alternatives")
async def get_book_name_alternatives(request: BookNameCheck, count: int = 5, user: dict = Depends(require_auth)):
    """
    获取替代书名建议
    
    根据输入书名生成多个可用的替代书名
    """
    from src.utils.book_name_checker import BookNameChecker
    
    try:
        checker = BookNameChecker()
        alternatives = await checker.generate_alternative_names(request.book_name, count)
        return {
            "original_name": request.book_name,
            "alternatives": alternatives
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/projects/{project_id}/book-name")
async def confirm_book_name(project_id: str, request: BookNameConfirm, user: dict = Depends(require_auth)):
    """确认书名"""
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 保存书名配置
    project_dir = os.path.join(project_manager.projects_root, project_id)
    book_config = {
        "main_name": request.book_name,
        "platform_names": request.platform_names or {},
        "confirmed_at": datetime.now().isoformat()
    }
    with open(os.path.join(project_dir, "book_name.json"), "w", encoding="utf-8") as f:
        json.dump(book_config, f, ensure_ascii=False, indent=2)
    
    return {"success": True, "book_name": request.book_name}

@app.post("/projects/{project_id}/names")
async def confirm_names(project_id: str, request: NamesConfirm, user: dict = Depends(require_auth)):
    """确认主角名字"""
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    project_dir = os.path.join(project_manager.projects_root, project_id)
    names_config = {
        "protagonist": request.protagonist_name,
        "heroine": request.heroine_name,
        "save_as_preference": request.save_as_preference,
        "confirmed_at": datetime.now().isoformat()
    }
    with open(os.path.join(project_dir, "names.json"), "w", encoding="utf-8") as f:
        json.dump(names_config, f, ensure_ascii=False, indent=2)
    
    return {
        "success": True, 
        "protagonist": request.protagonist_name,
        "heroine": request.heroine_name
    }

@app.get("/projects/{project_id}/models")
async def get_model_config(project_id: str, user: dict = Depends(require_auth)):
    """获取模型配置"""
    project_id = _validate_project_id(project_id)
    return {
        "role_model_mapping": model_manager.role_model_map,
        "available_models": list(model_manager.credentials.keys())
    }

# ============== Phase 2: 世界观构建 ==============

@app.post("/projects/{project_id}/world-building")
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

# ============== Phase 3: 角色设计 ==============

@app.post("/projects/{project_id}/character")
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

# ============== Phase 4: 大纲规划 ==============

@app.post("/projects/{project_id}/outline")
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

@app.get("/projects/{project_id}/outline")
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

@app.get("/projects/{project_id}/outline/list")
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

# ============== 章节查看 API ==============

@app.get("/projects/{project_id}/chapters")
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
                # 纯章节号无效
                if re.match(r'^第\d+章$', t):
                    return False
                # 只有卷和章节号也无效
                if re.match(r'^第\d+卷\s*第\d+章$', t):
                    return False
                # 去掉前缀后还有内容才算有效
                clean = re.sub(r'^第\d+卷[\s]*', '', t)
                clean = re.sub(r'^第\d+章[：:\s]*', '', clean).strip()
                return len(clean) > 0
            
            # 辅助函数：清理标题前缀
            def clean_title_prefix(t):
                # 去除"第X卷"前缀
                t = re.sub(r'^第\d+卷[\s]*', '', t)
                # 去除"第X章"前缀（可能带冒号）
                t = re.sub(r'^第\d+章[：:\s]*', '', t).strip()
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
                    for header_match in re.finditer(r'^#\s+(.+)$', after_正文, re.MULTILINE):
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
                
                for header_match in re.finditer(r'^#\s+(.+)$', content_without_meta, re.MULTILINE):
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


@app.get("/projects/{project_id}/check-protagonist")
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


@app.post("/projects/{project_id}/chapters/fix-titles")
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
        if re.match(r'^第\d+章$', t):
            return False
        if re.match(r'^第\d+卷\s*第\d+章$', t):
            return False
        clean = re.sub(r'^第\d+卷[\s]*', '', t)
        clean = re.sub(r'^第\d+章[：:\s]*', '', clean).strip()
        return len(clean) > 0
    
    # 辅助函数：清理标题前缀
    def clean_title_prefix(t):
        t = re.sub(r'^第\d+卷[\s]*', '', t)
        t = re.sub(r'^第\d+章[：:\s]*', '', t).strip()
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
                    
                    for header_match in re.finditer(r'^#\s+(.+)$', after_正文, re.MULTILINE):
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
                
                for header_match in re.finditer(r'^#\s+(.+)$', content_without_meta, re.MULTILINE):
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
                
                # 2. 更新 ## 正文 后面的 # 标题
                正文_pattern = re.search(r'##\s*正文\s*\n', new_content)
                if 正文_pattern:
                    after_正文 = new_content[正文_pattern.end():]
                    # 查找第一个 # 标题
                    header_match = re.search(r'^(#\s+)(.+)$', after_正文, re.MULTILINE)
                    if header_match:
                        # 替换已有标题（包括无效标题如"第14章"）
                        old_header = header_match.group(0)
                        new_header = f"# {new_title}"
                        new_content = new_content[:正文_pattern.end()] + after_正文.replace(old_header, new_header, 1)
                    else:
                        # 正文开头没有标题，需要添加
                        new_content = new_content[:正文_pattern.end()] + f"# {new_title}\n\n" + after_正文
                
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


@app.post("/projects/{project_id}/chapters/fix-structure")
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


@app.get("/projects/{project_id}/chapters/{volume}/{chapter}")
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


@app.put("/projects/{project_id}/chapters/{volume}/{chapter}/title")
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


@app.put("/projects/{project_id}/chapters/{volume}/{chapter}/modify")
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


# ============== Phase 5: 章节撰写 ==============

@app.post("/projects/{project_id}/chapters")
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
                yield f"data: {json.dumps({
                    'event': 'chapter_error',
                    'volume': chap_info['volume'],
                    'chapter': chap_info['chapter'],
                    'error': error_msg,
                    'progress': i + 1,
                    'total': total_planned
                }, ensure_ascii=False)}\n\n"
        except Exception as e:
            error_msg = f"卷{chap_info['volume']}第{chap_info['chapter']}章: {str(e)}"
            errors.append(error_msg)
            yield f"data: {json.dumps({
                'event': 'chapter_error',
                'volume': chap_info['volume'],
                'chapter': chap_info['chapter'],
                'error': error_msg,
                'progress': i + 1,
                'total': total_planned
            }, ensure_ascii=False)}\n\n"
    
    # 保存项目
    project_manager._save_project()
    
    # 发送完成事件
    yield f"data: {json.dumps({
        'event': 'complete',
        'written_count': written_count,
        'total_words': total_words,
        'total_planned': total_planned,
        'errors': errors if errors else None,
        'message': f"批量写作完成：{written_count}/{total_planned}章，共{total_words}字"
    }, ensure_ascii=False)}\n\n"


@app.post("/projects/{project_id}/chapters/batch")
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


# 保留旧的批量写作API（非SSE版本，供兼容使用）
@app.post("/projects/{project_id}/chapters/batch-sync")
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


# ============== Phase 6: 审核 ==============

@app.post("/projects/{project_id}/review")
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
    
    return {
        "success": result.success,
        "review": result.content if result.success else None,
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
                    yield f"data: {json.dumps({'event': 'info', 'message': f'找到 {len(referenced_chars)} 个相关角色：{", ".join(referenced_chars)}'}, ensure_ascii=False)}\n\n"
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
        yield f"data: {json.dumps({'event': 'warning', 'message': f'快速预检发现问题：{"; ".join(quick_issues)}'}, ensure_ascii=False)}\n\n"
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
            project_manager.update_status(ProjectStatus.REVIEW)
        
        yield f"data: {json.dumps({'event': 'complete', 'success': True, 'review': result.content, 'score': review_score, 'quick_issues': quick_issues, 'referenced_characters': referenced_chars, 'agent': agent_name}, ensure_ascii=False)}\n\n"
    else:
        yield f"data: {json.dumps({'event': 'error', 'message': result.error or '审核失败'}, ensure_ascii=False)}\n\n"


@app.post("/projects/{project_id}/review-stream")
async def review_content_stream(project_id: str, request: ReviewInput, user: dict = Depends(require_auth)):
    """流式审核内容 - 展示中间过程"""
    project_id = _validate_project_id(project_id)
    return StreamingResponse(
        review_stream_generator(project_id, request.volume, request.chapter, request.review_type),
        media_type="text/event-stream",
    )


# ============== 章节修订 API ==============

class ChapterRevise(BaseModel):
    """章节修订请求"""
    review_report: str  # 校审审核报告
    issues: Optional[List[str]] = None  # 需要修改的问题列表（可选，会从报告中提取）


class ChapterReviseConfirm(BaseModel):
    """章节修订确认请求"""
    revised_content: str  # 修订后的内容


@app.post("/projects/{project_id}/chapters/{volume}/{chapter}/revise")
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


@app.post("/projects/{project_id}/chapters/{volume}/{chapter}/confirm-revision")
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
    
    # 保存修订后的内容
    content_with_meta = f"""# 第{chapter:03d}章

---

**卷名**：卷{volume}  
**章节**：第{chapter:03d}章  
**字数**：{len(request.revised_content)}字  
**创作日期**：{datetime.now().strftime('%Y-%m-%d')}  
**状态**：已修订

---

## 正文

{request.revised_content}

---

*本章由 **笔墨** 根据校审意见修订*

*创作团队：世建、情策、人设、笔墨、校审、科渊、史料*

*修订时间：{datetime.now().isoformat()}*

---

© 2026 OpenNovel v1.0 | Powered by iFlow
"""
    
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
        "word_count": len(request.revised_content),
        "backup_file": backup_file,
        "message": f"章节修订已保存，原文件已备份"
    }


# ============== 咨询 API ==============

class ConsultInput(BaseModel):
    """咨询输入"""
    consultant: str  # 科渊 或 史料
    content: str  # 待咨询的内容
    era: Optional[str] = None  # 时代背景（史料需要）


@app.post("/projects/{project_id}/consult")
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

# ============== 工作流API ==============

@app.get("/workflow/phase")
async def get_current_phase(user: dict = Depends(require_auth)):
    """获取当前阶段"""
    if workflow_engine:
        return workflow_engine.get_progress()
    return {"phase": "init", "leader": "世建"}

@app.post("/workflow/phase/confirm")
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
            project_manager.update_status(new_status)
    
    return {
        "success": True,
        "confirmed": request.confirmed,
        "current_phase": workflow_engine.current_phase.value,
        "feedback": request.feedback
    }

@app.get("/workflow/history")
async def get_workflow_history(user: dict = Depends(require_auth)):
    """获取工作流历史"""
    if workflow_engine:
        return {"history": workflow_engine.get_phase_history()}
    return {"history": []}

# ============== 追踪表API ==============

from src.core.tracking_manager import TrackingManager

# 追踪表管理器缓存
tracking_managers: Dict[str, TrackingManager] = {}

def get_tracking_manager(project_id: str) -> TrackingManager:
    """获取或创建追踪管理器"""
    if project_id not in tracking_managers:
        project_dir = os.path.join(project_manager.projects_root, project_id)
        tracking_managers[project_id] = TrackingManager(project_dir)
    return tracking_managers[project_id]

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

@app.get("/projects/{project_id}/tracking/status")
async def get_tracking_status(project_id: str, user: dict = Depends(require_auth)):
    """获取项目追踪状态"""
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    tm = get_tracking_manager(project_id)
    return tm.get_project_status()

# --- 伏笔管理 ---

@app.get("/projects/{project_id}/foreshadows")
async def list_foreshadows(project_id: str, user: dict = Depends(require_auth)):
    """列出所有伏笔"""
    project_id = _validate_project_id(project_id)
    tm = get_tracking_manager(project_id)
    return {
        "foreshadows": [f.to_dict() for f in tm.foreshadows.values()],
        "statistics": tm._get_foreshadow_stats()
    }

@app.post("/projects/{project_id}/foreshadows")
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

@app.post("/projects/{project_id}/foreshadows/resolve")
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

@app.get("/projects/{project_id}/foreshadows/pending")
async def list_pending_foreshadows(project_id: str, user: dict = Depends(require_auth)):
    """获取待回收的伏笔"""
    project_id = _validate_project_id(project_id)
    tm = get_tracking_manager(project_id)
    return {"pending": [f.to_dict() for f in tm.get_pending_foreshadows()]}

@app.get("/projects/{project_id}/foreshadows/chapter/{chapter}")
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

# --- 角色状态管理 ---

@app.get("/projects/{project_id}/characters")
async def list_characters(project_id: str, user: dict = Depends(require_auth)):
    """列出所有角色状态"""
    project_id = _validate_project_id(project_id)
    tm = get_tracking_manager(project_id)
    return {"characters": [c.to_dict() for c in tm.characters.values()]}

@app.post("/projects/{project_id}/characters")
async def init_character(project_id: str, request: CharacterStateUpdate, user: dict = Depends(require_auth)):
    """初始化角色状态"""
    project_id = _validate_project_id(project_id)
    tm = get_tracking_manager(project_id)
    char = tm.init_character(name=request.name)
    return {"success": True, "character": char.to_dict()}

@app.put("/projects/{project_id}/characters/{name}")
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

@app.post("/projects/{project_id}/characters/{name}/milestone")
async def add_character_milestone(project_id: str, name: str, request: MilestoneCreate, user: dict = Depends(require_auth)):
    """添加角色里程碑"""
    project_id = _validate_project_id(project_id)
    tm = get_tracking_manager(project_id)
    char = tm.add_milestone(name=name, chapter=request.chapter, event=request.event)
    if not char:
        raise HTTPException(status_code=404, detail="Character not found")
    return {"success": True, "character": char.to_dict()}

@app.post("/projects/{project_id}/characters/{name}/relationship")
async def update_character_relationship(project_id: str, name: str, request: RelationshipUpdate, user: dict = Depends(require_auth)):
    """更新角色关系"""
    project_id = _validate_project_id(project_id)
    tm = get_tracking_manager(project_id)
    char = tm.update_relationship(name=name, target=request.target, relationship=request.relationship)
    if not char:
        raise HTTPException(status_code=404, detail="Character not found")
    return {"success": True, "character": char.to_dict()}

# --- 创作日志 ---

@app.get("/projects/{project_id}/logs")
async def list_logs(project_id: str, user: dict = Depends(require_auth)):
    """列出创作日志"""
    project_id = _validate_project_id(project_id)
    tm = get_tracking_manager(project_id)
    return {"logs": [log.to_dict() for log in tm.logs], "statistics": tm._get_log_stats()}

@app.post("/projects/{project_id}/logs")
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

@app.get("/projects/{project_id}/tracking/summary")
async def get_tracking_summary(project_id: str, user: dict = Depends(require_auth)):
    """获取追踪摘要"""
    project_id = _validate_project_id(project_id)
    tm = get_tracking_manager(project_id)
    return {"summary": tm.export_summary()}

# ============== 文件输出API ==============

from src.core.output_manager import OutputManager

class ExportRequest(BaseModel):
    """导出请求"""
    format: str = "all"  # markdown, txt, epub, pdf, all

@app.post("/projects/{project_id}/export")
async def export_book(project_id: str, request: ExportRequest = ExportRequest()):
    """导出成书"""
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    project_dir = os.path.join(project_manager.projects_root, project_id)
    output_manager = OutputManager(project_dir, project_manager.current_project.to_dict())
    
    results = {}
    
    try:
        if request.format == "all":
            results = output_manager.export_all()
        elif request.format == "markdown":
            results['markdown'] = output_manager.export_markdown()
        elif request.format == "txt":
            results['txt'] = output_manager.export_txt()
        elif request.format == "epub":
            results['epub'] = output_manager.export_epub()
        elif request.format == "pdf":
            results['pdf'] = output_manager.export_pdf()
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported format: {request.format}")
        
        return {"success": True, "files": results}
    
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.get("/projects/{project_id}/export/formats")
async def get_export_formats(project_id: str, user: dict = Depends(require_auth)):
    """获取支持的导出格式"""
    project_id = _validate_project_id(project_id)
    return {
        "formats": [
            {"id": "markdown", "name": "Markdown", "extension": ".md", "description": "适合阅读和编辑"},
            {"id": "txt", "name": "纯文本", "extension": ".txt", "description": "通用文本格式"},
            {"id": "epub", "name": "EPUB电子书", "extension": ".epub", "description": "适合电子阅读器"},
            {"id": "pdf", "name": "PDF文档", "extension": ".pdf", "description": "适合打印和分享"},
            {"id": "all", "name": "全部格式", "extension": "", "description": "导出所有支持的格式"}
        ]
    }

# ============== 模型配置API ==============

CONFIG_PATH = "config/agent-config.json"

class ModelCredential(BaseModel):
    """模型凭证"""
    provider: str
    model_name: str
    api_key: str
    base_url: str
    status: str = "active"

class RoleModelMapping(BaseModel):
    """角色模型映射"""
    role: str
    model: str

class ModelConfigUpdate(BaseModel):
    """模型配置更新请求"""
    credentials: Optional[List[ModelCredential]] = None
    role_mapping: Optional[Dict[str, str]] = None

@app.get("/config/models")
async def get_model_config(user: dict = Depends(require_auth)):
    """获取模型配置"""
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            config = json.load(f)
        
        return {
            "success": True,
            "credentials": config.get("model_credentials", []),
            "role_mapping": config.get("role_model_mapping", {}),
            "available_models": list(model_manager.credentials.keys())
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/config/models")
async def update_model_config(request: ModelConfigUpdate, user: dict = Depends(require_auth)):
    """更新模型配置"""
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            config = json.load(f)
        
        if request.credentials:
            config["model_credentials"] = [c.model_dump() for c in request.credentials]
        
        if request.role_mapping:
            config["role_model_mapping"] = request.role_mapping
        
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        
        # 重新加载模型管理器
        global model_manager
        model_manager = ModelManager(config_path=CONFIG_PATH)
        
        return {"success": True, "message": "配置已更新"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/config/agents")
async def get_agent_config(user: dict = Depends(require_auth)):
    """获取Agent配置"""
    return {
        "success": True,
        "agents": [
            {"id": "shijian", "name": "世建", "role": "世界观架构师", "model": model_manager.role_model_map.get("世建", "default")},
            {"id": "qingce", "name": "情策", "role": "剧情策划师", "model": model_manager.role_model_map.get("情策", "default")},
            {"id": "renshe", "name": "人设", "role": "角色设计师", "model": model_manager.role_model_map.get("人设", "default")},
            {"id": "bimo", "name": "笔墨", "role": "主笔作家", "model": model_manager.role_model_map.get("笔墨", "default")},
            {"id": "jiaoshen", "name": "校审", "role": "编辑校对", "model": model_manager.role_model_map.get("校审", "default")},
            {"id": "keyuan", "name": "科渊", "role": "科学顾问", "model": model_manager.role_model_map.get("科渊", "default")},
            {"id": "shiliao", "name": "史料", "role": "历史顾问", "model": model_manager.role_model_map.get("史料", "default")},
        ]
    }

@app.post("/config/agents/{agent_name}/model")
async def set_agent_model(agent_name: str, model_name: str, user: dict = Depends(require_auth)):
    """设置Agent使用的模型"""
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            config = json.load(f)
        
        if "role_model_mapping" not in config:
            config["role_model_mapping"] = {}
        
        config["role_model_mapping"][agent_name] = model_name
        
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        
        # 重新加载
        global model_manager
        model_manager = ModelManager(config_path=CONFIG_PATH)
        
        return {"success": True, "agent": agent_name, "model": model_name}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ============== 项目创建阶段API ==============

class GenerateOutlineRequest(BaseModel):
    """生成大纲请求"""
    idea: str = ""
    genre: str = "奇幻"
    style: str = "轻松幽默"
    protagonist: str = "萧远行"
    heroine: str = ""
    target_words: int = 500000

class GenerateBooknamesRequest(BaseModel):
    """生成书名请求"""
    idea: str = ""
    genre: str = "奇幻"
    style: str = "轻松幽默"
    protagonist: str = "萧远行"
    heroine: str = ""
    outline: Optional[Dict[str, Any]] = None

@app.post("/generate-outline")
async def generate_outline_api(request: GenerateOutlineRequest, user: dict = Depends(require_auth)):
    """
    AI生成大纲
    
    根据用户构思生成完整大纲
    """
    try:
        # 构建大纲生成prompt
        prompt = f"""你是OpenNovel的剧情策划师。请为以下小说构思创建一个完整的大纲。

## 基本信息
- 类型：{request.genre}
- 风格：{request.style}
- 主角：{request.protagonist}
- 女主：{request.heroine or '待定'}
- 目标字数：{request.target_words}字

## 核心构思
{request.idea or '用户暂未提供具体构思，请根据类型和风格自由发挥'}

## 输出要求
请按以下结构输出大纲：

# 核心设定
[一句话概括故事核心]

# 故事背景
[时代背景、世界设定]

# 主线剧情
[故事的主要发展脉络]

# 卷册规划
[按目标字数规划卷数，每卷包含主题和章节概要]

# 关键节点
[重要转折点、高潮、结局]

请输出完整大纲："""

        # 直接调用模型
        result = await model_manager.call_model(
            model_manager.role_model_map.get("情策", "glm-5"),
            prompt
        )
        
        if result.get("success"):
            content = result.get("response", "")
            outline = parse_outline_content(content, request)
            return {"success": True, "outline": outline, "raw_content": content}
        else:
            raise HTTPException(status_code=500, detail=result.get("error", "模型调用失败"))
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

def parse_outline_content(content: str, request: GenerateOutlineRequest) -> Dict[str, Any]:
    """解析AI生成的大纲内容"""
    import re
    
    # 尝试从内容中提取结构化信息
    outline = {
        "premise": "",
        "mainPlot": "",
        "volumes": [],
        "climax": "",
        "ending": ""
    }
    
    lines = content.split('\n')
    current_section = None
    current_volume = None
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
            
        # 识别核心设定
        if '核心设定' in line or '故事背景' in line or '前提' in line:
            current_section = 'premise'
        # 识别主线剧情
        elif '主线' in line or '故事梗概' in line:
            current_section = 'mainPlot'
        # 识别卷/篇章
        elif re.match(r'^[第卷][一二三四五六七八九十\d]+[卷篇]', line) or re.match(r'^\d+[\.、]\s*卷', line):
            current_section = 'volumes'
            volume_title = re.sub(r'^[第卷\s\d\.、]+', '', line).strip()
            if volume_title:
                current_volume = {"title": volume_title, "summary": "", "chapters": []}
                outline["volumes"].append(current_volume)
        # 识别高潮
        elif '高潮' in line:
            current_section = 'climax'
        # 识别结局
        elif '结局' in line or '尾声' in line:
            current_section = 'ending'
        # 收集内容
        elif current_section and line:
            if current_section == 'premise' and not outline["premise"]:
                outline["premise"] = line
            elif current_section == 'mainPlot':
                outline["mainPlot"] += line + " "
            elif current_section == 'volumes' and current_volume:
                if re.match(r'^第[一二三四五六七八九十\d]+章', line) or re.match(r'^\d+\.', line):
                    chapter = re.sub(r'^[第章节\s\d\.、]+', '', line).strip()
                    if chapter:
                        current_volume["chapters"].append(chapter)
                elif not current_volume["summary"]:
                    current_volume["summary"] = line
            elif current_section == 'climax':
                outline["climax"] += line + " "
            elif current_section == 'ending':
                outline["ending"] += line + " "
    
    # 如果解析失败，使用原始内容
    if not outline["premise"]:
        outline["premise"] = request.idea or f"{request.protagonist}的故事由此展开"
    if not outline["mainPlot"]:
        outline["mainPlot"] = content[:200] if len(content) > 200 else content
    if not outline["volumes"]:
        outline["volumes"] = [
            {"title": "起始篇", "summary": "故事的开始", "chapters": ["第一章", "第二章", "第三章"]},
            {"title": "发展篇", "summary": "矛盾深化", "chapters": ["第四章", "第五章"]},
            {"title": "高潮篇", "summary": "命运抉择", "chapters": ["第六章", "第七章"]},
            {"title": "终章", "summary": "新的开始", "chapters": ["最终章"]},
        ]
    if not outline["climax"]:
        outline["climax"] = "命运的关键时刻"
    if not outline["ending"]:
        heroine_str = f"与{request.heroine}" if request.heroine else ""
        outline["ending"] = f"{request.protagonist}{heroine_str}的故事告一段落，新的篇章即将开启"
    
    # 清理多余空格
    outline["mainPlot"] = outline["mainPlot"].strip()
    outline["climax"] = outline["climax"].strip()
    outline["ending"] = outline["ending"].strip()
    
    return outline

@app.post("/generate-booknames")
async def generate_booknames_api(request: GenerateBooknamesRequest, user: dict = Depends(require_auth)):
    """
    AI生成书名
    
    调用世建、情策、人设Agent讨论生成书名建议
    """
    try:
        suggestions = []
        
        # 构建上下文
        context = f"""
        类型：{request.genre}
        风格：{request.style}
        主角：{request.protagonist}
        女主：{request.heroine or '无'}
        核心构思：{request.idea}
        """
        if request.outline:
            context += f"\n大纲概要：{request.outline.get('premise', '')}"
        
        # 世建从世界观角度建议
        shijian = agents.get("世建")
        if shijian:
            result = await shijian.process({
                "task": "suggest_book_name",
                "context": context,
                "perspective": "世界观"
            })
            if result.success:
                name = extract_first_bookname(result.content)
                if name:
                    suggestions.append({
                        "name": name,
                        "reason": result.content[:100],
                        "agent": "世建"
                    })
        
        # 情策从剧情角度建议
        qingce = agents.get("情策")
        if qingce:
            result = await qingce.process({
                "task": "suggest_book_name",
                "context": context,
                "perspective": "剧情"
            })
            if result.success:
                name = extract_first_bookname(result.content)
                if name:
                    suggestions.append({
                        "name": name,
                        "reason": result.content[:100],
                        "agent": "情策"
                    })
        
        # 人设从角色角度建议
        renshe = agents.get("人设")
        if renshe:
            result = await renshe.process({
                "task": "suggest_book_name",
                "context": context,
                "perspective": "角色"
            })
            if result.success:
                name = extract_first_bookname(result.content)
                if name:
                    suggestions.append({
                        "name": name,
                        "reason": result.content[:100],
                        "agent": "人设"
                    })
        
        # 笔墨从文风角度建议
        bimo = agents.get("笔墨")
        if bimo:
            result = await bimo.process({
                "task": "suggest_book_name",
                "context": context,
                "perspective": "文风"
            })
            if result.success:
                name = extract_first_bookname(result.content)
                if name:
                    suggestions.append({
                        "name": name,
                        "reason": result.content[:100],
                        "agent": "笔墨"
                    })
        
        return {"success": True, "suggestions": suggestions}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

def extract_first_bookname(content: str) -> str:
    """从AI响应中提取第一个书名"""
    import re
    
    # 尝试多种格式
    patterns = [
        r'["「『]([^"」』]+)["」』]',
        r'书名[：:]\s*(.+?)(?:\n|$)',
        r'推荐[：:]\s*(.+?)(?:\n|$)',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, content)
        if match:
            name = match.group(1).strip()
            # 清理多余字符
            name = re.sub(r'^[《》\s]+', '', name)
            name = re.sub(r'[《》\s]+$', '', name)
            if len(name) >= 2 and len(name) <= 15:
                return name
    
    return ""

# ============== 意图识别 API ==============

class IntentRecognitionRequest(BaseModel):
    """意图识别请求"""
    user_input: str
    project_id: Optional[str] = None
    current_phase: Optional[str] = None
    has_chapters: Optional[bool] = False

# 意图类型定义
INTENT_TYPES = {
    "write": "写新章节",
    "modify": "修改已有章节",
    "worldview": "世界观构建",
    "character": "角色设计",
    "outline": "大纲规划",
    "book_name": "书名讨论",
    "chat": "普通对话",
    "navigate": "导航/跳转",
    "batch_write": "批量写作",
}


# ============== 对话 API ==============

class ChatInput(BaseModel):
    """对话输入"""
    message: str
    project_id: Optional[str] = None
    context: Optional[Dict[str, Any]] = None


@app.post("/chat")
async def chat_with_coordinator(request: ChatInput, user: dict = Depends(require_auth)):
    """
    与协调者对话
    
    当意图识别失败时，调用此 API 进行一般性对话
    """
    try:
        # 构建对话上下文
        context_info = ""
        if request.project_id:
            project_manager.load_project(request.project_id)
            if project_manager.current_project:
                context_info = f"""
当前项目信息：
- 书名：{project_manager.current_project.name}
- 类型：{project_manager.current_project.genre}
- 风格：{project_manager.current_project.style}
"""
        
        phase_info = ""
        if request.context and request.context.get("phase"):
            phase_names = {
                "init": "项目初始化",
                "worldview": "世界观构建",
                "characters": "角色设计",
                "outline": "大纲规划",
                "writing": "正文撰写",
                "review": "审核修订"
            }
            phase = request.context.get("phase")
            phase_info = f"\n当前阶段：{phase_names.get(phase, phase)}"
        
        prompt = f"""你是流光，OpenNovel 的创作协调者。你帮助用户进行小说创作。

{context_info}{phase_info}

用户说：{request.message}

请友好、专业地回复用户。如果用户想要：
- 写章节：告诉他们说「写第X章」
- 修改内容：告诉他们说「修改第X章：具体要求」
- 审核内容：告诉他们说「审核第X章」
- 构建设定：告诉他们可以「设计世界观」「创建角色」「生成大纲」

回复要简洁，不超过200字。"""

        # 使用模型路由器调用模型
        from src.core.model_router import ModelRouter
        
        # 使用绝对路径加载配置
        config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "config", "agent-config.json")
        router = ModelRouter(config_path=config_path)
        
        # 检查是否有可用模型
        available = router.get_available_models()
        if not available:
            # 尝试加载模型
            router._load_config()
            available = router.get_available_models()
        
        result = await router.call(
            prompt=prompt,
            task_type="simple_chat",
            max_tokens=500
        )
        
        if result.success:
            return {
                "success": True,
                "response": result.content
            }
        else:
            return {
                "success": False,
                "response": "抱歉，我暂时无法处理您的请求。请稍后再试。",
                "error": result.error
            }
            
    except Exception as e:
        return {
            "success": False,
            "response": f"处理请求时出错：{str(e)}",
            "error": str(e)
        }


@app.post("/intent/recognize")
async def recognize_intent(request: IntentRecognitionRequest, user: dict = Depends(require_auth)):
    """
    使用大模型识别用户意图并返回执行指令
    
    完全由大模型理解用户意图，不使用硬编码意图类型
    """
    try:
        # 获取项目信息
        project_info = ""
        chapter_count = 0
        if request.project_id:
            project_manager.load_project(request.project_id)
            if project_manager.current_project:
                # 统计章节数
                project_dir = os.path.join(project_manager.projects_root, request.project_id)
                chapters_dir = os.path.join(project_dir, "章节")
                if os.path.exists(chapters_dir):
                    for vol in os.listdir(chapters_dir):
                        vol_path = os.path.join(chapters_dir, vol)
                        if os.path.isdir(vol_path):
                            chapter_count += len([f for f in os.listdir(vol_path) if f.endswith('.md')])
                
                # 加载主角名字
                names_file = os.path.join(project_dir, "names.json")
                protagonist_name = "萧远行"
                heroine_name = "苏晚晴"
                if os.path.exists(names_file):
                    with open(names_file, "r", encoding="utf-8") as f:
                        names = json.load(f)
                        protagonist_name = names.get("protagonist", "萧远行")
                        heroine_name = names.get("heroine", "苏晚晴")
                
                project_info = f"""
当前项目：
- 书名：{project_manager.current_project.name}
- 类型：{project_manager.current_project.genre}
- 风格：{project_manager.current_project.style}
- 章节数：{chapter_count}
- 主角：{protagonist_name}
- 女主：{heroine_name}
"""
        
        # 构建意图识别提示 - 不再硬编码意图类型，让大模型自由理解
        prompt = f"""你是流光，OpenNovel的智能助手，帮助用户进行小说创作。

用户输入：{request.user_input}

当前状态：
- 项目阶段：{request.current_phase or '未知'}
- 是否有章节：{'是' if request.has_chapters else '否'}
{project_info}

请分析用户的意图，判断他们想要做什么。根据用户的表述，自然地理解他们想要执行的操作：

- 如果用户说"开始写作"、"写第一章"、"开始写"、"写作"等，表示要写章节，action为"write"
- 如果用户想续写下一章，action为"write"
- 如果用户想修改已有章节，action为"modify"
- 如果用户想审核章节，action为"review"
- 如果用户想根据审核意见修改，action为"revise"
- 如果用户想批量写多个章节，action为"batch_write"
- 如果用户想构建世界观，action为"worldview"
- 如果用户想设计角色，action为"character"
- 如果用户想生成大纲，action为"outline"
- 如果用户想检查或查询数据，action为"check"
- 如果用户想重命名章节标题，action为"rename_title"
- 如果用户想重新生成所有标题，action为"regenerate_titles"
- 如果用户说"下一步"、"继续"、"进入下一阶段"等，表示纯流程转换，action为"navigate"
- 如果是普通对话、提问、闲聊，action为"chat"

请返回JSON格式：
{{
  "action": "根据用户意图判断的操作类型",
  "params": {{
    "volume": 卷号（数字，如1）,
    "chapter": 章号（数字，如3）,
    "instruction": "修改指令",
    "check_type": "检查类型",
    "query": "查询内容",
    "new_title": "新标题",
    "review_all": true/false
  }},
  "reply": "给用户的简短回复（确认理解并告知将执行的操作）",
  "confidence": 0.95
}}

【重要规则】
1. 如果用户指定了章节号，提取为数字
2. 如果用户说"修改"但没指定章节，用最新章节
3. 如果用户问「哪个章节有问题」「检查主角名字」等，用 check 操作
4. confidence范围0-1
5. 只返回JSON，不要其他内容"""

        from src.core.model_router import ModelRouter
        
        config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "config", "agent-config.json")
        router = ModelRouter(config_path=config_path)
        
        result = await router.call(
            prompt=prompt,
            task_type="intent_parse",
            max_tokens=500
        )
        
        if result.success:
            import re
            # json 已在文件顶部导入
            
            # 尝试提取JSON
            json_match = re.search(r'\{[\s\S]*\}', result.content)
            if json_match:
                try:
                    intent_data = json.loads(json_match.group())
                    
                    # 验证必要字段
                    action = intent_data.get("action", "chat")
                    params = intent_data.get("params", {})
                    reply = intent_data.get("reply", "好的，我来处理您的请求。")
                    confidence = intent_data.get("confidence", 0.5)
                    
                    # 智能参数补充
                    if action in ["write", "modify", "review", "revise"]:
                        if "volume" not in params:
                            params["volume"] = 1
                        if "chapter" not in params:
                            if action == "review":
                                params["review_all"] = True
                            else:
                                params["chapter"] = 1
                    
                    return {
                        "success": True,
                        "intent": action,
                        "action": action,
                        "params": params,
                        "reply": reply,
                        "confidence": confidence
                    }
                except json.JSONDecodeError:
                    pass
        
        # 解析失败，返回chat意图
        return {
            "success": True,
            "intent": "chat",
            "action": "chat",
            "params": {},
            "reply": "我理解您想要做什么，请稍等...",
            "confidence": 0.3
        }
        
    except Exception as e:
        return {
            "success": False,
            "intent": "chat",
            "action": "chat",
            "params": {},
            "reply": f"处理请求时遇到问题：{str(e)}",
            "confidence": 0.0,
            "error": str(e)
        }


# ============== 真相文件系统 API ==============

# 真相文件管理器缓存
_truth_managers: Dict[str, Any] = {}

def get_truth_manager(project_id: str) -> Any:
    """获取真相文件管理器"""
    from src.core.tracking_manager import TruthFileManager
    
    if project_id not in _truth_managers:
        project_dir = os.path.join(project_manager.projects_root, project_id)
        _truth_managers[project_id] = TruthFileManager(project_dir)
    return _truth_managers[project_id]


# Pydantic models for truth file API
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


# --- 世界状态 API ---

@app.get("/projects/{project_id}/truth/world-state")
async def get_world_state(project_id: str, user: dict = Depends(require_auth)):
    """获取世界当前状态"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    return {"world_state": tm.world_state.to_dict()}


@app.put("/projects/{project_id}/truth/world-state")
async def update_world_state(project_id: str, request: WorldStateUpdate, user: dict = Depends(require_auth)):
    """更新世界状态"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    update_data = {k: v for k, v in request.model_dump().items() if v is not None}
    tm.update_world_state(**update_data)
    return {"success": True, "world_state": tm.world_state.to_dict()}


@app.put("/projects/{project_id}/truth/character-state")
async def update_character_world_state(project_id: str, request: CharacterWorldState, user: dict = Depends(require_auth)):
    """更新角色在世界中的状态"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    update_data = {k: v for k, v in request.model_dump().items() 
                   if k != "name" and v is not None}
    state = tm.update_character_state(request.name, **update_data)
    return {"success": True, "character_state": state}


# --- 章节摘要 API ---

@app.get("/projects/{project_id}/truth/summaries")
async def list_chapter_summaries(project_id: str, user: dict = Depends(require_auth)):
    """列出所有章节摘要"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    return {
        "summaries": [s.to_dict() for s in tm.chapter_summaries],
        "total": len(tm.chapter_summaries)
    }


@app.get("/projects/{project_id}/truth/summaries/{volume}/{chapter}")
async def get_chapter_summary(project_id: str, volume: int, chapter: int, user: dict = Depends(require_auth)):
    """获取指定章节摘要"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    summary = tm.get_chapter_summary(volume, chapter)
    if not summary:
        raise HTTPException(status_code=404, detail="Summary not found")
    return {"summary": summary.to_dict()}


@app.post("/projects/{project_id}/truth/summaries")
async def add_chapter_summary(project_id: str, request: ChapterSummaryRequest, user: dict = Depends(require_auth)):
    """添加章节摘要"""
    project_id = _validate_project_id(project_id)
    from src.core.tracking_manager import ChapterSummary
    tm = get_truth_manager(project_id)
    summary = ChapterSummary(**request.model_dump())
    tm.add_chapter_summary(summary)
    return {"success": True, "summary": summary.to_dict()}


# --- 资源账本 API ---

@app.get("/projects/{project_id}/truth/resources")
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


@app.post("/projects/{project_id}/truth/resources")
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


@app.put("/projects/{project_id}/truth/resources/update")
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


# --- 角色交互矩阵 API ---

@app.get("/projects/{project_id}/truth/interactions")
async def list_interactions(project_id: str, user: dict = Depends(require_auth)):
    """列出所有角色交互"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    return {
        "interactions": [i.to_dict() for i in tm.interactions],
        "matrix": tm._build_interaction_matrix()
    }


@app.post("/projects/{project_id}/truth/interactions")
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


@app.get("/projects/{project_id}/truth/interactions/character/{name}")
async def get_character_interactions(project_id: str, name: str, user: dict = Depends(require_auth)):
    """获取角色的所有交互"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    interactions = tm.get_interactions_for_character(name)
    return {"interactions": [i.to_dict() for i in interactions]}


# --- 情感弧线 API ---

@app.get("/projects/{project_id}/truth/emotional-arcs")
async def list_emotional_arcs(project_id: str, user: dict = Depends(require_auth)):
    """列出所有情感弧线"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    return {
        "arcs": [a.to_dict() for a in tm.emotional_arcs],
        "statistics": tm._get_emotion_stats()
    }


@app.post("/projects/{project_id}/truth/emotional-arcs")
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


@app.get("/projects/{project_id}/truth/emotional-arcs/character/{name}")
async def get_character_emotional_arcs(project_id: str, name: str, user: dict = Depends(require_auth)):
    """获取角色的情感弧线"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    arcs = tm.get_emotional_arcs_for_character(name)
    return {"arcs": [a.to_dict() for a in arcs]}


# --- 状态快照 API ---

@app.post("/projects/{project_id}/truth/snapshots")
async def create_snapshot(project_id: str, chapter: int, volume: int = 1, user: dict = Depends(require_auth)):
    """创建状态快照"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    snapshot_file = tm.create_snapshot(chapter, volume)
    return {"success": True, "file": snapshot_file}


@app.get("/projects/{project_id}/truth/snapshots")
async def list_snapshots(project_id: str, user: dict = Depends(require_auth)):
    """列出所有快照"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    return {"snapshots": tm.list_snapshots()}


@app.get("/projects/{project_id}/truth/snapshots/{volume}/{chapter}")
async def get_snapshot(project_id: str, volume: int, chapter: int, user: dict = Depends(require_auth)):
    """获取指定章节的快照"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    snapshot = tm.load_snapshot(chapter, volume)
    if not snapshot:
        raise HTTPException(status_code=404, detail="Snapshot not found")
    return {"snapshot": snapshot}


@app.post("/projects/{project_id}/truth/snapshots/restore")
async def restore_snapshot(project_id: str, chapter: int, volume: int = 1, user: dict = Depends(require_auth)):
    """从快照恢复状态"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    success = tm.restore_from_snapshot(chapter, volume)
    if not success:
        raise HTTPException(status_code=404, detail="Snapshot not found")
    return {"success": True, "message": f"Restored to chapter {chapter}"}


# --- 综合状态 API ---

@app.get("/projects/{project_id}/truth/status")
async def get_truth_status(project_id: str, user: dict = Depends(require_auth)):
    """获取完整的真相文件状态"""
    project_id = _validate_project_id(project_id)
    tm = get_truth_manager(project_id)
    return tm.get_full_status()


class RegenerateTruthRequest(BaseModel):
    """重新生成真相文件请求"""
    start_volume: Optional[int] = 1
    start_chapter: Optional[int] = 1
    max_chapters: Optional[int] = 0  # 0 表示处理全部


@app.post("/projects/{project_id}/truth/regenerate")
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


# ============== 审计系统 ==============

from src.core.audit_engine import AuditEngine, get_audit_engine, AuditSeverity
from src.core.genre_manager import get_genre_manager

class AuditRequest(BaseModel):
    """审计请求"""
    volume: int = 1
    chapter: int = 1
    content: Optional[str] = None  # 如果不提供，从文件读取
    genre: Optional[str] = None    # 题材类型，不提供则从项目配置读取


@app.post("/projects/{project_id}/audit")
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


@app.get("/projects/{project_id}/review/{volume}/{chapter}")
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


@app.get("/projects/{project_id}/reviews")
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


@app.get("/projects/{project_id}/review/history")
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


# ============== 题材管理 ==============

@app.get("/genres")
async def list_genres(user: dict = Depends(require_auth)):
    """列出所有可用题材"""
    gm = get_genre_manager()
    genres = gm.list_genres()
    return {"genres": genres}


@app.get("/genres/{genre_name}")
async def get_genre_config(genre_name: str, user: dict = Depends(require_auth)):
    """获取题材配置"""
    gm = get_genre_manager()
    config = gm.get_genre(genre_name)
    return config.to_dict()


@app.get("/genres/{genre_name}/fatigue-words")
async def get_genre_fatigue_words(genre_name: str, user: dict = Depends(require_auth)):
    """获取题材疲劳词库"""
    gm = get_genre_manager()
    words = gm.get_fatigue_words(genre_name)
    return {"genre": genre_name, "fatigue_words": words}


@app.get("/genres/{genre_name}/rules")
async def get_genre_rules(genre_name: str, user: dict = Depends(require_auth)):
    """获取题材叙述规则"""
    gm = get_genre_manager()
    rules = gm.get_narrative_rules(genre_name)
    return {
        "genre": genre_name,
        "rules": [
            {"forbidden": r.forbidden, "preferred": r.preferred, "reason": r.reason}
            for r in rules
        ]
    }


# ============== 章节对话 API ==============

class ChapterChatRequest(BaseModel):
    """章节对话请求"""
    chapter_id: Optional[str] = None  # 格式：vol-chapter 如 "1-5"
    volume: Optional[int] = None
    chapter_num: Optional[int] = None
    message: str
    context: Optional[str] = None


@app.post("/projects/{project_id}/chapter-chat")
async def chapter_chat(project_id: str, request: ChapterChatRequest, user: dict = Depends(require_auth)):
    """
    章节对话 - 与AI讨论特定章节
    
    返回AI回复，包含可能的标注（suggestion/question/reference）
    """
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 解析章节信息
    volume = request.volume
    chapter_num = request.chapter_num
    
    if request.chapter_id and not volume:
        parts = request.chapter_id.split("-")
        if len(parts) == 2:
            volume = int(parts[0])
            chapter_num = int(parts[1])
    
    if not volume or not chapter_num:
        raise HTTPException(status_code=400, detail="必须提供章节信息 (volume + chapter_num 或 chapter_id)")
    
    # 读取章节内容
    chapter_file = os.path.join(project_dir, "章节", f"卷{volume}", f"第{chapter_num:03d}章.md")
    if not os.path.exists(chapter_file):
        raise HTTPException(status_code=404, detail=f"Chapter {volume}-{chapter_num} not found")
    
    with open(chapter_file, "r", encoding="utf-8") as f:
        chapter_content = f.read()
    
    # 加载记忆管理器
    get_memory_manager(project_id)
    
    # 获取笔墨Agent进行对话
    agent = agents.get("笔墨")
    if not agent:
        return {"success": False, "error": "笔墨Agent未初始化"}
    
    # 提取正文内容用于对话
    body_content = chapter_content
    if "## 正文" in body_content:
        body_content = body_content.split("## 正文")[1]
    if "---" in body_content:
        body_content = body_content.split("---")[0]
    body_content = body_content.strip()
    
    # 构建对话提示
    chat_prompt = f"""## 章节内容
{body_content[:3000]}

## 用户问题
{request.message}

请根据章节内容回答用户的问题。如果有修改建议，请明确指出原文位置和修改建议。

回答格式：
1. 直接回答问题
2. 如有建议，用【建议】标注，并说明原文中哪段需要修改以及如何修改
3. 如有问题，用【疑问】标注
4. 如需参考其他内容，用【参考】标注"""

    try:
        result = await agent.call_model(chat_prompt)
        
        # 解析AI回复中的标注
        annotations = []
        content = result.get("response", result.get("content", ""))
        
        # 提取【建议】标注
        import re
        for match in re.finditer(r'【建议】(.+?)(?=【|$)', content, re.DOTALL):
            suggestion_text = match.group(1).strip()
            annotations.append({
                "id": f"ann_{len(annotations)}",
                "type": "suggestion",
                "content": suggestion_text,
                "start": match.start(),
                "end": match.end()
            })
        
        # 提取【疑问】标注
        for match in re.finditer(r'【疑问】(.+?)(?=【|$)', content, re.DOTALL):
            annotations.append({
                "id": f"ann_{len(annotations)}",
                "type": "question",
                "content": match.group(1).strip(),
                "start": match.start(),
                "end": match.end()
            })
        
        return {
            "success": True,
            "response": content,
            "annotations": annotations,
            "chapter_id": f"{volume}-{chapter_num}"
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


def _build_chapter_chat_prompt(body_content: str, message: str) -> str:
    """构建章节对话提示（流式/非流式接口共用）"""
    return f"""## 章节内容
{body_content[:3000]}

## 用户问题
{message}

请根据章节内容回答用户的问题。如果有修改建议，请明确指出原文位置和修改建议。

回答格式：
1. 直接回答问题
2. 如有建议，用【建议】标注，并说明原文中哪段需要修改以及如何修改
3. 如有问题，用【疑问】标注
4. 如需参考其他内容，用【参考】标注"""


def _parse_chat_annotations(content: str) -> list:
    """从AI回复中提取【建议】/【疑问】标注（流式/非流式接口共用）"""
    import re
    annotations = []
    for ann_type, tag in (("suggestion", "建议"), ("question", "疑问")):
        for match in re.finditer(rf'【{tag}】(.+?)(?=【|$)', content, re.DOTALL):
            annotations.append({
                "id": f"ann_{len(annotations)}",
                "type": ann_type,
                "content": match.group(1).strip(),
                "start": match.start(),
                "end": match.end()
            })
    return annotations


@app.post("/projects/{project_id}/chapter-chat/stream")
async def chapter_chat_stream(project_id: str, request: ChapterChatRequest, user: dict = Depends(require_auth)):
    """
    章节对话 - SSE 流式版本

    事件流（均为 data: {json}）：
    - {"type":"start","chapter_id":"1-1"}
    - {"type":"model","model":"claude-3-5-sonnet-latest"}
    - {"type":"delta","content":"文本增量"}
    - {"type":"done","chapter_id":"1-1","annotations":[...]}
    - {"type":"error","error":"..."}
    """
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)

    # 解析章节信息
    volume = request.volume
    chapter_num = request.chapter_num
    if request.chapter_id and not volume:
        parts = request.chapter_id.split("-")
        if len(parts) == 2:
            volume = int(parts[0])
            chapter_num = int(parts[1])

    async def event_generator():
        def sse(data: dict) -> str:
            return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

        if not os.path.exists(project_dir):
            yield sse({"type": "error", "error": "Project not found"})
            return
        if not volume or not chapter_num:
            yield sse({"type": "error", "error": "必须提供章节信息 (volume + chapter_num 或 chapter_id)"})
            return

        chapter_file = os.path.join(project_dir, "章节", f"卷{volume}", f"第{chapter_num:03d}章.md")
        if not os.path.exists(chapter_file):
            yield sse({"type": "error", "error": f"Chapter {volume}-{chapter_num} not found"})
            return

        with open(chapter_file, "r", encoding="utf-8") as f:
            chapter_content = f.read()

        get_memory_manager(project_id)
        agent = agents.get("笔墨")
        if not agent:
            yield sse({"type": "error", "error": "笔墨Agent未初始化"})
            return

        body_content = chapter_content
        if "## 正文" in body_content:
            body_content = body_content.split("## 正文")[1]
        if "---" in body_content:
            body_content = body_content.split("---")[0]
        body_content = body_content.strip()

        chat_prompt = _build_chapter_chat_prompt(body_content, request.message)
        chapter_id = f"{volume}-{chapter_num}"

        yield sse({"type": "start", "chapter_id": chapter_id})

        full_content = ""
        try:
            async for event in agent.call_model_stream(chat_prompt, max_tokens=2048):
                event_type = event.get("type")
                if event_type == "delta":
                    full_content += event.get("content", "")
                    yield sse({"type": "delta", "content": event.get("content", "")})
                elif event_type == "model":
                    yield sse({"type": "model", "model": event.get("model", "")})
                elif event_type == "error":
                    yield sse({"type": "error", "error": event.get("error", "流式调用失败")})
                    return
                elif event_type == "done":
                    # 结束标记在下方统一发送（附带解析出的标注）
                    pass

            yield sse({
                "type": "done",
                "chapter_id": chapter_id,
                "response": full_content,
                "annotations": _parse_chat_annotations(full_content),
            })
        except Exception as e:
            yield sse({"type": "error", "error": str(e)})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


class ApplySuggestionRequest(BaseModel):
    """应用建议请求"""
    chapter_id: str
    suggestion: str
    original_text: str
    reason: Optional[str] = None


@app.post("/projects/{project_id}/chapter-apply")
async def apply_suggestion(project_id: str, request: ApplySuggestionRequest, user: dict = Depends(require_auth)):
    """
    应用AI建议到章节
    
    直接修改章节文件
    """
    project_id = _validate_project_id(project_id)
    
    # 解析章节ID
    parts = request.chapter_id.split("-")
    if len(parts) != 2:
        raise HTTPException(status_code=400, detail="Invalid chapter_id format")
    
    volume = int(parts[0])
    chapter_num = int(parts[1])
    
    project_dir = os.path.join(project_manager.projects_root, project_id)
    chapter_file = os.path.join(project_dir, "章节", f"卷{volume}", f"第{chapter_num:03d}章.md")
    
    if not os.path.exists(chapter_file):
        raise HTTPException(status_code=404, detail="Chapter not found")
    
    # 读取原文
    with open(chapter_file, "r", encoding="utf-8") as f:
        original = f.read()
    
    # 创建版本备份
    version_dir = os.path.join(project_dir, "版本记录", f"卷{volume}", f"第{chapter_num:03d}章")
    os.makedirs(version_dir, exist_ok=True)
    
    # 保存当前版本
    version_file = os.path.join(version_dir, f"v_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md")
    with open(version_file, "w", encoding="utf-8") as f:
        f.write(original)
    
    # 应用修改（将原文替换为建议内容）
    new_content = original.replace(request.original_text, request.suggestion)
    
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
        "volume": volume,
        "chapter": chapter_num,
        "action": "apply_suggestion",
        "original": request.original_text[:100] + "..." if len(request.original_text) > 100 else request.original_text,
        "suggested": request.suggestion[:100] + "..." if len(request.suggestion) > 100 else request.suggestion,
        "reason": request.reason,
        "user": user.get("username", "unknown")
    })
    
    with open(log_file, "w", encoding="utf-8") as f:
        json.dump(logs, f, ensure_ascii=False, indent=2)
    
    # 写入修改后的内容
    with open(chapter_file, "w", encoding="utf-8") as f:
        f.write(new_content)
    
    return {
        "success": True,
        "message": "建议已应用",
        "chapter_id": request.chapter_id
    }


# ============== 版本历史 API ==============

@app.get("/projects/{project_id}/chapters/{volume}/{chapter}/versions")
async def list_chapter_versions(project_id: str, volume: int, chapter: int, user: dict = Depends(require_auth)):
    """获取章节版本列表"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    version_dir = os.path.join(project_dir, "版本记录", f"卷{volume}", f"第{chapter:03d}章")
    
    if not os.path.exists(version_dir):
        return {"versions": []}
    
    versions = []
    for filename in sorted(os.listdir(version_dir), reverse=True):
        if filename.endswith('.md'):
            filepath = os.path.join(version_dir, filename)
            version_id = filename.replace('.md', '')
            stat = os.stat(filepath)
            
            # 读取版本摘要
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()
            
            # 提取字数
            word_count = len(content)
            
            # 提取标题
            title = f"第{chapter}章"
            title_match = re.search(r'\*\*标题\*\*[：:]\s*([^\n]+)', content)
            if title_match:
                title = title_match.group(1).strip()
            
            versions.append({
                "version_id": version_id,
                "filename": filename,
                "created_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                "word_count": word_count,
                "title": title
            })
    
    return {"versions": versions}


@app.get("/projects/{project_id}/chapters/{volume}/{chapter}/versions/{version_id}")
async def get_chapter_version(project_id: str, volume: int, chapter: int, version_id: str, user: dict = Depends(require_auth)):
    """获取指定版本内容"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    version_file = os.path.join(project_dir, "版本记录", f"卷{volume}", f"第{chapter:03d}章", f"{request.version_id}.md")
    
    if not os.path.exists(version_file):
        raise HTTPException(status_code=404, detail="Version not found")
    
    with open(version_file, "r", encoding="utf-8") as f:
        content = f.read()
    
    return {
        "success": True,
        "version_id": version_id,
        "volume": volume,
        "chapter": chapter,
        "content": content,
        "word_count": len(content)
    }


class VersionRestoreRequest(BaseModel):
    """版本恢复请求"""
    version_id: str


@app.post("/projects/{project_id}/chapters/{volume}/{chapter}/versions/restore")
async def restore_chapter_version(project_id: str, volume: int, chapter: int, request: VersionRestoreRequest, user: dict = Depends(require_auth)):
    """从指定版本恢复"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 获取当前版本（备份）
    current_file = os.path.join(project_dir, "章节", f"卷{volume}", f"第{chapter:03d}章.md")
    if os.path.exists(current_file):
        version_dir = os.path.join(project_dir, "版本记录", f"卷{volume}", f"第{chapter:03d}章")
        os.makedirs(version_dir, exist_ok=True)
        
        with open(current_file, "r", encoding="utf-8") as f:
            backup_content = f.read()
        
        backup_file = os.path.join(version_dir, f"v_{datetime.now().strftime('%Y%m%d_%H%M%S')}_backup.md")
        with open(backup_file, "w", encoding="utf-8") as f:
            f.write(backup_content)
    
    # 读取要恢复的版本
    version_file = os.path.join(project_dir, "版本记录", f"卷{volume}", f"第{chapter:03d}章", f"{request.version_id}.md")
    if not os.path.exists(version_file):
        raise HTTPException(status_code=404, detail="Version not found")
    
    with open(version_file, "r", encoding="utf-8") as f:
        restore_content = f.read()
    
    # 恢复内容
    with open(current_file, "w", encoding="utf-8") as f:
        f.write(restore_content)
    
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
        "volume": volume,
        "chapter": chapter,
        "action": "restore_version",
        "version_id": request.version_id,
        "user": user.get("username", "unknown")
    })
    
    with open(log_file, "w", encoding="utf-8") as f:
        json.dump(logs, f, ensure_ascii=False, indent=2)
    
    return {
        "success": True,
        "message": f"已恢复到版本 {request.version_id}",
        "chapter_id": f"{volume}-{chapter}"
    }


# ============== 修改记录 API ==============

@app.get("/projects/{project_id}/chapters/{volume}/{chapter}/logs")
async def get_chapter_logs(project_id: str, volume: int, chapter: int, user: dict = Depends(require_auth)):
    """获取章节修改记录"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    log_file = os.path.join(project_dir, "修改记录", "modifications.json")
    
    if not os.path.exists(log_file):
        return {"logs": []}
    
    with open(log_file, "r", encoding="utf-8") as f:
        all_logs = json.load(f)
    
    # 过滤当前章节的记录
    chapter_logs = [log for log in all_logs if log.get("volume") == volume and log.get("chapter") == chapter]
    
    return {"logs": chapter_logs}


@app.get("/projects/{project_id}/logs")
async def get_all_logs(project_id: str, user: dict = Depends(require_auth)):
    """获取项目所有修改记录"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    log_file = os.path.join(project_dir, "修改记录", "modifications.json")
    
    if not os.path.exists(log_file):
        return {"logs": []}
    
    with open(log_file, "r", encoding="utf-8") as f:
        logs = json.load(f)
    
    return {"logs": logs}


# ============== 章节审核 API ==============

class ChapterReviewRequest(BaseModel):
    """章节审核请求"""
    volume: int
    chapter: int
    review_type: str = "all"  # all, character, plot, style, consistency


@app.post("/projects/{project_id}/chapter-review")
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
            
            # 保存审核记录
            review_dir = os.path.join(project_dir, "审核记录")
            os.makedirs(review_dir, exist_ok=True)
            review_file = os.path.join(review_dir, f"卷{request.volume}_第{request.chapter:03d}章_{request.review_type}.json")
            
            with open(review_file, "w", encoding="utf-8") as f:
                json.dump({
                    "volume": request.volume,
                    "chapter": request.chapter,
                    "review_type": request.review_type,
                    "review_time": datetime.now().isoformat(),
                    **review_data
                }, f, ensure_ascii=False, indent=2)
            
            return {
                "success": True,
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


@app.post("/projects/{project_id}/chapter-fix")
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


# ============== 记忆系统 API ==============

class UserPreferences(BaseModel):
    """用户偏好设置"""
    theme: Optional[str] = "system"  # light, dark, system
    language: Optional[str] = "zh-CN"
    auto_review: Optional[bool] = False  # 自动审核开关
    review_threshold: Optional[int] = 80  # 自动审核阈值
    preferred_agent: Optional[str] = "笔墨"  # 偏好的AI Agent
    writing_style: Optional[str] = "自然流畅"  # 写作风格偏好
    notification_settings: Optional[Dict[str, bool]] = None  # 通知设置
    shortcut_keys: Optional[Dict[str, str]] = None  # 快捷键设置


class ConversationMessage(BaseModel):
    """对话消息"""
    role: str  # user, assistant, system
    content: str
    timestamp: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


@app.get("/users/me/preferences")
async def get_user_preferences(user: dict = Depends(require_auth)):
    """获取当前用户偏好设置"""
    user_id = user.get("id")
    if not user_id:
        raise HTTPException(status_code=400, detail="Invalid user")
    
    prefs_dir = "./data/user_preferences"
    os.makedirs(prefs_dir, exist_ok=True)
    
    prefs_file = os.path.join(prefs_dir, f"{user_id}_preferences.json")
    
    if not os.path.exists(prefs_file):
        # 返回默认偏好
        default_prefs = UserPreferences().model_dump()
        return {"success": True, "preferences": default_prefs}
    
    with open(prefs_file, "r", encoding="utf-8") as f:
        preferences = json.load(f)
    
    return {"success": True, "preferences": preferences}


@app.put("/users/me/preferences")
async def update_user_preferences(request: UserPreferences, user: dict = Depends(require_auth)):
    """更新用户偏好设置"""
    user_id = user.get("id")
    if not user_id:
        raise HTTPException(status_code=400, detail="Invalid user")
    
    prefs_dir = "./data/user_preferences"
    os.makedirs(prefs_dir, exist_ok=True)
    
    prefs_file = os.path.join(prefs_dir, f"{user_id}_preferences.json")
    
    # 合并更新
    current_prefs = {}
    if os.path.exists(prefs_file):
        with open(prefs_file, "r", encoding="utf-8") as f:
            current_prefs = json.load(f)
    
    new_prefs = request.model_dump(exclude_none=True)
    current_prefs.update(new_prefs)
    
    with open(prefs_file, "w", encoding="utf-8") as f:
        json.dump(current_prefs, f, ensure_ascii=False, indent=2)
    
    return {"success": True, "preferences": current_prefs}


@app.get("/projects/{project_id}/conversation-history")
async def get_conversation_history(project_id: str, limit: int = 50, offset: int = 0, user: dict = Depends(require_auth)):
    """获取项目对话历史"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    history_file = os.path.join(project_dir, "对话记录", "history.json")
    
    if not os.path.exists(history_file):
        return {"success": True, "messages": [], "total": 0}
    
    with open(history_file, "r", encoding="utf-8") as f:
        all_messages = json.load(f)
    
    total = len(all_messages)
    messages = all_messages[offset:offset + limit]
    
    return {
        "success": True,
        "messages": messages,
        "total": total,
        "limit": limit,
        "offset": offset
    }


@app.post("/projects/{project_id}/conversation-history")
async def save_conversation_message(project_id: str, message: ConversationMessage, user: dict = Depends(require_auth)):
    """保存对话消息到历史"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    history_dir = os.path.join(project_dir, "对话记录")
    os.makedirs(history_dir, exist_ok=True)
    
    history_file = os.path.join(history_dir, "history.json")
    
    messages = []
    if os.path.exists(history_file):
        with open(history_file, "r", encoding="utf-8") as f:
            messages = json.load(f)
    
    # 添加新消息
    new_msg = message.model_dump()
    if not new_msg.get("timestamp"):
        new_msg["timestamp"] = datetime.now().isoformat()
    
    messages.append(new_msg)
    
    # 保留最近1000条消息
    if len(messages) > 1000:
        messages = messages[-1000:]
    
    with open(history_file, "w", encoding="utf-8") as f:
        json.dump(messages, f, ensure_ascii=False, indent=2)
    
    return {"success": True, "message_count": len(messages)}


@app.delete("/projects/{project_id}/conversation-history")
async def clear_conversation_history(project_id: str, user: dict = Depends(require_auth)):
    """清除项目对话历史"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    history_file = os.path.join(project_dir, "对话记录", "history.json")
    
    if os.path.exists(history_file):
        # 先备份
        backup_file = os.path.join(project_dir, "对话记录", f"history_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        with open(history_file, "r", encoding="utf-8") as f:
            content = f.read()
        with open(backup_file, "w", encoding="utf-8") as f:
            f.write(content)
        
        # 清空
        with open(history_file, "w", encoding="utf-8") as f:
            json.dump([], f)
    
    return {"success": True, "message": "对话历史已清除"}


@app.get("/projects/{project_id}/team-memory")
async def get_team_memory(project_id: str, user: dict = Depends(require_auth)):
    """获取团队记忆（共享上下文）"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    memory_file = os.path.join(project_dir, "团队记忆", "memory.json")
    
    if not os.path.exists(memory_file):
        return {"success": True, "memory": [], "summary": ""}
    
    with open(memory_file, "r", encoding="utf-8") as f:
        memory_data = json.load(f)
    
    return {
        "success": True,
        "memory": memory_data.get("entries", []),
        "summary": memory_data.get("summary", ""),
        "last_updated": memory_data.get("last_updated")
    }


@app.post("/projects/{project_id}/team-memory")
async def add_team_memory(project_id: str, entry: Dict[str, Any], user: dict = Depends(require_auth)):
    """添加团队记忆条目"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    memory_dir = os.path.join(project_dir, "团队记忆")
    os.makedirs(memory_dir, exist_ok=True)
    
    memory_file = os.path.join(memory_dir, "memory.json")
    
    memory_data = {"entries": [], "summary": "", "last_updated": None}
    if os.path.exists(memory_file):
        with open(memory_file, "r", encoding="utf-8") as f:
            memory_data = json.load(f)
    
    # 添加新条目
    new_entry = {
        "id": f"mem_{len(memory_data['entries']) + 1}",
        "content": entry.get("content", ""),
        "type": entry.get("type", "note"),  # note, decision, context, reminder
        "created_by": user.get("username", "unknown"),
        "created_at": datetime.now().isoformat(),
        "tags": entry.get("tags", []),
        "pinned": entry.get("pinned", False)
    }
    
    memory_data["entries"].append(new_entry)
    memory_data["last_updated"] = datetime.now().isoformat()
    
    with open(memory_file, "w", encoding="utf-8") as f:
        json.dump(memory_data, f, ensure_ascii=False, indent=2)
    
    return {"success": True, "entry": new_entry}


@app.delete("/projects/{project_id}/team-memory/{memory_id}")
async def delete_team_memory(project_id: str, memory_id: str, user: dict = Depends(require_auth)):
    """删除团队记忆条目"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    memory_file = os.path.join(project_dir, "团队记忆", "memory.json")
    
    if not os.path.exists(memory_file):
        raise HTTPException(status_code=404, detail="Memory not found")
    
    with open(memory_file, "r", encoding="utf-8") as f:
        memory_data = json.load(f)
    
    original_count = len(memory_data["entries"])
    memory_data["entries"] = [
        e for e in memory_data["entries"] if e.get("id") != memory_id
    ]
    
    if len(memory_data["entries"]) == original_count:
        raise HTTPException(status_code=404, detail="Memory entry not found")
    
    memory_data["last_updated"] = datetime.now().isoformat()
    
    with open(memory_file, "w", encoding="utf-8") as f:
        json.dump(memory_data, f, ensure_ascii=False, indent=2)
    
    return {"success": True, "message": "记忆已删除"}


# ============== 版本清理 API ==============

class VersionCleanupRequest(BaseModel):
    """版本清理请求"""
    volume: Optional[int] = None
    chapter: Optional[int] = None
    keep_count: int = 10  # 保留最近N个版本
    before_date: Optional[str] = None  # 只清理此日期之前的版本


@app.post("/projects/{project_id}/chapters/{volume}/{chapter}/versions/cleanup")
async def cleanup_chapter_versions(
    project_id: str,
    volume: int,
    chapter: int,
    request: VersionCleanupRequest,
    user: dict = Depends(require_auth)
):
    """清理章节旧版本"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    version_dir = os.path.join(project_dir, "版本记录", f"卷{volume}", f"第{chapter:03d}章")
    
    if not os.path.exists(version_dir):
        return {"success": True, "deleted": 0, "message": "没有版本文件"}
    
    # 获取所有版本文件
    files = sorted(
        [f for f in os.listdir(version_dir) if f.endswith('.md')],
        key=lambda x: os.path.getmtime(os.path.join(version_dir, x)),
        reverse=True
    )
    
    deleted_count = 0
    
    # 保留最近N个版本
    files_to_keep = set(files[:request.keep_count])
    
    # 检查日期过滤
    before_dt = None
    if request.before_date:
        try:
            before_dt = datetime.fromisoformat(request.before_date)
        except:
            pass
    
    # 删除旧版本
    for filename in files:
        if filename in files_to_keep:
            continue
        
        if before_dt:
            filepath = os.path.join(version_dir, filename)
            mtime = datetime.fromtimestamp(os.path.getmtime(filepath))
            if mtime > before_dt:
                continue
        
        filepath = os.path.join(version_dir, filename)
        try:
            os.remove(filepath)
            deleted_count += 1
        except Exception as e:
            print(f"Failed to delete {filepath}: {e}")
    
    return {
        "success": True,
        "deleted": deleted_count,
        "kept": len(files_to_keep),
        "total_before": len(files)
    }


# ============== Agnes 媒体生成（图像 / 视频） ==============

class GenerateImageRequest(BaseModel):
    """Agnes 图像生成请求（默认 agnes-image-2.5-flash，多图合成自动切 2.1-flash）"""
    prompt: str
    size: str = "2K"                 # 1K/2K/3K/4K
    ratio: str = "1:1"              # 1:1、3:4、16:9、9:16 等
    image: Optional[List[str]] = None  # 参考图（公网 URL 或 Data URI），用于图生图/多图合成
    return_base64: bool = False     # True 时返回 b64_json 而非 URL
    response_format: Optional[str] = None  # "url" / "b64_json"
    model: Optional[str] = None     # 显式指定图像模型；缺省按 image 数量自动选择


class GenerateVideoRequest(BaseModel):
    """Agnes 视频生成请求（agnes-video-2.5-flash，异步任务）"""
    prompt: str
    mode: str = "text"              # text / keyframe / reference
    seconds: str = "5"              # "4"~"12"
    aspect_ratio: str = "16:9"
    seed: Optional[int] = None
    first_frame: Optional[str] = None  # keyframe 模式
    last_frame: Optional[str] = None   # keyframe 模式
    images: Optional[List[str]] = None  # reference 模式（≤5）
    audios: Optional[List[str]] = None  # reference 模式（≤3）


@app.post("/projects/{project_id}/generate-image")
async def generate_image(
    project_id: str,
    request: GenerateImageRequest,
    user: dict = Depends(require_auth),
):
    """调用 Agnes 图像模型生成 / 编辑图片（同步）。"""
    _validate_project_id(project_id)
    if not media_generator.configured:
        raise HTTPException(status_code=400, detail="AGNES_API_KEY 未配置，无法生成图像")
    try:
        result = await media_generator.generate_image(
            prompt=request.prompt,
            size=request.size,
            ratio=request.ratio,
            image=request.image,
            return_base64=request.return_base64,
            response_format=request.response_format,
            model=request.model,
        )
    except MediaError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return {"success": True, **result}


@app.post("/projects/{project_id}/generate-video")
async def generate_video(
    project_id: str,
    request: GenerateVideoRequest,
    user: dict = Depends(require_auth),
):
    """创建 Agnes 视频生成任务（异步）。返回 video_id，随后轮询查询接口取结果。"""
    _validate_project_id(project_id)
    if not media_generator.configured:
        raise HTTPException(status_code=400, detail="AGNES_API_KEY 未配置，无法生成视频")
    try:
        result = await media_generator.create_video(
            prompt=request.prompt,
            mode=request.mode,
            seconds=request.seconds,
            aspect_ratio=request.aspect_ratio,
            seed=request.seed,
            first_frame=request.first_frame,
            last_frame=request.last_frame,
            images=request.images,
            audios=request.audios,
        )
    except MediaError as e:
        raise HTTPException(status_code=502, detail=str(e))

    video_id = result.get("video_id")
    resp = {"success": True, **result}
    if video_id:
        resp["poll_path"] = f"/projects/{project_id}/video-status/{video_id}"
    return resp


@app.get("/projects/{project_id}/video-status/{video_id}")
async def video_status(
    project_id: str,
    video_id: str,
    user: dict = Depends(require_auth),
):
    """查询 Agnes 视频任务状态；status=completed 时返回视频 URL。"""
    _validate_project_id(project_id)
    if not media_generator.configured:
        raise HTTPException(status_code=400, detail="AGNES_API_KEY 未配置")
    try:
        result = await media_generator.get_video_status(video_id)
    except MediaError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return {"success": True, **result}


# ============== 启动配置 ==============

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)