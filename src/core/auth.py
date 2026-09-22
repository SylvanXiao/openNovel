# -*- coding: utf-8 -*-
"""
OpenNovel 用户认证模块
简单的用户认证实现（无需外部依赖）
"""
import os
import json
import hashlib
import secrets
import threading
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from dataclasses import dataclass, asdict
from pydantic import BaseModel

# 数据目录固定在项目根下，避免依赖启动时的当前工作目录
_DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data")
USERS_FILE = os.path.join(_DATA_DIR, "users.json")
TOKENS_FILE = os.path.join(_DATA_DIR, "tokens.json")
USER_PROJECTS_FILE = os.path.join(_DATA_DIR, "user_projects.json")

# 确保数据目录存在
os.makedirs(_DATA_DIR, exist_ok=True)

# Token 有效期（小时），默认 7 天，与 src/config.py TOKEN_EXPIRE_HOURS 保持一致
TOKEN_EXPIRE_HOURS = int(os.getenv("TOKEN_EXPIRE_HOURS", "168"))


# 文件锁：保护 JSON 存储的并发读写（多线程 / 多 worker 场景）
_users_lock = threading.RLock()
_tokens_lock = threading.RLock()
_projects_lock = threading.RLock()


def _atomic_write_json(path: str, obj: Any) -> None:
    """原子写 JSON：先写临时文件再替换，避免写一半崩溃损坏数据"""
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, path)


@dataclass
class User:
    """用户模型"""
    id: str
    username: str
    password_hash: str
    email: Optional[str] = None
    created_at: str = ""
    role: str = "user"  # user 或 admin
    
    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()
    
    def model_dump(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "created_at": self.created_at,
            "role": self.role
        }
    
    def is_admin(self) -> bool:
        return self.role == "admin"


class UserRegister(BaseModel):
    """用户注册请求"""
    username: str
    password: str
    email: Optional[str] = None


class UserLogin(BaseModel):
    """用户登录请求"""
    username: str
    password: str


def _hash_password(password: str) -> str:
    """密码哈希 - 使用 bcrypt 自动生成 salt"""
    import bcrypt
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def _verify_password(password: str, hashed: str) -> bool:
    """验证密码 - 支持 bcrypt 和旧 SHA256 格式"""
    import bcrypt
    
    # 尝试 bcrypt 验证
    if hashed.startswith('$2b$') or hashed.startswith('$2a$'):
        try:
            return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))
        except Exception:
            return False
    
    # 兼容旧 SHA256 格式 (不推荐，但保留以支持旧用户)
    sha256_hash = hashlib.sha256(password.encode('utf-8')).hexdigest()
    return secrets.compare_digest(sha256_hash, hashed)


def _generate_token() -> str:
    """生成随机 token"""
    return secrets.token_hex(32)


def _load_users() -> Dict[str, User]:
    """加载用户数据"""
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return {k: User(**v) for k, v in data.items()}
    return {}


def _save_users(users: Dict[str, User]):
    """保存用户数据（原子写）"""
    with _users_lock:
        _atomic_write_json(USERS_FILE, {k: asdict(v) for k, v in users.items()})


