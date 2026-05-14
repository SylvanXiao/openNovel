# -*- coding: utf-8 -*-
"""
OpenNovel 用户认证模块
简单的用户认证实现（无需外部依赖）
"""
import os
import json
import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from dataclasses import dataclass, asdict
from pydantic import BaseModel

# 用户数据存储
USERS_FILE = "data/users.json"
TOKENS_FILE = "data/tokens.json"

# 确保数据目录存在
os.makedirs("data", exist_ok=True)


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
    """保存用户数据"""
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump({k: asdict(v) for k, v in users.items()}, f, ensure_ascii=False, indent=2)


def _load_tokens() -> Dict[str, str]:
    """加载 token 映射"""
    if os.path.exists(TOKENS_FILE):
        with open(TOKENS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def _save_tokens(tokens: Dict[str, str]):
    """保存 token 映射"""
    with open(TOKENS_FILE, "w", encoding="utf-8") as f:
        json.dump(tokens, f, ensure_ascii=False, indent=2)


# 内存缓存
_users_cache: Dict[str, User] = {}
_tokens_cache: Dict[str, str] = {}  # token -> user_id


def _get_users() -> Dict[str, User]:
    """获取用户缓存"""
    global _users_cache
    if not _users_cache:
        _users_cache = _load_users()
    return _users_cache


def _get_tokens() -> Dict[str, str]:
    """获取 token 缓存"""
    global _tokens_cache
    if not _tokens_cache:
        _tokens_cache = _load_tokens()
    return _tokens_cache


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
    
    # 生成 token
    token = _generate_token()
    tokens = _get_tokens()
    tokens[token] = user_id
    _save_tokens(tokens)
    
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
        print(f"[DEBUG] Checking password for {username}")
        print(f"[DEBUG] Stored hash: {user.password_hash[:30]}...")
        print(f"[DEBUG] Hash starts with $2: {user.password_hash.startswith('$2')}")
        if user.password_hash.startswith('$2'):
            # bcrypt 格式
            password_valid = bcrypt.checkpw(password.encode('utf-8'), user.password_hash.encode('utf-8'))
            print(f"[DEBUG] bcrypt check result: {password_valid}")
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
    except Exception as e:
        print(f"[DEBUG] Password check error: {e}")
    
    if not password_valid:
        return {"success": False, "error": "用户名或密码错误"}
    
    # 生成 token
    token = _generate_token()
    tokens = _get_tokens()
    tokens[token] = user.id
    _save_tokens(tokens)
    
    return {
        "success": True,
        "user": user.model_dump(),
        "token": token
    }


def get_user_by_token(token: str) -> Optional[User]:
    """根据 token 获取用户"""
    tokens = _get_tokens()
    users = _get_users()
    
    user_id = tokens.get(token)
    if not user_id:
        return None
    
    return users.get(user_id)


def add_project_to_user(user_id: str, project_id: str) -> bool:
    """将项目关联到用户"""
    # 简单实现：存储用户-项目映射
    mapping_file = "data/user_projects.json"
    
    mapping = {}
    if os.path.exists(mapping_file):
        with open(mapping_file, "r", encoding="utf-8") as f:
            mapping = json.load(f)
    
    if user_id not in mapping:
        mapping[user_id] = []
    
    if project_id not in mapping[user_id]:
        mapping[user_id].append(project_id)
    
    with open(mapping_file, "w", encoding="utf-8") as f:
        json.dump(mapping, f, ensure_ascii=False, indent=2)
    
    return True


def get_user_projects(user_id: str) -> list:
    """获取用户的项目列表"""
    mapping_file = "data/user_projects.json"
    
    if os.path.exists(mapping_file):
        with open(mapping_file, "r", encoding="utf-8") as f:
            mapping = json.load(f)
            return mapping.get(user_id, [])
    
    return []