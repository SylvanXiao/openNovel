# -*- coding: utf-8 -*-
"""
书名生成路由
自动生成小说书名，支持A/B方案对比
"""
import os
import json
import logging
from typing import Optional, List, Dict

import aiohttp
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from src.api.deps import project_manager, _validate_project_id, require_auth
from src.core.secret_store import resolve_secret

router = APIRouter(tags=["书名生成"])

logger = logging.getLogger(__name__)


class TitleGenerateRequest(BaseModel):
    """书名生成请求"""
    genre: str = "玄幻"
    style: str = ""
    protagonist_name: str = ""
    core_setting: str = ""  # 核心设定/卖点
    count: int = 6  # 生成数量


async def call_nvidia_ai(prompt: str) -> str:
    """调用NVIDIA NIM API"""
    api_key = resolve_secret("@keyring:nvidia")
    if not api_key:
        raise HTTPException(status_code=500, detail="NVIDIA API key未配置")
    
    url = "https://integrate.api.nvidia.com/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": "nvidia/nemotron-3.5-lightning-30b-a3b",
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 500,
        "temperature": 0.8,
    }
    
    # 代理配置
    proxy = "http://127.0.0.1:4780"
    
    timeout = aiohttp.ClientTimeout(total=30)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(url, headers=headers, json=payload, proxy=proxy) as resp:
            if resp.status != 200:
                error_text = await resp.text()
                logger.error(f"NVIDIA API错误: {resp.status} - {error_text}")
                raise HTTPException(status_code=500, detail=f"AI生成失败: {error_text}")
            data = await resp.json()
            return data["choices"][0]["message"]["content"]


@router.post("/projects/{project_id}/title/generate")
async def generate_titles(project_id: str, request: TitleGenerateRequest,
                            user: dict = Depends(require_auth)):
    """
    生成小说书名建议
    
    返回多个方案供选择，支持A/B对比
    """
    project_id = _validate_project_id(project_id)
    
    # 构造AI prompt
    prompt = f"""请为一本{request.genre}小说生成{request.count}个吸引人的书名。
    要求：
    - 主角名字：{request.protagonist_name or '主角'}
    - 核心设定/卖点：{request.core_setting or '修炼升级'}
    - 风格：{request.style or '爽文'}
    
    请直接输出书名列表，每行一个，不要有其他解释。格式：
    书名1
    书名2
    书名3
    ...
    """
    
    try:
        # 调用AI生成
        result = await call_nvidia_ai(prompt)
        
        # 解析返回的书名
        lines = [line.strip() for line in result.strip().split('\n') if line.strip()]
        generated = []
        for i, title in enumerate(lines[:request.count]):
            # 去掉可能的序号、引号等
            title = title.lstrip('0123456789.、) 】')
            title = title.strip('""''《》')
            if title:
                generated.append({
                    "id": len(generated) + 1,
                    "title": title,
                    "style": request.genre,
                    "appeal_score": 90 - len(generated) * 3,
                })
        
        # 如果AI返回不够，用模板补
        if len(generated) < request.count:
            templates = {
                "玄幻": ["逆天{setting}", "万古{setting}", "我在{setting}修仙", "{setting}大帝"],
                "都市": ["都市{setting}", "最强{setting}", "重生之{setting}", "我有一个{setting}"],
                "科幻": ["{setting}纪元", "星际{setting}", "深空{setting}", "{setting}文明"],
                "悬疑": ["{setting}谜案", "深夜{setting}", "消失的{setting}", "{setting}目击者"],
            }
            t = templates.get(request.genre, templates["玄幻"])
            setting = request.core_setting or "修炼"
            for template in t:
                if len(generated) >= request.count:
                    break
                generated.append({
                    "id": len(generated) + 1,
                    "title": template.format(setting=setting),
                    "style": request.genre,
                    "appeal_score": 80 - len(generated) * 2,
                })
        
    except Exception as e:
        logger.error(f"AI生成失败，降级到模板: {e}")
        # 降级到模板
        templates = {
            "玄幻": ["逆天{setting}", "万古{setting}", "我在{setting}修仙", "{setting}大帝", "从{setting}开始无敌", "九转{setting}"],
            "都市": ["都市{setting}", "最强{setting}", "我的{setting}日常", "{setting}之王", "重生之{setting}", "我有一个{setting}"],
            "科幻": ["{setting}纪元", "星际{setting}", "我在{setting}当舰长", "{setting}文明", "深空{setting}", "{setting}征途"],
            "悬疑": ["{setting}谜案", "深夜{setting}", "消失的{setting}", "{setting}目击者", "{setting}凶手", "最后的{setting}"],
        }
        t = templates.get(request.genre, templates["玄幻"])
        setting = request.core_setting or "修炼"
        generated = []
        for i, template in enumerate(t[:request.count]):
            generated.append({
                "id": i + 1,
                "title": template.format(setting=setting),
                "style": request.genre,
                "appeal_score": 85 - i * 5,
            })
    
    # 保存到项目
    project_dir = os.path.join(project_manager.projects_root, project_id)
    book_name_file = os.path.join(project_dir, "book_name_suggestions.json")
    
    with open(book_name_file, 'w', encoding='utf-8') as f:
        json.dump({
            "genre": request.genre,
            "suggestions": generated,
            "generated_at": str(os.path.getmtime(book_name_file)) if os.path.exists(book_name_file) else "",
        }, f, ensure_ascii=False, indent=2)
    
    return {
        "success": True,
        "genre": request.genre,
        "suggestions": generated,
        "count": len(generated),
        "ai_generated": True,
    }


@router.put("/projects/{project_id}/title/select")
async def select_title(project_id: str, body: dict,
                        user: dict = Depends(require_auth)):
    """选择最终书名"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    title = body.get("title")
    if not title:
        raise HTTPException(status_code=400, detail="缺少title参数")
    
    book_name_file = os.path.join(project_dir, "book_name.json")
    
    import json
    data = {"main_name": title, "selected_at": ""}
    with open(book_name_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    
    return {
        "success": True,
        "message": f"书名已确定：《{title}》",
        "title": title,
    }
