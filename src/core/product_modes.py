# -*- coding: utf-8 -*-
"""
产品三模式分层
借鉴WorkBuddy的三模式设计：助理模式 → 项目模式 → 自动化模式
用户从浅到深，每一层都沉淀更多资产
"""

# 产品模式定义
PRODUCT_MODES = [
    {
        "id": "assistant",
        "name": "助理模式",
        "icon": "sparkles",
        "description": "简单问答、灵感激发、快速上手",
        "target_user": "新手用户、临时试用",
        "features": [
            "自由对话，不需要创建项目",
            "灵感激发、头脑风暴",
            "简单的网文知识问答",
            "快速体验AI能力",
        ],
        "entry_point": "/dialogs?mode=assistant",
    },
    {
        "id": "project",
        "name": "项目模式",
        "icon": "book-open",
        "description": "完整的小说创作流程，从设定到完本",
        "target_user": "进阶用户、认真写作的作者",
        "features": [
            "项目管理：设定、角色、大纲",
            "章节写作：AI辅助写每一章",
            "质量检查：敏感词、钩子、伏笔",
            "项目Wiki：自动生成项目索引",
        ],
        "entry_point": "/projects",
    },
    {
        "id": "automation",
        "name": "自动化模式",
        "icon": "zap",
        "description": "定时任务、自动更新、解放双手",
        "target_user": "高级用户、全职作者",
        "features": [
            "定时任务：每天自动更新",
            "自动追更：监控平台数据",
            "读者评论分析：情感分析",
            "写作效率统计：数据看板",
        ],
        "entry_point": "/schedules",
    },
]


def get_modes():
    """获取所有产品模式"""
    return PRODUCT_MODES


def get_mode(mode_id: str):
    """获取单个产品模式"""
    for mode in PRODUCT_MODES:
        if mode["id"] == mode_id:
            return mode
    return None


def get_mode_for_user(user_level: str = "beginner"):
    """
    根据用户等级推荐默认模式
    
    Args:
        user_level: 用户等级（beginner/intermediate/advanced）
    """
    mapping = {
        "beginner": "assistant",
        "intermediate": "project",
        "advanced": "automation",
    }
    mode_id = mapping.get(user_level, "assistant")
    return get_mode(mode_id)
