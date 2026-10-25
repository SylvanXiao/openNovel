"""密钥环存储模块。

目标：API Key 不再以明文形式落在项目目录（配置文件 / .env）里，
而是交给操作系统密钥环保管：

- Windows  -> 凭据管理器（WinVaultKeyring，DPAPI 用户级加密）
- macOS    -> Keychain
- Linux    -> SecretService（GNOME Keyring / KWallet）

配置文件里只保留一个引用（形如 ``@keyring:tencent``），
真实密钥由 OS 在同用户下自动解密，后台服务与定时任务无需交互即可读取。

设计原则：
1. 密钥环不可用时**静默降级**（回退环境变量 / 明文），绝不阻断启动；
2. 明文仍然是合法输入（兼容老配置），但会打告警日志；
3. 可用 ``OPENNOVEL_KEYRING=0`` 完全关闭。

用法::

    from src.core.secret_store import resolve_secret, store_secret

    store_secret("tencent", "sk-xxx")        # 写入密钥环
    key = resolve_secret("@keyring:tencent") # 读取
"""

from __future__ import annotations

import logging
import os
import re
import json
import time

logger = logging.getLogger(__name__)

SERVICE_NAME = "opennovel"
KEYRING_PREFIX = "@keyring:"
ENV_PLACEHOLDER = re.compile(r"^\$\{([A-Za-z_][A-Za-z0-9_]*)\}$")

# 引用名合法性：只允许字母数字与 - _ . ，避免把奇怪字符串写进凭据管理器
_REF_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")


def _keyring():
    """延迟导入 keyring，未安装时返回 None。"""
    try:
        import keyring  # noqa: WPS433
        return keyring
    except Exception:  # pragma: no cover - 依赖缺失
        return None


def enabled() -> bool:
    """密钥环总开关（环境变量 OPENNOVEL_KEYRING=0 可关闭）。"""
    return os.environ.get("OPENNOVEL_KEYRING", "1").strip().lower() not in ("0", "false", "no", "off")


def is_available() -> bool:
    """密钥环当前是否可用（已安装、已开启且后端可写）。"""
    if not enabled():
        return False
    kr = _keyring()
    if kr is None:
        return False
    try:
        backend = kr.get_keyring()
        # 明确不可用的后端：fail / null
        if backend.__class__.__name__ in ("FailKeyring", "NullKeyring"):
            return False
        return backend is not None
    except Exception:
        return False


def backend_name() -> str:
    """当前密钥环后端名称，用于日志与前端展示。"""
    if not enabled():
        return "disabled"
    kr = _keyring()
    if kr is None:
        return "not-installed"
    try:
        return type(kr.get_keyring()).__name__
    except Exception:
        return "unavailable"


def ref_for_env_var(var_name: str) -> str:
    """环境变量名 -> 密钥环引用名：``DEEPSEEK_API_KEY`` -> ``deepseek``。"""
    name = (var_name or "").strip().lower()
    for suffix in ("_api_key", "_key", "_token"):
        if name.endswith(suffix):
            name = name[: -len(suffix)]
            break
    return name or (var_name or "").strip().lower()


def _check_ref(ref: str) -> str:
    ref = (ref or "").strip()
    if not _REF_RE.match(ref):
        raise ValueError(f"非法的密钥环引用名：{ref!r}（仅允许字母数字与 _ - . ，最长 64 字符）")
    return ref


def store_secret(ref: str, value: str) -> bool:
    """把密钥写入系统密钥环。成功返回 True。"""
    if not value:
        return False
    ref = _check_ref(ref)
    if not is_available():
        logger.warning("密钥环不可用（后端=%s），跳过写入 %s", backend_name(), ref)
        return False
    try:
        kr = _keyring()
        kr.set_password(SERVICE_NAME, ref, value)
        logger.info("已将密钥 %s 写入系统密钥环（后端=%s）", ref, backend_name())
        return True
    except Exception as exc:  # 后端拒绝 / 无权限 / 无桌面会话
        logger.warning("写入密钥环失败（%s），%s 仍将回退到其他来源：%s", backend_name(), ref, exc)
        return False


def get_secret(ref: str) -> str | None:
    """从系统密钥环读取密钥，未找到或不可用返回 None。"""
    try:
        ref = _check_ref(ref)
    except ValueError:
        return None
    if not is_available():
        return None
    try:
        kr = _keyring()
        return kr.get_password(SERVICE_NAME, ref) or None
    except Exception as exc:
        logger.debug("读取密钥环失败（%s）：%s", ref, exc)
        return None


def delete_secret(ref: str) -> bool:
    """从系统密钥环删除密钥。"""
    try:
        ref = _check_ref(ref)
    except ValueError:
        return False
    if not is_available():
        return False
    try:
        _keyring().delete_password(SERVICE_NAME, ref)
        return True
    except Exception:
        return False


def is_keyring_ref(value: str | None) -> bool:
    """判断配置值是否为密钥环引用。"""
    return isinstance(value, str) and value.strip().startswith(KEYRING_PREFIX)


def ref_name(value: str) -> str:
    """从 ``@keyring:tencent`` 取出 ``tencent``。"""
    return value.strip()[len(KEYRING_PREFIX):].strip()


def build_ref(name: str) -> str:
    """把 ``tencent`` 变成 ``@keyring:tencent``。"""
    return f"{KEYRING_PREFIX}{_check_ref(name)}"


