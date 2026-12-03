# -*- coding: utf-8 -*-
"""
OpenNovel 用户认证模块
简单的用户认证实现（无需外部依赖）
"""
import os
import re
import hashlib
import secrets
import threading
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from dataclasses import dataclass, asdict
from pydantic import BaseModel

# 数据目录：默认项目根下 data/，可用 OPENNOVEL_DATA_DIR 迁移到同步盘之外
from src.config import DATA_DIR as _CONFIG_DATA_DIR

_DATA_DIR = str(_CONFIG_DATA_DIR)
USERS_FILE = os.path.join(_DATA_DIR, "users.json")
TOKENS_FILE = os.path.join(_DATA_DIR, "tokens.json")
USER_PROJECTS_FILE = os.path.join(_DATA_DIR, "user_projects.json")

# 确保数据目录存在
os.makedirs(_DATA_DIR, exist_ok=True)

# Token 有效期（小时），默认 7 天，与 src/config.py TOKEN_EXPIRE_HOURS 保持一致
def _env_int(name: str, default: int, minimum: int = 1) -> int:
    """读取正整数环境变量，非法值回退默认，避免配置错误导致进程启动失败。"""
    try:
        return max(minimum, int(os.getenv(name, str(default))))
    except (TypeError, ValueError):
        return default


TOKEN_EXPIRE_HOURS = _env_int("TOKEN_EXPIRE_HOURS", 168)
# 单用户最多保留的有效 token 数；超出时淘汰最旧签发，避免每次登录无限堆积
TOKEN_MAX_PER_USER = _env_int("TOKEN_MAX_PER_USER", 5)

# 注册模式：invite=仅邀请码（默认）/ open=开放注册 / closed=关闭注册
_VALID_REGISTRATION_MODES = {"invite", "open", "closed"}
REGISTRATION_MODE = (
    os.getenv("REGISTRATION_MODE")
    or os.getenv("OPENNOVEL_REGISTRATION_MODE")
    or "invite"
).strip().lower()
if REGISTRATION_MODE not in _VALID_REGISTRATION_MODES:
    REGISTRATION_MODE = "invite"


def registration_mode() -> str:
    """当前注册模式（模块级常量，测试可 monkeypatch）。"""
    return REGISTRATION_MODE


# 文件锁：保护存储并发读写（多线程 / 多 worker 场景）
_users_lock = threading.RLock()
_tokens_lock = threading.RLock()
_projects_lock = threading.RLock()

# SQLite 存储层（users/tokens/user_projects），首次使用自动从旧 JSON 迁移
from src.core import user_store
user_store.init_db()

# 启动时清理已过期 token 并收敛单用户上限（单行删除替代早期的全表重写）
try:
    now_iso = datetime.now().isoformat()
    user_store.prune_all_users_tokens(TOKEN_MAX_PER_USER, now_iso)
except Exception:
    pass


@dataclass
class User:
    """用户模型"""
    id: str
    username: str
    password_hash: str
    email: Optional[str] = None
    created_at: str = ""
    role: str = "user"  # user 或 admin
    agent_policy: str = "balanced"  # 对话自动调用三档：auto / balanced（默认）/ confirm
    
    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()
        if self.agent_policy not in ("auto", "balanced", "confirm"):
            self.agent_policy = "balanced"
    
    def model_dump(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "created_at": self.created_at,
            "role": self.role,
            "agent_policy": self.agent_policy,
        }
    
    def is_admin(self) -> bool:
        return self.role == "admin"


class UserRegister(BaseModel):
    """用户注册请求"""
    username: str
    password: str
    email: Optional[str] = None
    invite_code: Optional[str] = None


class UserLogin(BaseModel):
    """用户登录请求"""
    username: str
    password: str


# 商用加固（v1.55）：注册规则 + 登录失败限流
USERNAME_RE = re.compile(r"^[a-zA-Z0-9_\u4e00-\u9fa5]{3,20}$")
LOGIN_MAX_FAILS = 5          # 连续失败上限
LOGIN_WINDOW_SEC = 15 * 60   # 窗口（秒）
_login_failures: Dict[str, list] = {}   # username -> [失败时间戳]
_login_lock = threading.Lock()


def validate_register_input(username: str, password: str, email: Optional[str] = None) -> Optional[str]:
    """返回错误信息；通过返回 None。"""
    if not USERNAME_RE.match(username or ""):
        return "用户名需为 3-20 位字母、数字、下划线或中文"
    if len(password or "") < 8:
        return "密码至少 8 位"
    if not (any(c.isalpha() for c in password) and any(c.isdigit() for c in password)):
        return "密码需同时包含字母和数字"
    if email and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        return "邮箱格式不正确"
    return None


def _check_login_ratelimit(username: str) -> Optional[str]:
    """登录限流：窗口内失败 >= LOGIN_MAX_FAILS 则拒绝。"""
    import time as _time
    now = _time.time()
    with _login_lock:
        fails = [t for t in _login_failures.get(username, []) if now - t < LOGIN_WINDOW_SEC]
        if len(fails) >= LOGIN_MAX_FAILS:
            return f"失败次数过多，请 {LOGIN_WINDOW_SEC // 60} 分钟后再试"
        _login_failures[username] = fails
    return None


def _record_login_failure(username: str) -> None:
    import time as _time
    with _login_lock:
        _login_failures.setdefault(username, []).append(_time.time())


def _clear_login_failures(username: str) -> None:
    with _login_lock:
        _login_failures.pop(username, None)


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
    """加载用户数据（SQLite）"""
    data = user_store.load_users()
    return {k: User(**v) for k, v in data.items()}


