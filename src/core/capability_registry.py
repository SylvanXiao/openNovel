# -*- coding: utf-8 -*-
"""
能力注册表（v1.40：意图执行支持插件 / MCP 自动调用，先定确认边界）

统一注册 技能（内部）/ 插件 / MCP，声明 side_effect 分级；意图执行按策略
自动执行 / 半自动确认 / 拒绝。

确认边界（三级 + 拒绝）：
  read             L0 只读（查设定 / 读章节 / 内部检索）→ 自动执行，无需确认
  internal_write   L1 内部写（平台技能：写章节 / 修订 / 审校 / 建任务，有版本备份可回滚）→ 半自动确认（识别后点「确认执行」）
  external_write   L2 外部副作用（发布到平台 / 发消息 / 写外部系统 / 调用付费接口）→ 必须逐次确认，展示「操作 + 目标 + 影响」预览
  dangerous        L3 高风险（删除 / 覆盖外部数据 / 转账支付）→ 默认拒绝，需强确认
未知能力按 external_write 处理（保守）。

side_effect 字段：
  kind:  skill | plugin | mcp
  name: 能力名（能力市场展示名）
  desc: 一句话说明
  side_effect: read | internal_write | external_write | dangerous
  target: 作用对象（项目 / 章节 / 外部平台…）
"""
from typing import Dict, Any

CAPABILITY_REGISTRY: Dict[str, Dict[str, Any]] = {
    # ── 平台技能（内部，能力市场「技能」Tab 已安装）──
    "叙事引擎技能": {"kind": "skill", "name": "叙事引擎技能", "desc": "规划→编排→写作→审计→修订",
                   "side_effect": "internal_write", "target": "项目章节（版本备份可回滚）"},
    "书籍规划与润色技能": {"kind": "skill", "name": "书籍规划与润色技能", "desc": "大纲模板 / 世界观构建 / 角色设计",
                        "side_effect": "internal_write", "target": "项目设定库"},
    "章节管理技能": {"kind": "skill", "name": "章节管理技能", "desc": "章节标题重命名 / 批量重生成",
                   "side_effect": "internal_write", "target": "项目章节"},
    "敏感词查重": {"kind": "skill", "name": "敏感词查重", "desc": "章节敏感词 / 抄袭相似度检查",
                 "side_effect": "read", "target": "项目章节（只读）"},
    "伏笔管理": {"kind": "skill", "name": "伏笔管理", "desc": "伏笔埋设 / 回收清单",
               "side_effect": "internal_write", "target": "项目伏笔库"},
    "灵感策划": {"kind": "skill", "name": "灵感策划", "desc": "生成创作灵感卡（星尘）",
               "side_effect": "internal_write", "target": "灵感库"},
    # ── 插件 / MCP（能力市场「插件」「MCP」Tab；示例注册，供意图执行查询与策略演示）──
    "设定库查询": {"kind": "mcp", "name": "设定库查询", "desc": "MCP：检索项目世界观 / 角色 / 力量体系设定",
                 "side_effect": "read", "target": "项目设定库（只读）"},
    "灵感宝库": {"kind": "plugin", "name": "灵感宝库", "desc": "插件：从本地灵感库检索 / 沉淀灵感",
               "side_effect": "read", "target": "灵感库（只读检索）"},
    "章节统计": {"kind": "mcp", "name": "章节统计", "desc": "MCP：统计字数 / 更新进度 / 连载节奏",
               "side_effect": "read", "target": "项目章节（只读统计）"},
    "平台发布助手": {"kind": "plugin", "name": "平台发布助手", "desc": "插件：发布小说到本平台书架（连载更新）",
                   "side_effect": "external_write", "target": "本平台书架（对外可见）"},
    "定时发布编排": {"kind": "plugin", "name": "定时发布编排", "desc": "插件：按连载计划自动安排发布节奏",
                    "side_effect": "external_write", "target": "本平台书架 / 定时任务"},
    "定时任务技能": {"kind": "skill", "name": "定时任务技能", "desc": "定时任务创建 / 查询 / 暂停恢复 / 修改 / 删除",
                    "side_effect": "internal_write", "target": "平台定时任务（可暂停删除）"},
}

# 确认边界策略：side_effect → 执行策略（历史固定策略，保持兼容）
CONFIRM_POLICY: Dict[str, str] = {
    "read": "auto",              # L0 自动执行
    "internal_write": "confirm", # L1 半自动确认
    "external_write": "confirm", # L2 必须逐次确认（带预览）
    "dangerous": "block",        # L3 拒绝
}

# 用户三档策略（A/B/C）：用户自选，默认 B（敏感才确认）
#   auto     完全自动：所有能力直接执行，不打断
#   balanced 敏感才确认（默认）：只读 / 内部写（有版本备份）自动；外部副作用 / 高风险确认
#   confirm  全部确认：任何能力调用前都先展示预览并确认
USER_POLICY_LEVELS: Dict[str, Dict[str, str]] = {
    # side_effect -> 动作(auto / confirm)
    "auto": {
        "read": "auto", "internal_write": "auto",
        "external_write": "auto", "dangerous": "auto",
    },
    "balanced": {
        "read": "auto", "internal_write": "auto",
        "external_write": "confirm", "dangerous": "confirm",
    },
    "confirm": {
        "read": "confirm", "internal_write": "confirm",
        "external_write": "confirm", "dangerous": "confirm",
    },
}