def protect_credentials(creds: list[dict]) -> list[dict]:
    """保存凭证前的统一处理：明文 Key 写入密钥环，配置里只留引用。

    这样即使配置文件被同步到网盘 / 误提交进 Git，也不含真实密钥。
    若密钥环不可用则原样保留明文（降级，绝不让用户丢密钥）。

    同一 provider 出现多把不同密钥时，引用名自动追加序号（tencent / tencent-2 …）。
    """
    if not creds:
        return creds

    seen: dict[str, str] = {}
    result: list[dict] = []

    for raw in creds:
        if not isinstance(raw, dict):
            result.append(raw)
            continue

        cred = dict(raw)
        key = (cred.get("api_key") or "").strip()

        # 已是引用 / 环境变量占位 / 空值 -> 原样保留
        if not key or is_keyring_ref(key) or ENV_PLACEHOLDER.match(key):
            result.append(cred)
            continue

        provider = (cred.get("provider") or "default").strip().lower() or "default"
        ref = _check_ref(provider) if _REF_RE.match(provider) else "default"
        if ref in seen and seen[ref] != key:
            idx = 2
            while f"{ref}-{idx}" in seen:
                idx += 1
            ref = f"{ref}-{idx}"
        seen[ref] = key

        if store_secret(ref, key):
            cred["api_key"] = build_ref(ref)
        else:
            logger.warning("密钥环不可用，%s 的密钥仍以明文保存在配置文件中", ref)
        result.append(cred)

    return result


def resolve_secret(value: str | None, warn_plaintext: bool = True) -> str:
    """统一解析配置里的密钥字段。

    支持三种形态：
    - ``@keyring:tencent``  -> 系统密钥环
    - ``${TOKENHUB_API_KEY}`` -> 环境变量
    - 其余                   -> 原样返回（明文，兼容老配置）

    解析失败一律返回空串，由调用方决定是否跳过该凭证。
    """
    if not value:
        return ""
    value = value.strip()
    if not value:
        return ""

    if is_keyring_ref(value):
        secret = get_secret(ref_name(value))
        if secret:
            return secret
        logger.warning("密钥环中未找到 %s，该凭证将不可用（后端=%s）", value, backend_name())
        return ""

    m = ENV_PLACEHOLDER.match(value)
    if m:
        var = m.group(1)
        env_val = os.environ.get(var, "") or ""
        if env_val:
            return env_val
        # 环境变量未设置（例如 .env 已被迁移清空）时回退到同名密钥环，
        # 这样老配置里的 ${DEEPSEEK_API_KEY} 无需改动也能继续工作。
        ring_val = get_secret(ref_for_env_var(var))
        if ring_val:
            logger.debug("%s 未在环境变量中找到，已回退到 @keyring:%s", var, ref_for_env_var(var))
            return ring_val
        return ""

    if warn_plaintext:
        logger.warning(
            "检测到明文 API Key（长度 %d）。建议迁移到系统密钥环："
            "python scripts/migrate_keys_to_keyring.py", len(value),
        )
    return value


# ── WorkBuddy 长令牌专用存储 ──
# Windows 凭据管理器（WinVaultKeyring）写不下超长 JWT（实测 1331 字符报错 1783），
# 而 WorkBuddy accessToken 恰是超长 JWT。因此这类令牌统一落盘用户主目录私有文件
# （~/.opennovel/workbuddy_cred.json，非同步盘目录），读取顺序：文件 → 密钥环。
WORKBUDDY_CRED_FILE = os.path.join(os.path.expanduser("~"), ".opennovel", "workbuddy_cred.json")


def store_workbuddy_cred(access_token: str, refresh_token: str = "", expires_at: int = 0, account: dict | None = None) -> bool:
    """保存 WorkBuddy 凭据到主目录私有文件（非同步盘）。返回是否成功。"""
    if not access_token:
        return False
    try:
        os.makedirs(os.path.dirname(WORKBUDDY_CRED_FILE), exist_ok=True)
        data = {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "expires_at": expires_at,
            "account": account or {},
            "updated_at": int(time.time()),
        }
        # 先写临时文件再原子替换，避免写一半损坏
        tmp = WORKBUDDY_CRED_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, WORKBUDDY_CRED_FILE)
        logger.info("WorkBuddy 凭据已写入 %s", WORKBUDDY_CRED_FILE)
        return True
    except Exception as exc:
        logger.warning("WorkBuddy 凭据写文件失败：%s", exc)
        return False


def load_workbuddy_cred() -> dict:
    """读取 WorkBuddy 凭据。顺序：主目录文件 → 密钥环（兼容旧存储）。
    返回 {access_token, refresh_token, expires_at, account}，无则全空。"""
    result = {"access_token": "", "refresh_token": "", "expires_at": 0, "account": {}}
    # 1) 主目录文件
    try:
        if os.path.exists(WORKBUDDY_CRED_FILE):
            with open(WORKBUDDY_CRED_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            result["access_token"] = data.get("access_token") or ""
            result["refresh_token"] = data.get("refresh_token") or ""
            result["expires_at"] = int(data.get("expires_at") or 0)
            result["account"] = data.get("account") or {}
            if result["access_token"]:
                return result
    except Exception:
        pass
    # 2) 密钥环（旧路径，短值可写入）
    at = get_secret("workbuddy")
    if at:
        result["access_token"] = at
        result["refresh_token"] = get_secret("workbuddy_refresh") or ""
        try:
            result["expires_at"] = int(get_secret("workbuddy_expires") or 0)
        except (TypeError, ValueError):
            result["expires_at"] = 0
    return result


def clear_workbuddy_cred() -> None:
    """删除 WorkBuddy 凭据（文件 + 密钥环）。"""
    try:
        if os.path.exists(WORKBUDDY_CRED_FILE):
            os.remove(WORKBUDDY_CRED_FILE)
    except Exception:
        pass
    delete_secret("workbuddy")
    delete_secret("workbuddy_refresh")
    delete_secret("workbuddy_expires")
