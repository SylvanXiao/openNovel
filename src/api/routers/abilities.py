# -*- coding: utf-8 -*-
"""
平台能力注册表路由（v1.10 研发骨架）
对照 PRD 21.4「平台能力（技能 / 插件 / MCP）」：安装 → 启用/停用 → 配置。
与原型「能力市场」闭环一致：权限范围（读取·写入·外部）、运行方式、来源（GitHub 开源）。
内存态骨架：待接 SQLite（platform_ability 表，归属平台级）。
"""
from typing import Optional, Dict, Any, List
from datetime import datetime
from enum import Enum
import json, time, asyncio
from urllib.parse import quote

import aiohttp
import urllib.request
import urllib.error
import os
from pathlib import Path
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from src.api.deps import require_auth
from src.core import platform_store
from src.core.secret_store import resolve_secret, get_secret, store_secret, store_workbuddy_cred, load_workbuddy_cred, clear_workbuddy_cred

router = APIRouter(tags=["平台能力"])
NS = "abilities_installed"

# ── WorkBuddy OAuth 授权会话（逆向协议：copilot.tencent.com/v2/plugin，与 dsh-llm-workbuddy 同链路） ──
WB_ENDPOINT = "https://copilot.tencent.com"
WB_PLUGIN_BASE = f"{WB_ENDPOINT}/v2/plugin"
WB_UA = "CLI/unknown CodeBuddy/2.137.1"
WB_NO_ACCOUNT_HEADERS = {
    "accept": "application/json",
    "content-type": "application/json",
    "user-agent": WB_UA,
    "x-product": "SaaS",
    "X-No-Authorization": "true",
    "X-No-User-Id": "true",
    "X-No-Enterprise-Id": "true",
    "X-No-Department-Info": "true",
}
# 未完成授权的登录会话（user_key -> {state, auth_url, created_at}）；进程重启后自动重建
WB_PENDING: Dict[str, dict] = {}


async def _wb_request(method: str, path: str, headers: dict, body: str | None = "{}", timeout: float = 20) -> dict:
    """向 WorkBuddy /v2/plugin 发请求并解析 JSON（code=0 才算成功）。
    采用 urllib 实现：实测 aiohttp 对该服务端 GET 存在兼容性问题（返回 code=11217 login ing...），
    而 urllib 同参请求稳定返回 code=0 + 令牌（与 dsh-llm-workbuddy 插件 CLI 实测一致）。"""
    url = f"{WB_PLUGIN_BASE}{path}"
    data = body.encode("utf-8") if body else None

    def _sync() -> tuple[int, dict]:
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                text = r.read().decode("utf-8", "replace")
                return r.status, (json.loads(text) if text else {})
        except urllib.error.HTTPError as e:
            text = e.read().decode("utf-8", "replace")
            return e.code, (json.loads(text) if text else {})

    status, payload = await asyncio.to_thread(_sync)
    if status != 200 or (payload.get("code") not in (None, 0)):
        raise HTTPException(502, f"WorkBuddy 接口错误: HTTP {status} - {payload.get('msg') or payload.get('message') or str(payload)[:200]}")
    return payload.get("data") or payload


async def _wb_create_session(user_key: str) -> dict:
    """创建 WorkBuddy 授权会话，返回 {state, auth_url}。auth_url 即真正的授权确认页。"""
    data = await _wb_request("POST", "/auth/state?platform=CLI", WB_NO_ACCOUNT_HEADERS, "{}")
    state = data.get("state")
    auth_url = data.get("authUrl")
    if not state or not auth_url:
        raise HTTPException(502, "WorkBuddy 未返回授权地址")
    WB_PENDING[user_key] = {"state": state, "auth_url": auth_url, "created_at": int(time.time())}
    return {"state": state, "auth_url": auth_url}


async def _wb_poll_token(state: str) -> dict:
    """用授权会话 state 换取 accessToken + refreshToken（用户已授权后返回）。"""
    return await _wb_request("GET", f"/auth/token?state={quote(state)}", WB_NO_ACCOUNT_HEADERS, None)


async def _wb_refresh_token(refresh_token: str) -> dict:
    """刷新访问令牌。"""
    return await _wb_request("POST", "/auth/token/refresh", {
        "accept": "application/json",
        "content-type": "application/json",
        "user-agent": WB_UA,
        "x-product": "SaaS",
        "X-Refresh-Token": refresh_token,
        "X-Auth-Refresh-Source": "plugin",
    }, "{}")