def _load_tokens() -> Dict[str, Dict[str, str]]:
    """加载 token 映射

    新格式: {token: {"user_id": ..., "expires_at": ISO时间}}
    旧格式: {token: user_id字符串}，加载时自动迁移并赋予一个完整有效期
    """
    if os.path.exists(TOKENS_FILE):
        with open(TOKENS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        migrated = {}
        now = datetime.now()
        for token, value in data.items():
            if isinstance(value, dict):
                migrated[token] = value
            else:
                # 旧格式：token -> user_id，从迁移时刻起算一个完整有效期
                migrated[token] = {
                    "user_id": value,
                    "expires_at": (now + timedelta(hours=TOKEN_EXPIRE_HOURS)).isoformat()
                }
        return migrated
    return {}


def _save_tokens(tokens: Dict[str, Dict[str, str]]):
    """保存 token 映射（原子写）"""
    with _tokens_lock:
        _atomic_write_json(TOKENS_FILE, tokens)


# 内存缓存
_users_cache: Dict[str, User] = {}
_tokens_cache: Dict[str, Dict[str, str]] = {}  # token -> {"user_id", "expires_at"}


def _get_users() -> Dict[str, User]:
    """获取用户缓存"""
    global _users_cache
    if not _users_cache:
        _users_cache = _load_users()
    return _users_cache


def _get_tokens() -> Dict[str, Dict[str, str]]:
    """获取 token 缓存"""
    global _tokens_cache
    if not _tokens_cache:
        _tokens_cache = _load_tokens()
    return _tokens_cache


def _issue_token(user_id: str) -> str:
    """生成并保存带过期时间的 token"""
    token = _generate_token()
    tokens = _get_tokens()
    tokens[token] = {
        "user_id": user_id,
        "expires_at": (datetime.now() + timedelta(hours=TOKEN_EXPIRE_HOURS)).isoformat()
    }
    _save_tokens(tokens)
    return token


def register_user(username: str, password: str, email: Optional[str] = None) -> Dict[str, Any]:
    """注册用户"""
    users = _get_users()
    
    # 检查用户名是否已存在
    for user in users.values():
        if user.username == username:
            return {"success": False, "error": "用户名已存在"}
    
    # 创建新用户
    user_id = secrets.token_hex(8)
    user = User(
        id=user_id,
        username=username,
        password_hash=_hash_password(password),
        email=email,
        created_at=datetime.now().isoformat()
    )
    
    users[user_id] = user
    _save_users(users)
    
    # 生成 token（带过期时间）
    token = _issue_token(user_id)
    
    return {
        "success": True,
        "user": user.model_dump(),
        "token": token
    }


def login_user(username: str, password: str) -> Dict[str, Any]:
    """用户登录"""
    users = _get_users()
    
    # 查找用户
    user = None
    for u in users.values():
        if u.username == username:
            user = u
            break
    
    if not user:
        return {"success": False, "error": "用户名或密码错误"}
    
    # 验证密码 - 支持 bcrypt 和旧版 SHA-256（自动迁移）
    password_valid = False
    try:
        import bcrypt
        if user.password_hash.startswith('$2'):
            # bcrypt 格式
            password_valid = bcrypt.checkpw(password.encode('utf-8'), user.password_hash.encode('utf-8'))
        else:
            # 旧版 SHA-256 格式，尝试迁移
            if user.password_hash == hashlib.sha256(password.encode()).hexdigest():
                password_valid = True
                # 自动迁移为 bcrypt
                user.password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
                users[user.id] = user
                _save_users(users)
    except ImportError:
        # 没有 bcrypt，回退到 SHA-256
        password_valid = user.password_hash == hashlib.sha256(password.encode()).hexdigest()
    except Exception:
        password_valid = False
    
    if not password_valid:
        return {"success": False, "error": "用户名或密码错误"}
    
    # 生成 token（带过期时间）
    token = _issue_token(user.id)
    
    return {
        "success": True,
        "user": user.model_dump(),
        "token": token
    }


def get_user_by_token(token: str) -> Optional[User]:
    """根据 token 获取用户（校验过期时间，过期 token 惰性清除）"""
    tokens = _get_tokens()
    users = _get_users()
    
    entry = tokens.get(token)
    if not entry:
        return None
    
    # 兼容旧格式（entry 直接是 user_id 字符串）
    user_id = entry.get("user_id") if isinstance(entry, dict) else entry
    if not user_id:
        return None
    
    # 校验过期时间
    expires_at = entry.get("expires_at") if isinstance(entry, dict) else None
    if expires_at:
        try:
            if datetime.now() > datetime.fromisoformat(expires_at):
                del tokens[token]
                _save_tokens(tokens)
                return None
        except (ValueError, TypeError):
            # 过期时间格式异常视为无效 token
            del tokens[token]
            _save_tokens(tokens)
            return None
    
    return users.get(user_id)


def add_project_to_user(user_id: str, project_id: str) -> bool:
    """将项目关联到用户"""
    # 简单实现：存储用户-项目映射（读改写整体加锁，防止并发覆盖）
    mapping_file = USER_PROJECTS_FILE
    
    with _projects_lock:
        mapping = {}
        if os.path.exists(mapping_file):
            with open(mapping_file, "r", encoding="utf-8") as f:
                mapping = json.load(f)
        
        if user_id not in mapping:
            mapping[user_id] = []
        
        if project_id not in mapping[user_id]:
            mapping[user_id].append(project_id)
        
        _atomic_write_json(mapping_file, mapping)
    
    return True


def get_user_projects(user_id: str) -> list:
    """获取用户的项目列表"""
    mapping_file = USER_PROJECTS_FILE
    
    with _projects_lock:
        if os.path.exists(mapping_file):
            with open(mapping_file, "r", encoding="utf-8") as f:
                mapping = json.load(f)
                return mapping.get(user_id, [])
    
    return []