# -*- coding: utf-8 -*-
"""
OpenNovel 配置中心
集中管理所有配置项
"""
import os
from pathlib import Path
from typing import Dict, Any

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent

# 数据目录（可通过环境变量迁移到同步盘之外，避免 SQLite WAL / 项目文件被网盘并发同步损坏）
#   OPENNOVEL_DATA_DIR     默认 <项目根>/data
#   OPENNOVEL_PROJECTS_DIR 默认 <项目根>/projects
DATA_DIR = Path(os.getenv("OPENNOVEL_DATA_DIR") or (PROJECT_ROOT / "data"))
PROJECTS_DIR = Path(os.getenv("OPENNOVEL_PROJECTS_DIR") or (PROJECT_ROOT / "projects"))

# API 配置
API_HOST = os.getenv("API_HOST", "127.0.0.1")
# 统一端口：start_backend.bat / README / 前端默认值均使用 8003
API_PORT = int(os.getenv("API_PORT", "8003"))
API_DEBUG = os.getenv("API_DEBUG", "true").lower() == "true"

# CORS 配置
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:3001").split(",")

# 认证配置
TOKEN_EXPIRE_HOURS = 24 * 7  # 7天
PASSWORD_HASH_ROUNDS = 12

# 项目配置
PROJECT_DATA_DIR = DATA_DIR / "projects"
PROJECT_MAX_NAME_LENGTH = 64
PROJECT_ID_PATTERN = r'^[a-zA-Z0-9_-]{1,64}$'

# 工作流配置
WORKFLOW_PHASES = [
    "构思", "书名", "世界观", "角色", "大纲", "写作", "审核"
]
PHASE_ORDER = {
    "构思": 0,
    "书名": 1,
    "世界观": 2,
    "角色": 3,
    "大纲": 4,
    "写作": 5,
    "审核": 6
}

# 模型配置
CONFIG_PATH = PROJECT_ROOT / "config" / "agent-config.json"
MODEL_PROVIDERS = ["openai", "deepseek", "anthropic", "google", "nvidia"]
DEFAULT_MODEL = "gpt-4o"

# 文件配置
MAX_UPLOAD_SIZE = 10 * 1024 * 1024  # 10MB
ALLOWED_EXTENSIONS = {".txt", ".md", ".pdf", ".doc", ".docx"}
EXPORT_FORMATS = ["markdown", "txt", "epub", "pdf"]

# 对话配置
MAX_HISTORY_MESSAGES = 100
MAX_INPUT_LENGTH = 5000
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

# 分页配置
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100

# 限流配置
RATE_LIMIT_PER_MINUTE = 60
RATE_LIMIT_PER_HOUR = 1000

# 缓存配置
MEMORY_CACHE_MAX_SIZE = 100
SESSION_POOL_SIZE = 10

# 审核配置
REVIEW_TYPES = ["all", "plot", "character", "writing", "consistency"]

# 公开路径（不需要认证）
PUBLIC_PATHS = {
    "/", "/health", "/ready",
    "/auth/register", "/auth/login", "/auth/me",
    "/docs", "/openapi.json", "/redoc",
}


def get_config(key: str, default: Any = None) -> Any:
    """获取配置项"""
    return globals().get(key, default)


def load_json_config(path: Path) -> Dict[str, Any]:
    """加载 JSON 配置文件"""
    import json
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}
    except json.JSONDecodeError:
        return {}