def _wb_user_key(user: dict) -> str:
    return str(user.get("id") or user.get("username") or "default")


def _wb_persist_token(auth: dict) -> bool:
    """授权换到的令牌落盘：accessToken 超长 JWT 走主目录文件（Windows 凭据管理器写不下），
    refreshToken / 过期时间一并保存。"""
    at, rt = auth.get("accessToken"), auth.get("refreshToken")
    if not at:
        return False
    exp = int(time.time()) + int(auth["expiresIn"]) if auth.get("expiresIn") else 0
    store_workbuddy_cred(at, rt or "", exp)
    return True


def _wb_vault_files() -> list[dict]:
    """扫描本机 dsh 插件落盘的 WorkBuddy 凭据文件（~/.dsh/workbuddy-vault/<region>/*.json）。

    返回按 refreshedAtMs 倒序的有效凭据（auth.accessToken 存在）。这是 dsh-llm-workbuddy
    插件登录 WorkBuddy 后写盘的位置——若用户在本机已登录过 WorkBuddy，可直接复用，
    无需再走网页授权。
    """
    vault_root = Path(os.path.expanduser("~/.dsh/workbuddy-vault"))
    if not vault_root.exists():
        return []
    found: list[dict] = []
    for p in sorted(vault_root.rglob("*.json")):
        if p.name.endswith(".tmp") or ".tmp" in p.name:
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        auth = data.get("auth") or {}
        if not auth.get("accessToken"):
            continue
        found.append({
            "path": str(p),
            "accountId": data.get("accountId") or "",
            "account": data.get("account") or {},
            "accessToken": auth.get("accessToken", ""),
            "refreshToken": auth.get("refreshToken", ""),
            "expiresAt": auth.get("expiresAt") or auth.get("refreshExpiresAt") or 0,
            "refreshedAtMs": data.get("refreshedAtMs") or 0,
        })
    found.sort(key=lambda x: x["refreshedAtMs"], reverse=True)
    return found


def _wb_import_from_vault() -> dict:
    """把本机 dsh vault 中最新一份有效凭据写入 OpenNovel 密钥环。返回导入结果。"""
    files = _wb_vault_files()
    if not files:
        return {"imported": False, "reason": "no_vault", "account": None}
    best = files[0]
    # 过期判断：优先 accessToken 过期时间，其次 refreshToken 过期时间
    exp = int(best.get("expiresAt") or 0)
    if exp and exp <= time.time():
        return {"imported": False, "reason": "expired", "account": None}
    store_workbuddy_cred(best["accessToken"], best.get("refreshToken", ""), exp, best.get("account"))
    return {
        "imported": True,
        "reason": "ok",
        "account": best.get("account"),
        "expiresAt": exp,
        "source": best.get("path", ""),
    }


class AbilityType(str, Enum):
    SKILL = "skill"
    PLUGIN = "plugin"
    MCP = "mcp"


class PermissionScope(BaseModel):
    read: str = "章节草稿 / 设定库 / 大纲（只读）"
    write: str = "仅任务产物（章节 / 设定 / 灵感卡），需二次确认"
    external: str = "无网络请求 · 本地运行"


class Ability(BaseModel):
    id: str
    name: str
    type: AbilityType
    source: str            # GitHub 仓库 / MCP 官方
    stars: Optional[int] = 0
    description: str       # 触发场景 · 能力概述
    permissions: PermissionScope = PermissionScope()
    runtime: str = "登记制能力 · 影响相关动作的执行策略 · 不常驻"
    enabled: bool = False
    installed_at: Optional[datetime] = None
    config: Dict[str, Any] = {}   # 安装后配置（参数 / 权限调整）


class AbilityPatch(BaseModel):
    enabled: Optional[bool] = None
    config: Optional[Dict[str, Any]] = None
    permissions: Optional[PermissionScope] = None


class AbilityCreate(BaseModel):
    """本地新增能力（自定义登记，不入 MARKET 预置：技能 / 插件 / MCP 均可）。"""
    name: str = Field(..., min_length=1, max_length=60)
    type: AbilityType
    description: str = Field("", max_length=500)
    source: str = Field("本地新增", max_length=200)
    stars: Optional[int] = 0
    runtime: Optional[str] = None
    config: Optional[Dict[str, Any]] = {}


