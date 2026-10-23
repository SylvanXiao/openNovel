# -*- coding: utf-8 -*-
"""
章节AI润色路由
提供章节内容的AI润色、检查和优化功能
"""
import os
import logging
from typing import Optional, Dict

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from src.api.deps import project_manager, _validate_project_id, require_auth, model_manager

router = APIRouter(tags=["章节润色"])

logger = logging.getLogger(__name__)


class PolishRequest(BaseModel):
    """润色请求"""
    content: str
    polish_type: str = "general"  # general/plot_check/detail_enhance/rhythm
    style: Optional[str] = ""
    genre: Optional[str] = ""


class PolishResult(BaseModel):
    """润色结果"""
    success: bool
    original: str
    polished: str
    suggestions: list
    word_count_before: int
    word_count_after: int


def _fallback_polish(content: str, polish_type: str) -> Dict:
    """
    离线兜底润色（规则模板）
    当AI模型不可用时使用
    """
    suggestions = []
    polished = content
    
    if polish_type == "plot_check":
        # 简单逻辑检查
        lines = content.split('\n')
        if len(lines) < 10:
            suggestions.append("章节内容较短，建议补充更多情节发展")
        if not any('？' in line or '?' in line for line in lines[-20:]):
            suggestions.append("章末缺少悬念或钩子，建议在结尾设置冲突或疑问")
    
    elif polish_type == "detail_enhance":
        # 检查是否缺少描写
        if '走' in content and '脚步' not in content:
            suggestions.append("可补充动作细节描写，如'脚步沉稳'、'快步前行'等")
        if '说' in content and any(x in content for x in ['愤怒', '开心', '悲伤']):
            suggestions.append("情绪描写可更细腻，用动作和神态代替直接说情绪")
    
    elif polish_type == "rhythm":
        # 节奏检查
        paragraphs = [p for p in content.split('\n\n') if p.strip()]
        long_paras = [p for p in paragraphs if len(p) > 300]
        if long_paras:
            suggestions.append(f"发现{len(long_paras)}个过长段落，建议拆分，增加阅读节奏")
    
    elif polish_type == "general":
        # 通用检查
        if '然后' in content:
            suggestions.append("'然后'使用较多，可适当替换为更自然的连接词")
        if '非常' in content:
            suggestions.append("'非常'使用较多，建议用更具体的描写代替")
    
    return {
        "polished": polished,
        "suggestions": suggestions,
        "mode": "fallback"
    }


@router.post("/projects/{project_id}/polish")
async def polish_chapter(project_id: str, request: PolishRequest,
                          user: dict = Depends(require_auth)):
    """
    章节AI润色
    
    polish_type:
    - general: 通用润色
    - plot_check: 逻辑情节检查
    - detail_enhance: 细节描写增强
    - rhythm: 节奏调整
    """
    project_id = _validate_project_id(project_id)
    
    if not request.content.strip():
        raise HTTPException(status_code=400, detail="章节内容不能为空")
    
    original = request.content
    word_before = len(original)
    
    # 构建润色提示词
    prompts = {
        "general": f"""请润色以下小说章节内容，优化文笔表达，使其更流畅自然，保持原意不变：

风格：{request.style or '流畅自然'}
类型：{request.genre or '小说'}

内容：
{original[:2000]}

请输出润色后的内容和修改建议：""",
        
        "plot_check": f"""请检查以下小说章节的情节逻辑，找出不合理的地方：

类型：{request.genre or '小说'}

内容：
{original[:2000]}

请列出：
1. 逻辑漏洞
2. 前后矛盾
3. 建议修改的地方""",
        
        "detail_enhance": f"""请为以下小说章节补充细节描写，让场景和人物更生动：

类型：{request.genre or '小说'}

内容：
{original[:2000]}

请输出增强后的内容，并说明补充了哪些细节：""",
        
        "rhythm": f"""请分析以下小说章节的节奏，调整段落长短，让阅读更舒适：

内容：
{original[:2000]}

请输出调整节奏后的内容，并说明调整了哪些地方：""",
    }
    
    prompt = prompts.get(request.polish_type, prompts["general"])
    
    # 调用AI模型
    polished = ""
    suggestions = []
    mode = "fallback"
    
    try:
        if model_manager and hasattr(model_manager, 'chat'):
            response = await model_manager.chat(prompt, temperature=0.7)
            if response:
                polished = response
                mode = "ai"
                # 简单解析建议（如果有）
                if '建议' in polished or '修改' in polished:
                    suggestions.append("AI已完成润色，请查看详细结果")
    except Exception as e:
        logger.warning(f"AI润色失败，使用兜底模式: {e}")
    
    # 如果AI失败，使用兜底
    if not polished:
        result = _fallback_polish(original, request.polish_type)
        polished = result["polished"]
        suggestions = result["suggestions"]
        mode = "fallback"
    
    return {
        "success": True,
        "original": original,
        "polished": polished,
        "suggestions": suggestions,
        "word_count_before": word_before,
        "word_count_after": len(polished),
        "mode": mode,
        "polish_type": request.polish_type,
    }


@router.post("/projects/{project_id}/polish/full")
async def full_polish(project_id: str, request: PolishRequest,
                       user: dict = Depends(require_auth)):
    """
    完整润色（综合所有维度）
    一次性执行：通用润色 + 逻辑检查 + 细节增强 + 节奏调整
    """
    project_id = _validate_project_id(project_id)
    
    results = {}
    all_suggestions = []
    
    for ptype in ["general", "plot_check", "detail_enhance", "rhythm"]:
        req = PolishRequest(
            content=request.content,
            polish_type=ptype,
            style=request.style,
            genre=request.genre,
        )
        result = await polish_chapter(project_id, req, user)
        results[ptype] = result
        all_suggestions.extend(result.get("suggestions", []))
    
    return {
        "success": True,
        "original": request.content,
        "results": results,
        "all_suggestions": all_suggestions,
        "total_suggestions": len(all_suggestions),
    }
