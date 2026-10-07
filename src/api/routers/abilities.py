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

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from src.api.deps import require_auth
from src.core import platform_store

router = APIRouter(tags=["平台能力"])
NS = "abilities_installed"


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
    runtime: str = "任务内按需调用 · 可参与自动调度 · 不常驻"
    enabled: bool = False
    installed_at: Optional[datetime] = None
    config: Dict[str, Any] = {}   # 安装后配置（参数 / 权限调整）


class AbilityPatch(BaseModel):
    enabled: Optional[bool] = None
    config: Optional[Dict[str, Any]] = None
    permissions: Optional[PermissionScope] = None


# ── 能力市场预置（对齐原型：16 技能 / 8 插件 / 6 MCP） ──
MARKET: List[Ability] = [
    Ability(id="sk-inkos", name="叙事引擎", type=AbilityType.SKILL, source="GitHub InkOS", description="流程 · 规划→编排→写作→审计→修订"),
    Ability(id="sk-grimoire", name="书籍规划与润色", type=AbilityType.SKILL, source="GitHub Grimoire", description="大纲 · 作者主导写作模板"),
    Ability(id="sk-batchscribe", name="批量续写", type=AbilityType.SKILL, source="GitHub BatchScribe", description="章节 · 批量生成与续写"),
    Ability(id="sk-aiwriter", name="网文续写", type=AbilityType.SKILL, source="GitHub AI-Writer", stars=3600, description="章节 · 开头+设定自动续写"),
    Ability(id="sk-mumuinovel", name="结构化创作", type=AbilityType.SKILL, source="GitHub MuMuAINovel", description="流程 · 选题到成稿"),
    Ability(id="sk-8agents", name="多智能体写作", type=AbilityType.SKILL, source="GitHub awesome-novel-skill", description="流程 · 8 Agent 接力"),
    Ability(id="pl-harper", name="语法拼写检查", type=AbilityType.PLUGIN, source="GitHub harper", description="审校 · 实时拼写与语法"),
    Ability(id="pl-autocorrect", name="中英混排校正", type=AbilityType.PLUGIN, source="GitHub autocorrect", description="审校 · CJK 排版规范"),
    Ability(id="pl-writegood", name="行文风格检查", type=AbilityType.PLUGIN, source="GitHub write-good", description="审校 · 被动语态 / 赘词检测"),
    Ability(id="pl-markdownlint", name="Markdown 规范校验", type=AbilityType.PLUGIN, source="GitHub markdownlint", description="排版 · lint 与格式统一"),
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
    return [a.model_dump(mode="json") | {"installed": a.id in installed} for a in items]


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