# ── 能力市场预置（对齐原型：16 技能 / 8 插件 / 6 MCP；平台自研 + GitHub 开源） ──
MARKET: List[Ability] = [
    # ── 平台自研技能（OpenNovel 内置，对齐原型「技能」Tab 已装列表） ──
    Ability(id="sk-golden3", name="黄金三章", type=AbilityType.SKILL, source="平台自研", description="开篇 · 前三章钩子与代入感设计（第 1 章见真章）"),
    Ability(id="sk-pacing", name="爽点节奏", type=AbilityType.SKILL, source="平台自研", description="节奏 · 爽点密度 / 情绪曲线 / 章末悬念排布"),
    Ability(id="sk-worldbuilding", name="世界观构建", type=AbilityType.SKILL, source="平台自研", description="设定 · 体系化世界观生成（力量体系 / 势力 / 地理）"),
    Ability(id="sk-characard", name="人物卡生成", type=AbilityType.SKILL, source="平台自研", description="角色 · 人物卡结构化生成（动机 / 弧光 / 关系）"),
    Ability(id="sk-consistency", name="连贯性检查", type=AbilityType.SKILL, source="平台自研", description="审校 · 前后文一致性（场景 / 时间线 / 称呼）"),
    Ability(id="sk-foreshadow", name="伏笔管理", type=AbilityType.SKILL, source="平台自研", description="结构 · 伏笔埋设 / 追踪 / 回收提醒"),
    Ability(id="sk-plagiarism", name="查重与版权", type=AbilityType.SKILL, source="平台自研", description="审校 · 内容查重 / 敏感词扫描"),
    Ability(id="sk-inspiration", name="灵感宝库", type=AbilityType.SKILL, source="平台自研", description="灵感 · 桥段库 / 金句收藏 / 同类参考"),
    Ability(id="sk-plot", name="剧情设计", type=AbilityType.SKILL, source="平台自研", description="结构 · 冲突 / 悬念 / 反转推演"),
    Ability(id="sk-style", name="文风一致性", type=AbilityType.SKILL, source="平台自研", description="文风 · 风格指纹检测与统一"),
    Ability(id="sk-chapterstat", name="章节统计", type=AbilityType.SKILL, source="平台自研", description="数据 · 字数 / 进度 / 产出统计"),
    Ability(id="sk-review", name="编辑审校组", type=AbilityType.SKILL, source="平台自研", description="审校 · 单章调整 / 润色 / 查重 / 统计"),
    # ── GitHub 开源技能 ──
    Ability(id="sk-inkos", name="叙事引擎", type=AbilityType.SKILL, source="GitHub InkOS", description="流程 · 规划→编排→写作→审计→修订"),
    Ability(id="sk-grimoire", name="书籍规划与润色", type=AbilityType.SKILL, source="GitHub Grimoire", description="大纲 · 作者主导写作模板"),
    Ability(id="sk-batchscribe", name="批量续写", type=AbilityType.SKILL, source="GitHub BatchScribe", description="章节 · 批量生成与续写"),
    Ability(id="sk-aiwriter", name="网文续写", type=AbilityType.SKILL, source="GitHub AI-Writer", stars=3600, description="章节 · 开头+设定自动续写"),
    Ability(id="sk-mumuinovel", name="结构化创作", type=AbilityType.SKILL, source="GitHub MuMuAINovel", description="流程 · 选题到成稿"),
    Ability(id="sk-8agents", name="多智能体写作", type=AbilityType.SKILL, source="GitHub awesome-novel-skill", description="流程 · 8 Agent 接力"),
    # ── 插件（对齐原型 8） ──
    Ability(id="pl-harper", name="语法拼写检查", type=AbilityType.PLUGIN, source="GitHub harper", description="审校 · 实时拼写与语法"),
    Ability(id="pl-autocorrect", name="中英混排校正", type=AbilityType.PLUGIN, source="GitHub autocorrect", description="审校 · CJK 排版规范"),
    Ability(id="pl-writegood", name="行文风格检查", type=AbilityType.PLUGIN, source="GitHub write-good", description="审校 · 被动语态 / 赘词检测"),
    Ability(id="pl-markdownlint", name="Markdown 规范校验", type=AbilityType.PLUGIN, source="GitHub markdownlint", description="排版 · lint 与格式统一"),
    Ability(id="pl-wordcount", name="实时字数统计", type=AbilityType.PLUGIN, source="平台自研", description="数据 · 编辑器实时字数 / 目标进度"),
    Ability(id="pl-snippet", name="素材剪贴板", type=AbilityType.PLUGIN, source="平台自研", description="创作 · 片段 / 金句暂存与快速插入"),
    Ability(id="pl-toc", name="章节目录生成", type=AbilityType.PLUGIN, source="平台自研", description="排版 · 自动生成卷 / 章目录"),
    Ability(id="pl-export", name="多格式导出", type=AbilityType.PLUGIN, source="平台自研", description="发布 · TXT / Markdown / EPUB 导出"),
    # ── WorkBuddy 免费模型插件（腾讯 WorkBuddy，无需 API Key；优先从本机登录态一键导入，无本机凭据时走 OAuth 授权页） ──
    Ability(id="pl-workbuddy", name="WorkBuddy 免费模型", type=AbilityType.PLUGIN, source="腾讯 WorkBuddy", stars=0,
            description="模型 · 接入腾讯 WorkBuddy 免费模型额度（deepseek-v4.1-flash）；检测到本机已登录的 WorkBuddy 账号可一键导入直接启用，否则点「去授权 →」打开授权页，均无需 API Key",
            runtime="登录态调用 · 模型路由备选（NVIDIA 直连不可用时自动尝试）",
            config={"auth": "oauth", "login_url": "", "logged_in": False}),
    Ability(id="mcp-filesystem", name="本地素材库", type=AbilityType.MCP, source="MCP 官方 filesystem", description="文件系统 · 草稿 / 素材目录读写"),
    Ability(id="mcp-memory", name="创作记忆", type=AbilityType.MCP, source="MCP 官方 memory", description="知识图谱 · 角色 / 设定持久记忆"),
    Ability(id="mcp-fetch", name="资料检索", type=AbilityType.MCP, source="MCP 官方 fetch", description="网页 · 内容抓取与调研"),
    Ability(id="mcp-git", name="版本管理", type=AbilityType.MCP, source="MCP 官方 git", description="Git · 章节版本历史与回滚"),
    Ability(id="mcp-seqthink", name="深度推演", type=AbilityType.MCP, source="MCP 官方 sequential-thinking", description="推理 · 剧情逐步推演"),
    # ── v1.42.8：GitHub 真实小说创作 MCP（搜索自 GitHub，来源/star 为真实数据） ──
    Ability(id="mcp-ai-novelist", name="AI 小说家", type=AbilityType.MCP, source="GitHub FlickeringLamp/ai-novelist", stars=224, description="写作工作流 · function calling / RAG / MCP / skills / 人在回路"),
    Ability(id="mcp-scrivener", name="Scrivener 手稿", type=AbilityType.MCP, source="GitHub writerslogic/scrivener-mcp", stars=63, description="手稿 · 53 工具：文档管理 / 写作分析 / 语义搜索 / 角色剧情追踪"),
    Ability(id="mcp-novelclaude", name="网文生成框架", type=AbilityType.MCP, source="GitHub wzxsph/Novel-Claude", stars=12, description="长篇 · 微内核 + 插件架构 / 上下文隔离 / RAG 记忆 / MCP skills 百万字"),
    Ability(id="mcp-bookwriter", name="书籍写作", type=AbilityType.MCP, source="GitHub arupmai1/book-writer-mcp", stars=5, description="成书 · story bible / 风格指南 / 一致性检查 / KDP 导出"),
    Ability(id="mcp-storycraft", name="叙事结构", type=AbilityType.MCP, source="GitHub Mossworks-Labs/mcp-storytelling", description="技法 · 写作手艺 / 叙事结构 / 作者视角"),
]