def _save_users(users: Dict[str, User]):
    """保存用户数据（SQLite upsert，批量/兼容路径）"""
    with _users_lock:
        user_store.save_users({k: asdict(v) for k, v in users.items()})


def _save_user(user: User):
    """只写单个用户（注册、密码哈希迁移走这条路径，避免全量写回）"""
    with _users_lock:
        user_store.upsert_user(asdict(user))


def _load_tokens() -> Dict[str, Dict[str, str]]:
    """加载 token 映射（SQLite）"""
    return user_store.load_tokens()


def _save_tokens(tokens: Dict[str, Dict[str, str]]):
    """全量写回 token 映射（仅保留兼容，签发/吊销不再走全表重写）"""
    with _tokens_lock:
        user_store.save_tokens(tokens)


# 无进程内缓存：用户与 token 均以 SQLite 为唯一权威，多进程/多 worker 天然一致
def _get_users() -> Dict[str, User]:
    """每次从数据库读取用户（保留函数名以兼容既有调用）"""
    return _load_users()


def _get_tokens() -> Dict[str, Dict[str, str]]:
    """每次从数据库读取 token（保留函数名以兼容既有调用）"""
    return _load_tokens()


def _issue_token(user_id: str) -> str:
    """生成并保存带过期时间的 token（单行插入），并收敛该用户的历史 token。"""
    now = datetime.now()
    token = _generate_token()
    expires_at = (now + timedelta(hours=TOKEN_EXPIRE_HOURS)).isoformat()
    user_store.insert_token(token, user_id, expires_at, now.isoformat())
    user_store.prune_user_tokens(user_id, TOKEN_MAX_PER_USER, now.isoformat())
    return token


def register_user(username: str, password: str, email: Optional[str] = None,
                  invite_code: Optional[str] = None) -> Dict[str, Any]:
    """注册用户（v1.56：按 REGISTRATION_MODE 控制入口，邀请码一码一用）"""
    err = validate_register_input(username, password, email)
    if err:
        return {"success": False, "error": err}

    users = _get_users()
    # 空库引导：全新部署（含 Docker 首启）既没有管理员，也没有邀请码来源。
    # 首个注册用户直接成为 admin，之后按 REGISTRATION_MODE 正常收紧。
    bootstrap = len(users) == 0

    mode = registration_mode()
    if mode == "closed" and not bootstrap:
        return {"success": False, "error": "注册已关闭，请联系管理员"}

    invitation = None
    code = (invite_code or "").strip()
    if mode == "invite" and not bootstrap:
        if not code:
            return {"success": False, "error": "需要邀请码"}
        invitation = user_store.get_invitation(code)
        state = user_store.invitation_state(invitation)
        if state == "missing":
            return {"success": False, "error": "邀请码无效"}
        if state == "revoked":
            return {"success": False, "error": "邀请码已作废"}
        if state == "used":
            return {"success": False, "error": "邀请码已被使用"}
        if state == "expired":
            return {"success": False, "error": "邀请码已过期"}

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
        created_at=datetime.now().isoformat(),
        role="admin" if bootstrap else "user",
    )

    users[user_id] = user
    _save_user(user)

    # 邀请码原子消费；并发落败时回滚刚创建的用户，避免占用用户名
    if mode == "invite" and invitation is not None:
        if not user_store.consume_invitation(code, user_id):
            user_store.delete_user(user_id)
            users.pop(user_id, None)
            return {"success": False, "error": "邀请码已被使用或已失效"}

    # 生成 token（带过期时间）
    token = _issue_token(user_id)

    return {
        "success": True,
        "user": user.model_dump(),
        "token": token
    }


def login_user(username: str, password: str) -> Dict[str, Any]:
    """用户登录（v1.55：登录失败限流）"""
    # 限流检查（失败计数达到阈值后拒绝，成功登录清零）
    rate_err = _check_login_ratelimit(username)
    if rate_err:
        return {"success": False, "error": rate_err}
    users = _get_users()
    
    # 查找用户
    user = None
    for u in users.values():
        if u.username == username:
            user = u
            break
    
    if not user:
        _record_login_failure(username)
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
                _save_user(user)
    except ImportError:
        # 没有 bcrypt，回退到 SHA-256
        password_valid = user.password_hash == hashlib.sha256(password.encode()).hexdigest()
    except Exception:
        password_valid = False
    
    if not password_valid:
        _record_login_failure(username)
        return {"success": False, "error": "用户名或密码错误"}
    
    _clear_login_failures(username)
    # 生成 token（带过期时间）
    token = _issue_token(user.id)
    
    return {
        "success": True,
        "user": user.model_dump(),
        "token": token
    }


def get_user_by_token(token: str) -> Optional[User]:
    """根据 token 获取用户（单行查库，过期 token 单行删除）"""
    if not token:
        return None

    entry = user_store.get_token(token)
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
                user_store.delete_token(token)
                return None
        except (ValueError, TypeError):
            # 过期时间格式异常视为无效 token
            user_store.delete_token(token)
            return None

    data = user_store.get_user(user_id)
    return User(**data) if data else None


def add_project_to_user(user_id: str, project_id: str) -> bool:
    """将项目关联到用户（SQLite）"""
    with _projects_lock:
        user_store.add_user_project(user_id, project_id)
    return True


def get_user_projects(user_id: str) -> list:
    """获取用户的项目列表（SQLite）"""
    with _projects_lock:
        return user_store.get_user_projects(user_id)


def refresh_token(old_token: str) -> Optional[str]:
    """令牌续期（v1.55）：校验旧 token 仍有效后签发新 token（滚动续期），返回新 token。
    旧 token 保留至自然过期（多端同时在线不被踢下线）。"""
    user = get_user_by_token(old_token)
    if not user:
        return None
    return _issue_token(user.id)
