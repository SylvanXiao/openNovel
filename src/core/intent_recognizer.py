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