# ── 已安装能力：platform_store（namespace=abilities_installed） ──


def _installed() -> dict:
    return platform_store.list_all(NS)


@router.get("/abilities/market")
async def market(type: Optional[AbilityType] = None, q: Optional[str] = None,
                 user: dict = Depends(require_auth)):
    """能力市场浏览（可搜索；展示所有可安装能力，含已装状态）。"""
    items = [a for a in MARKET if (type is None or a.type == type)
             and (not q or q.lower() in (a.name + a.description).lower())]
    installed = _installed()
    out = []
    for a in items:
        is_installed = a.id in installed
        d = a.model_dump(mode="json") | {"installed": is_installed}
        # WorkBuddy 插件：实时回填 OAuth 登录状态（密钥环是否有 token）
        if a.id == "pl-workbuddy":
            try:
                from src.core.secret_store import resolve_secret
                d["config"] = dict(d.get("config") or {})
                d["config"]["logged_in"] = bool(resolve_secret("@keyring:workbuddy"))
            except Exception:
                pass
            # WorkBuddy 是模型接入能力：默认视为已接入（enabled），无需「安装」语义
            d["installed"] = True
            d["enabled"] = True
        out.append(d)
    return out


@router.post("/abilities")
async def add_ability(payload: AbilityCreate, user: dict = Depends(require_auth)):
    """本地新增能力（技能 / 插件 / MCP 自定义登记）：不入预置 MARKET，直接登记为已安装并启用，
    用于开源/离线场景导入本地能力（如自研 skill、本地插件、自定义 MCP 声明）。"""
    import uuid
    aid = f"{payload.type.value[0:2]}-{uuid.uuid4().hex[:8]}"
    item = {
        "id": aid,
        "name": payload.name,
        "type": payload.type.value,
        "source": payload.source or "本地新增",
        "stars": payload.stars or 0,
        "description": payload.description,
        "permissions": PermissionScope().model_dump(mode="json"),
        "runtime": payload.runtime or "登记制能力 · 影响相关动作的执行策略 · 不常驻",
        "enabled": True,
        "installed_at": datetime.utcnow().isoformat(),
        "config": payload.config or {},
    }
    platform_store.put(NS, aid, item)
    return item


