# -*- coding: utf-8 -*-
"""
网文创作场景模板库
借鉴WorkBuddy的场景化设计，预设常用创作场景，一键开始
"""

# 场景模板分类
SCENE_CATEGORIES = [
    {
        "id": "start",
        "name": "开始创作",
        "description": "从零开始，快速启动新书",
        "icon": "rocket",
    },
    {
        "id": "writing",
        "name": "日常写作",
        "description": "日常更新、卡文、润色",
        "icon": "feather",
    },
    {
        "id": "review",
        "name": "检查优化",
        "description": "敏感词、钩子、伏笔、审校",
        "icon": "check-circle",
    },
    {
        "id": "special",
        "name": "特殊场景",
        "description": "完结、改稿、冲榜等特殊需求",
        "icon": "star",
    },
]

# 场景模板列表
SCENE_TEMPLATES = [
    # === 开始创作 ===
    {
        "id": "new_book",
        "category": "start",
        "name": "开新书",
        "description": "从零开始构思一本新书",
        "icon": "book-open",
        "prompt": "我想写一本{genre}类型的小说，{style}风格。帮我构思一下核心设定：主角是谁？有什么金手指？故事发生在什么世界？",
        "params": [
            {"key": "genre", "label": "小说类型", "default": "都市"},
            {"key": "style", "label": "风格", "default": "爽文"},
        ],
        "examples": ["都市爽文", "仙侠修真", "无限流"],
    },
    {
        "id": "outline",
        "category": "start",
        "name": "写大纲",
        "description": "生成完整的小说大纲",
        "icon": "list",
        "prompt": "帮我写一份{volume_count}卷的小说大纲，目标{target_words}字。每卷的核心冲突是什么？主要人物怎么成长？",
        "params": [
            {"key": "volume_count", "label": "卷数", "default": "5"},
            {"key": "target_words", "label": "目标字数", "default": "100万"},
        ],
        "examples": ["5卷100万字", "10卷200万字"],
    },
    {
        "id": "character",
        "category": "start",
        "name": "设计角色",
        "description": "设计主角和重要配角",
        "icon": "users",
        "prompt": "帮我设计这本小说的主要角色：主角、女主/男主、反派、重要配角。每个人物要有什么性格、背景、成长弧线？",
        "params": [],
        "examples": ["热血少年", "腹黑女主"],
    },
    
    # === 日常写作 ===
    {
        "id": "write_chapter",
        "category": "writing",
        "name": "写新章节",
        "description": "生成下一章内容",
        "icon": "pen",
        "prompt": "帮我写第{chapter_num}章。上一章的结尾是{last_end}，这一章我想写{plot_point}",
        "params": [
            {"key": "chapter_num", "label": "章节号", "default": "1"},
            {"key": "last_end", "label": "上章结尾", "default": ""},
            {"key": "plot_point", "label": "本章要点", "default": ""},
        ],
        "examples": ["主角觉醒系统", "第一次打脸"],
    },
    {
        "id": "continue_write",
        "category": "writing",
        "name": "续写",
        "description": "接着现在的内容继续写",
        "icon": "arrow-right",
        "prompt": "我现在写到这里了：{current_text}。帮我接着往下写{words}字，要保持节奏紧凑、有悬念。",
        "params": [
            {"key": "current_text", "label": "当前内容", "default": ""},
            {"key": "words", "label": "续写字数", "default": "1000"},
        ],
        "examples": ["续写1000字"],
    },
    {
        "id": "stuck",
        "category": "writing",
        "name": "卡文了",
        "description": "不知道怎么写下去了，帮我想想办法",
        "icon": "help-circle",
        "prompt": "我卡文了！现在的情况是：{situation}。接下来不知道该怎么发展了，帮我想几个推进剧情的方向。",
        "params": [
            {"key": "situation", "label": "当前情况", "default": ""},
        ],
        "examples": ["主角刚打完boss，接下来不知道写什么"],
    },
    {
        "id": "polish",
        "category": "writing",
        "name": "润色章节",
        "description": "优化文笔，让文字更流畅",
        "icon": "sparkles",
        "prompt": "帮我润色这一章，让文笔更流畅、更有画面感。不要改变剧情，只是优化表达。",
        "params": [],
        "examples": ["优化对话", "加强描写"],
    },
    
    # === 检查优化 ===
    {
        "id": "sensitive_check",
        "category": "review",
        "name": "敏感词检查",
        "description": "检查章节中的敏感词和违规内容",
        "icon": "shield",
        "prompt": "帮我检查这一章有没有敏感词、违禁内容、需要规避的风险点。",
        "params": [],
        "examples": ["发布前必查"],
    },
    {
        "id": "hook_check",
        "category": "review",
        "name": "章末钩子检查",
        "description": "看看章末钩子够不够吸引人",
        "icon": "anchor",
        "prompt": "帮我看看这一章的章末钩子怎么样？够不够吸引人让读者想看下一章？有什么可以改进的？",
        "params": [],
        "examples": ["章末留悬念"],
    },
    {
        "id": "foreshadowing",
        "category": "review",
        "name": "伏笔检查",
        "description": "检查伏笔有没有回收、前后有没有矛盾",
        "icon": "search",
        "prompt": "帮我检查一下：前面埋的伏笔都回收了吗？前后设定有没有矛盾？人物行为逻辑通顺吗？",
        "params": [],
        "examples": ["逻辑一致性检查"],
    },
    {
        "id": "review",
        "category": "review",
        "name": "全面审校",
        "description": "全面检查章节质量",
        "icon": "clipboard-check",
        "prompt": "帮我全面审校这一章：文笔、节奏、人物、逻辑、敏感词，有什么问题都告诉我。",
        "params": [],
        "examples": ["发布前全面检查"],
    },
    
    # === 特殊场景 ===
    {
        "id": "generate_cover",
        "category": "special",
        "name": "生成封面",
        "description": "AI生成小说封面",
        "icon": "image",
        "prompt": "帮我生成这本小说的封面。小说类型是{genre}，主角是{protagonist}，风格要{cover_style}。",
        "params": [
            {"key": "genre", "label": "小说类型", "default": "都市"},
            {"key": "protagonist", "label": "主角", "default": ""},
            {"key": "cover_style", "label": "封面风格", "default": "酷炫"},
        ],
        "examples": ["都市酷炫风", "仙侠古风"],
    },
    {
        "id": "finish_book",
        "category": "special",
        "name": "准备完结",
        "description": "帮你规划大结局",
        "icon": "flag",
        "prompt": "我准备完结这本书了。帮我规划一下：还有哪些伏笔要回收？哪些人物要交代？大结局怎么写才圆满？",
        "params": [],
        "examples": ["大结局规划"],
    },
    {
        "id": "rewrite",
        "category": "special",
        "name": "改稿重写",
        "description": "不满意，重新写",
        "icon": "refresh",
        "prompt": "这一章我不满意，帮我重新写一版。这次要{new_direction}。",
        "params": [
            {"key": "new_direction", "label": "新方向", "default": "更爽一点"},
        ],
        "examples": ["更爽一点", "更虐一点"],
    },
]


def get_categories():
    """获取场景分类列表"""
    return SCENE_CATEGORIES


def get_templates(category: str = None):
    """获取场景模板列表"""
    if category:
        return [t for t in SCENE_TEMPLATES if t["category"] == category]
    return SCENE_TEMPLATES


def get_template(template_id: str):
    """获取单个场景模板"""
    for t in SCENE_TEMPLATES:
        if t["id"] == template_id:
            return t
    return None


def render_prompt(template_id: str, params: dict = None):
    """
    渲染场景模板提示词
    
    Args:
        template_id: 模板ID
        params: 参数字典
        
    Returns:
        渲染后的提示词
    """
    template = get_template(template_id)
    if not template:
        return None
    
    prompt = template["prompt"]
    if params:
        for key, value in params.items():
            prompt = prompt.replace(f"{{{key}}}", str(value))
    
    return prompt