def resolve_policy(side_effect: str, user_policy: str) -> str:
    """按用户档位把能力 side_effect 解析为最终动作（auto=直接执行 / confirm=先确认）。"""
    level = USER_POLICY_LEVELS.get(user_policy) or USER_POLICY_LEVELS["balanced"]
    return level.get(side_effect, "confirm")


def _installed_items() -> Dict[str, Dict[str, Any]]:
    """v1.56：已安装并启用的能力（能力市场 abilities_installed，含本地新增）动态合入运行时。
    按权限声明推断 side_effect（与 extras._resolve_abilities 同口径）：
      external 非空 → external_write（L2）；write 非空 → internal_write（L1）；否则 read（L0）。
    返回 {name|id: {kind, name, desc, side_effect, target, _item}}；失败静默返回空。"""
    try:
        from src.core import platform_store
        from src.api.routers.abilities import NS as AB_NS
        installed = platform_store.list_all(AB_NS)
    except Exception:  # noqa: BLE001
        return {}
    out: Dict[str, Dict[str, Any]] = {}
    for item in installed.values():
        if not item.get("enabled"):
            continue
        perm = item.get("permissions") or {}
        ext_txt = (perm.get("external") or "").strip()
        wr_txt = (perm.get("write") or "").strip()
        # 语义判断：默认说明文案（「无网络请求 · 本地运行」「仅任务产物 · 需二次确认」）视为未声明 → 按只读自动执行；
        # 用户显式配置真实权限范围（如 external=「发布到平台」）时按声明升级
        has_external = bool(ext_txt) and ("无网络" not in ext_txt) and ("本地运行" not in ext_txt) and ("无外部" not in ext_txt)
        has_write = bool(wr_txt) and ("仅任务产物" not in wr_txt) and ("二次确认" not in wr_txt) and ("无" not in wr_txt)
        se = "external_write" if has_external else ("internal_write" if has_write else "read")
        name = item.get("name") or item.get("id") or ""
        if not name:
            continue
        entry = {
            "kind": item.get("type", "mcp"),
            "name": name,
            "desc": item.get("description", ""),
            "side_effect": se,
            "target": "已安装能力 · 按权限范围执行",
            "_item": item,   # 完整登记项（config 等），供 execute_intent 运行时执行器使用
        }
        out[name] = entry
        out[item.get("id")] = entry   # id 与名称均可命中
    return out


def lookup_capability(action: str) -> Dict[str, Any]:
    """按 action（能力名或意图动作）查注册表；静态未命中查已安装能力（含本地新增）。
    action 可能与能力名一致（如「设定库查询」），或映射到能力（如 write→叙事引擎技能）。"""
    if action in CAPABILITY_REGISTRY:
        return CAPABILITY_REGISTRY[action]
    action_alias = {
        "write": "叙事引擎技能", "modify": "叙事引擎技能", "revise": "叙事引擎技能",
        "batch_write": "叙事引擎技能", "review": "叙事引擎技能", "check": "敏感词查重",
        "outline": "书籍规划与润色技能", "worldview": "书籍规划与润色技能",
        "character": "书籍规划与润色技能", "rename_title": "章节管理技能",
        "regenerate_titles": "章节管理技能", "generate_idea": "灵感策划",
        "query_setting": "设定库查询", "idea_search": "灵感宝库",
        "chapter_stats": "章节统计", "publish": "平台发布助手",
        "schedule_create": "定时任务技能", "schedule_list": "定时任务技能",
        "schedule_toggle": "定时任务技能", "schedule_update": "定时任务技能",
        "schedule_delete": "定时任务技能",
    }
    name = action_alias.get(action)
    if name:
        return CAPABILITY_REGISTRY.get(name)
    # v1.56：本地新增 / 已安装启用能力运行时合入（按能力名或 id 命中）
    installed = _installed_items()
    if action in installed:
        return installed[action]
    return None


def policy_for(action: str) -> Dict[str, Any]:
    """返回 {capability, policy, reason}；未注册能力保守按 external_write（需确认）。"""
    cap = lookup_capability(action)
    if cap is None:
        return {"capability": None, "policy": "confirm",
                "reason": "未注册能力，按外部副作用保守处理（需确认）"}
    return {"capability": cap, "policy": CONFIRM_POLICY.get(cap["side_effect"], "confirm"),
            "reason": f"{cap['kind']}·{cap['desc']}（{cap['side_effect']}）→ 策略 {CONFIRM_POLICY.get(cap['side_effect'], 'confirm')}"}


def policy_for_user(action: str, user_policy: str) -> Dict[str, Any]:
    """按用户档位（auto / balanced / confirm）解析能力最终动作，返回
    {capability, action, level, reason}；action=auto 直接执行，action=confirm 需确认。
    未注册能力按 external_write + 用户档位处理（balanced/confirm 需确认）。"""
    cap = lookup_capability(action)
    if cap is None:
        eff = resolve_policy("external_write", user_policy)
        return {"capability": None, "action": eff, "level": user_policy,
                "reason": "未注册能力，按外部副作用保守处理"}
    eff = resolve_policy(cap["side_effect"], user_policy)
    return {"capability": cap, "action": eff, "level": user_policy,
            "reason": f"{cap['kind']}·{cap['desc']}（{cap['side_effect']}）→ 档位 {user_policy} → {eff}"}