@router.get("/abilities")
async def list_abilities(user: dict = Depends(require_auth)):
    """已安装能力（按类型分组，含启用状态）。"""
    installed = _installed()
    by_type = {"skill": [], "plugin": [], "mcp": []}
    for v in installed.values():
        t = v.get("type")
        if t in by_type:
            by_type[t].append(v)
    return by_type


@router.get("/abilities/workbuddy/status")
async def workbuddy_status(user: dict = Depends(require_auth)):
    """WorkBuddy 插件登录状态（OAuth）：已登录 / 未登录 + 授权地址 + 模型名。
    未登录时自动创建授权会话（POST /v2/plugin/auth/state），login_url 即真正的
    第三方 OAuth 授权确认页（copilot.tencent.com/login?platform=CLI&state=…）。
    若已有待授权会话，会先尝试用 state 换取令牌（用户授权完成后自动回填，无需刷新）。"""
    from src.core.secret_store import resolve_secret
    wb = load_workbuddy_cred()
    logged_in = bool(wb.get("access_token")) and (not wb.get("expires_at") or wb["expires_at"] > time.time())
    login_url = ""
    vault_available = False
    vault_account = None
    if not logged_in:
        # 优先检测本机 dsh vault 已有凭据（用户之前登录过 WorkBuddy 则无需网页授权）
        vaults = _wb_vault_files()
        if vaults:
            best = vaults[0]
            exp = int(best.get("expiresAt") or 0)
            if not exp or exp > time.time():
                vault_available = True
                vault_account = best.get("account") or {}
        if not vault_available:
            key = _wb_user_key(user)
            pending = WB_PENDING.get(key)
            if pending:
                login_url = pending["auth_url"]
                # 已有待授权会话：尝试换令牌（用户可能刚完成授权）
                try:
                    auth = await _wb_poll_token(pending["state"])
                    if _wb_persist_token(auth):
                        logged_in = True
                        WB_PENDING.pop(key, None)
                except Exception:
                    pass  # 尚未授权完成，保持未登录
            else:
                try:
                    sess = await _wb_create_session(key)
                    login_url = sess["auth_url"]
                except Exception:
                    login_url = ""
    return {
        "plugin_id": "pl-workbuddy",
        "name": "WorkBuddy 免费模型",
        "provider": "腾讯 WorkBuddy",
        "model": "deepseek-v4.1-flash",
        "auth": "oauth",
        "login_url": login_url,
        "logged_in": logged_in,
        "vault_available": vault_available,
        "vault_account": vault_account,
        "hint": "已登录" if logged_in else (
            "检测到本机已登录的 WorkBuddy 账号，点击「一键导入」直接启用（无需授权页）"
            if vault_available else "点击「去授权 →」在 WorkBuddy 授权页确认登录，确认后自动回填令牌并启用（无需 API Key）"
        ),
    }


