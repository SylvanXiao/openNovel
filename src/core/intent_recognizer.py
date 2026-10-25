# -*- coding: utf-8 -*-
"""
对话意图识别 - 自动识别用户意图并调用对应技能
"""
import re
from typing import Optional, Dict, Any, List


# 意图规则表
INTENT_RULES = [
    {
        "intent": "sensitive_check",
        "name": "敏感词检查",
        "patterns": [
            r"检查.*敏感词", r"敏感词.*检查", r"敏感词", r"违禁词",
            r"检查.*违规", r"违规.*检查", r"有没有.*问题",
        ],
        "skill": "sensitive_check",
        "description": "检查章节中的敏感词和违规内容",
    },
    {
        "intent": "hook_check",
        "name": "章末钩子检查",
        "patterns": [
            r"检查.*钩子", r"钩子.*检查", r"章末.*悬念", r"悬念.*够不够",
            r"有没有.*钩子", r"章末.*怎么样",
        ],
        "skill": "hook_check",
        "description": "检查章末钩子是否吸引人",
    },
    {
        "intent": "foreshadowing",
        "name": "伏笔追踪",
        "patterns": [
            r"伏笔", r"铺垫", r"前后.*呼应", r"有没有.*bug",
            r"逻辑.*检查", r"前后.*矛盾",
        ],
        "skill": "foreshadowing_check",
        "description": "追踪伏笔和前后逻辑一致性",
    },
    {
        "intent": "generate_cover",
        "name": "生成封面",
        "patterns": [
            r"生成.*封面", r"封面.*生成", r"做个封面", r"封面",
            r"设计.*封面",
        ],
        "skill": "generate_cover",
        "description": "生成小说封面",
    },
    {
        "intent": "create_schedule",
        "name": "创建定时任务",
        "patterns": [
            r"(每天|每日|定时|自动|每周|每天早上|每天晚上).*(写|更新|生成|发布)",
            r"每天.*写", r"定时.*任务", r"自动.*更新", r"每天.*更新",
            r"定时.*写", r"自动.*写", r"每天.*早上.*写", r"设置.*定时",
        ],
        "skill": "create_schedule",
        "description": "创建定时自动写作任务",
    },
    {
        "intent": "write_chapter",
        "name": "写章节",
        "patterns": [
            r"写.*第.*章", r"写.*章", r"生成.*章节", r"继续.*写",
            r"下一章", r"接着写", r"续写",
        ],
        "skill": "write_chapter",
        "description": "写新章节或续写",
    },
    {
        "intent": "review_chapter",
        "name": "审校章节",
        "patterns": [
            r"审校", r"润色", r"修改.*章节", r"优化.*文笔",
            r"检查.*文笔", r"改一下", r"优化一下",
        ],
        "skill": "review_chapter",
        "description": "审校和润色章节",
    },
    {
        "intent": "create_outline",
        "name": "写大纲",
        "patterns": [
            r"写.*大纲", r"大纲.*怎么写", r"剧情.*规划", r"故事.*大纲",
            r"帮我.*大纲", r"构思.*剧情",
        ],
        "skill": "create_outline",
        "description": "生成小说大纲和剧情规划",
    },
    {
        "intent": "create_character",
        "name": "设计角色",
        "patterns": [
            r"设计.*角色", r"角色.*设计", r"主角.*设定", r"人物.*设定",
            r"配角", r"反派", r"人物.*小传",
        ],
        "skill": "create_character",
        "description": "设计主角和配角人物",
    },
    {
        "intent": "create_world",
        "name": "世界观设定",
        "patterns": [
            r"世界观", r"设定.*世界", r"背景.*设定", r"世界.*架构",
            r"修炼体系", r"力量体系", r"地图",
        ],
        "skill": "create_world",
        "description": "构建小说世界观和设定",
    },
    {
        "intent": "stuck_help",
        "name": "卡文求助",
        "patterns": [
            r"卡文", r"写不下去", r"不知道.*写什么", r"没思路",
            r"灵感.*枯竭", r"接下来.*怎么办",
        ],
        "skill": "stuck_help",
        "description": "卡文了，帮你想办法推进剧情",
    },
    {
        "intent": "reader_analysis",
        "name": "读者分析",
        "patterns": [
            r"读者.*评论", r"评论.*分析", r"读者.*喜欢", r"数据.*分析",
            r"追读", r"订阅", r"读者.*反馈",
        ],
        "skill": "reader_analysis",
        "description": "分析读者评论和反馈数据",
    },
    {
        "intent": "writing_stats",
        "name": "写作统计",
        "patterns": [
            r"写作.*统计", r"写了.*多久", r"今天.*写了.*字", r"效率",
            r"字数.*统计", r"日更",
        ],
        "skill": "writing_stats",
        "description": "统计写作效率和字数",
    },
    {
        "intent": "install_ability",
        "name": "安装技能/插件",
        "patterns": [
            r"安装.*技能", r"装个.*技能", r"添加.*技能", r"下载.*技能",
            r"安装.*插件", r"装个.*插件", r"添加.*插件",
            r"技能市场", r"能力市场", r"有什么技能",
        ],
        "skill": "install_ability",
        "description": "安装新的技能或插件",
    },
    {
        "intent": "create_project",
        "name": "创建项目",
        "patterns": [
            r"创建.*项目", r"新建.*项目", r"开个.*新书", r"创建.*新书",
            r"新开.*小说", r"创建.*小说", r"新建.*书",
        ],
        "skill": "create_project",
        "description": "通过对话创建小说项目",
    },
]


def detect_intent(message: str) -> Optional[Dict[str, Any]]:
    """
    识别用户消息中的意图
    
    Args:
        message: 用户消息
        
    Returns:
        识别到的意图，或None
    """
    message_lower = message.lower().strip()
    
    for rule in INTENT_RULES:
        for pattern in rule["patterns"]:
            if re.search(pattern, message_lower):
                return {
                    "intent": rule["intent"],
                    "name": rule["name"],
                    "skill": rule["skill"],
                    "description": rule["description"],
                    "matched_pattern": pattern,
                }
    
    return None


def get_available_skills() -> List[Dict[str, Any]]:
    """获取所有可用的技能列表"""
    return [
        {
            "skill": rule["skill"],
            "name": rule["name"],
            "description": rule["description"],
            "example": f"试试说：{rule['patterns'][0]}",
        }
        for rule in INTENT_RULES
    ]