@router.post("/abilities/workbuddy/import-local")
async def workbuddy_import_local(user: dict = Depends(require_auth)):
    """从本机 dsh 插件凭据库导入 WorkBuddy 登录态（无需网页 OAuth 授权）。

    适用：用户之前在本机通过 dsh-llm-workbuddy 插件登录过 WorkBuddy，
    凭据存在 ~/.dsh/workbuddy-vault/。导入成功后即可直接使用免费模型。
    """
    result = _wb_import_from_vault()
    if not result.get("imported"):
        raise HTTPException(502, "未找到可用的本机 WorkBuddy 凭据（请先在 WorkBuddy 授权页登录一次）")
    key = _wb_user_key(user)
    WB_PENDING.pop(key, None)
    return {
        "logged_in": True,
        "imported": True,
        "account": result.get("account") or {},
        "expires_at": result.get("expiresAt") or 0,
        "source": result.get("source", ""),
    }


class WorkBuddyComplete(BaseModel):
    state: str = Field(..., min_length=1, max_length=128)


@router.post("/abilities/workbuddy/authorize")
async def workbuddy_authorize(user: dict = Depends(require_auth)):
    """创建新的 WorkBuddy 授权会话，返回 {state, auth_url}（授权页地址）。"""
    key = _wb_user_key(user)
    sess = await _wb_create_session(key)
    return {"state": sess["state"], "auth_url": sess["auth_url"]}


@router.post("/abilities/workbuddy/complete")
async def workbuddy_complete(payload: WorkBuddyComplete, user: dict = Depends(require_auth)):
    """用户已在授权页确认后，用会话 state 轮询换取 accessToken，落密钥环即完成登录。
    调用方（前端）可重试数次；服务端在 401/403 之外的重试窗口内持续轮询。"""
    try:
        auth = await _wb_poll_token(payload.state)
    except HTTPException as exc:
        if exc.status_code == 502:
            raise HTTPException(502, "WorkBuddy 授权尚未完成，请稍后重试（或确认已在授权页点击确认）")
        raise
    if not _wb_persist_token(auth):
        raise HTTPException(502, "WorkBuddy 授权结果缺少访问令牌，请重试")
    key = _wb_user_key(user)
    WB_PENDING.pop(key, None)
    return {"logged_in": True, "account": auth.get("accountName") or auth.get("userId") or ""}


@router.post("/abilities/workbuddy/logout")
async def workbuddy_logout(user: dict = Depends(require_auth)):
    """退出 WorkBuddy 登录：清空凭据文件 / 密钥环中的令牌与授权会话。"""
    clear_workbuddy_cred()
    key = _wb_user_key(user)
    WB_PENDING.pop(key, None)
    return {"logged_in": False}


@router.post("/abilities/{ability_id}/install")
async def install(ability_id: str, user: dict = Depends(require_auth)):
    """安装并启用（安装=登记注册表 + 默认启用；权限范围随能力声明）。"""
    if platform_store.get(NS, ability_id):
        raise HTTPException(409, "已安装")
    src = next((a for a in MARKET if a.id == ability_id), None)
    if not src:
        raise HTTPException(404, "能力不存在")
    item = src.model_copy(deep=True)
    item.enabled = True
    item.installed_at = datetime.utcnow()
    platform_store.put(NS, ability_id, item.model_dump(mode="json"))
    return item


@router.post("/abilities/{ability_id}/enable")
async def enable(ability_id: str, enabled: bool = True, user: dict = Depends(require_auth)):
    """启用 / 停用（不卸载，保留配置）。"""
    item = platform_store.get(NS, ability_id)
    if not item:
        raise HTTPException(404, "未安装")
    item["enabled"] = enabled
    platform_store.put(NS, ability_id, item)
    return item


@router.patch("/abilities/{ability_id}")
async def configure(ability_id: str, patch: AbilityPatch, user: dict = Depends(require_auth)):
    """安装后配置：参数 / 权限范围调整。"""
    item = platform_store.get(NS, ability_id)
    if not item:
        raise HTTPException(404, "未安装")
    data = patch.model_dump(exclude_unset=True)
    if "enabled" in data:
        item["enabled"] = data["enabled"]
    if "config" in data:
        item.setdefault("config", {}).update(data["config"])
    if "permissions" in data:
        item["permissions"] = data["permissions"]
    platform_store.put(NS, ability_id, item)
    return item


@router.delete("/abilities/{ability_id}")
async def uninstall(ability_id: str, user: dict = Depends(require_auth)):
    """卸载（移出注册表；配置不保留，产物保留）。"""
    if not platform_store.get(NS, ability_id):
        raise HTTPException(404, "未安装")
    platform_store.delete(NS, ability_id)
    return {"ok": True}
