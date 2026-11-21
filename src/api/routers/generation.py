# -*- coding: utf-8 -*-
"""
创意生成路由（从 main.py 按域拆分生成，勿手改头部）
"""
import sys
import os
import json
import re
import asyncio
import logging
logger = logging.getLogger(__name__)
from collections import OrderedDict
from datetime import datetime
from typing import Optional, Dict, Any, List

from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends, Request, Header
from fastapi.responses import StreamingResponse, JSONResponse
from pydantic import BaseModel

from src.core import (
    ProjectManager, ModelManager, WorkflowEngine,
    Phase, PhaseResult, CreationMode, ProjectStatus, MemoryManager,
    MediaGenerator, MediaError,
)
from src.api.deps import (
    project_manager, model_manager, media_generator,
    workflow_engine, agents, memory_managers,
    get_memory_manager, _validate_project_id, require_auth,
    get_tracking_manager, get_truth_manager,
)
from src.core.auth import (
    UserRegister, UserLogin, User,
    register_user, login_user, get_user_by_token, add_project_to_user,
)
from src.agents import (
    ShijianAgent, QingceAgent, RensheAgent, BimoAgent,
    JiaoshenAgent, KeyuanAgent, ShiliaoAgent,
)

router = APIRouter(tags=["创意生成"])

INTENT_TYPES = {
    "write": "写新章节",
    "modify": "修改已有章节",
    "worldview": "世界观构建",
    "character": "角色设计",
    "outline": "大纲规划",
    "book_name": "书名讨论",
    "chat": "普通对话",
    "navigate": "导航/跳转",
    "batch_write": "批量写作",
}

class GenerateIdeasRequest(BaseModel):
    """生成灵感请求"""
    count: int = 5
    genre: Optional[str] = None

async def _duckduckgo_search(query: str, num_results: int = 5) -> list:
    """
    使用 DuckDuckGo 进行互联网搜索
    
    免费无需API Key的搜索方案
    """
    import httpx
    import urllib.parse
    
    results = []
    
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            # 使用 DuckDuckGo HTML 搜索
            encoded_query = urllib.parse.quote(query)
            url = f"https://html.duckduckgo.com/html/?q={encoded_query}"
            
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "text/html",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            }
            
            response = await client.get(url, headers=headers, follow_redirects=True)
            
            if response.status_code == 200:
                # 解析HTML提取搜索结果
                import re
                html = response.text
                
                # 提取搜索结果标题和摘要
                # DuckDuckGo HTML 格式
                result_pattern = r'<a[^>]*class="result__a"[^>]*>([^<]+)</a>.*?<a[^>]*class="result__snippet"[^>]*>([^<]*)</a>'
                matches = re.findall(result_pattern, html, re.DOTALL)
                
                for title, snippet in matches[:num_results]:
                    # 清理HTML实体
                    title = re.sub(r'<[^>]+>', '', title).strip()
                    snippet = re.sub(r'<[^>]+>', '', snippet).strip()
                    if title:
                        results.append({
                            "title": title,
                            "snippet": snippet[:200] if snippet else "",
                        })
                        
    except Exception as e:
        logger.warning(f"DuckDuckGo搜索失败 {query}: {e}")
    
    return results

@router.post("/generate-ideas")
async def generate_ideas(request: GenerateIdeasRequest, user: dict = Depends(require_auth)):
    """
    AI生成创作灵感
    
    先搜索互联网热门题材，再基于热点生成创意灵感
    """
    import re
    
    # 热门题材搜索关键词
    search_queries = [
        "2026年网文热门题材趋势",
        "起点中文网热门小说类型排行",
        "番茄小说畅销题材",
    ]
    
    # 收集热门题材信息
    hot_trends = []
    search_context = ""
    
    try:
        # 使用 DuckDuckGo 搜索热门题材
        for query in search_queries:
            try:
                results = await _duckduckgo_search(query, num_results=3)
                if results:
                    for item in results[:3]:
                        title = item.get("title", "")
                        snippet = item.get("snippet", "")
                        search_context += f"{title}\n{snippet}\n\n"
                        hot_trends.append(title)
            except Exception as e:
                logger.warning(f"搜索失败 {query}: {e}")
                continue
    except Exception as e:
        logger.warning(f"热门题材搜索出错: {e}")
    
    # 调用世建Agent生成灵感，带上搜索到的热门趋势作为上下文
    shijian = agents.get("世建")
    if not shijian:
        raise HTTPException(status_code=500, detail="Agent not available")
    
    # 构建任务，包含热门趋势信息
    task_data = {
        "task": "generate_ideas",
        "count": request.count,
        "genre": request.genre,
    }
    
    if search_context:
        task_data["market_trends"] = search_context
        task_data["hot_keywords"] = hot_trends[:10]
    
    result = await shijian.process(task_data)
    
    # 预设灵感兜底（AI 无结果/失败时使用）
    default_ideas = [
        "一个程序员意外穿越到修仙世界，用代码思维修炼功法，发现代码可以改写天道规则",
        "现代中医穿越到古代，用现代医学知识救死扶伤，却卷入宫廷阴谋",
        "普通大学生获得系统，可以穿越各个小说世界完成任务，逐渐发现世界真相",
        "退役特种兵重生回到高中时代，用前世记忆改变命运，却在关键时刻发现重生并非偶然",
        "职场小白获得「读心术」能力，在商界纵横捭阖，却发现这能力背后有惊天秘密",
        "科学家穿越到魔法世界，用科学解析魔法，引发魔法工业革命",
        "古代将军穿越到现代娱乐圈，成为功夫巨星，却发现自己只是棋子",
        "未来星际指挥官重生到现代，改写人类命运，却发现改变历史需要付出代价",
    ]
    
    if result.success:
        # 解析生成的灵感
        ideas = []
        lines = result.content.split('\n')
        for line in lines:
            line = line.strip()
            if line and len(line) > 10:
                # 移除编号前缀
                cleaned = re.sub(r'^[\d]+[.、)\]]\s*', '', line)
                if cleaned:
                    ideas.append(cleaned)
        
        if ideas:
            return {
                "ideas": ideas[:request.count],
                "market_trends": hot_trends[:5] if hot_trends else [],
                "source": "ai_with_web_search"
            }
        # AI 成功但解析为空 → 回退预设灵感，避免前端创意区空白
        return {
            "ideas": default_ideas[:request.count],
            "market_trends": hot_trends[:5] if hot_trends else [],
            "source": "fallback_empty"
        }
    else:
        # 返回预设灵感
        return {
            "ideas": default_ideas[:request.count],
            "market_trends": [],
            "source": "fallback"
        }

class ValidateIdeaRequest(BaseModel):
    """验证创意请求"""
    idea: str
    genre: Optional[str] = None

@router.post("/validate-idea")
async def validate_idea(request: ValidateIdeaRequest, user: dict = Depends(require_auth)):
    """
    验证用户创意的可行性和独特性
    
    分析创意的市场潜力，提供改进建议
    """
    try:
        # 调用世建和情策共同分析
        shijian = agents.get("世建")
        qingce = agents.get("情策")
        
        analysis = {
            "is_unique": True,
            "similar_works": [],
            "suggestion": "",
            "market_potential": "medium",
            "strengths": [],
            "improvements": [],
        }
        
        # 世建分析世界观独特性
        if shijian:
            result = await shijian.process({
                "task": "analyze_idea",
                "idea": request.idea,
                "genre": request.genre,
                "perspective": "世界观"
            })
            if result.success:
                # 解析分析结果
                content = result.content.lower()
                if "相似" in content or "类似" in content:
                    analysis["is_unique"] = False
                # 提取建议
                lines = result.content.split('\n')
                for line in lines:
                    line = line.strip()
                    if "建议" in line or "推荐" in line:
                        analysis["suggestion"] = line
                        break
                if not analysis["suggestion"]:
                    analysis["suggestion"] = "创意具有潜力，建议进一步明确故事核心冲突和主角成长线"
        
        # 情策分析剧情潜力
        if qingce:
            result = await qingce.process({
                "task": "analyze_idea",
                "idea": request.idea,
                "genre": request.genre,
                "perspective": "剧情"
            })
            if result.success:
                content = result.content
                # 简单判断市场潜力
                if "高" in content or "潜力" in content:
                    analysis["market_potential"] = "high"
                # 提取优点和改进点
                if "优点" in content or "亮点" in content:
                    analysis["strengths"].append("创意切入点独特")
                if "改进" in content or "注意" in content:
                    analysis["improvements"].append("建议增加明确的冲突点")
        
        # 如果没有获取到AI分析，使用默认值
        if not analysis["suggestion"]:
            analysis["suggestion"] = "您的创意聚焦点很有特色，建议进一步明确主角的成长目标和核心冲突。"
        
        return {"success": True, "analysis": analysis}
        
    except Exception as e:
        # 出错时返回基本验证结果
        return {
            "success": True,
            "analysis": {
                "is_unique": True,
                "similar_works": [],
                "suggestion": "创意验证通过，可以继续创作。",
                "market_potential": "medium",
                "strengths": ["创意有潜力"],
                "improvements": ["建议明确故事主线"],
            }
        }

class BookNameDiscuss(BaseModel):
    """书名讨论请求"""
    project_id: str
    user_idea: Optional[str] = ""  # 用户自己的想法（可选）
    context: Optional[str] = ""    # 额外背景信息

class GenerateBookNamesInput(BaseModel):
    """独立生成书名请求（不需要项目ID）"""
    context: Optional[str] = ""
    user_idea: Optional[str] = ""
    genre: Optional[str] = ""
    style: Optional[str] = ""
    protagonist: Optional[str] = "林渊"
    heroine: Optional[str] = "苏雨柔"
    idea: Optional[str] = ""
    outline: Optional[dict] = None

@router.post("/generate-book-names")
async def generate_book_names(request: GenerateBookNamesInput, user: dict = Depends(require_auth)):
    """
    独立生成书名建议（不需要项目ID）
    
    用于项目创建前的书名预生成
    """
    suggestions = []
    
    # 已存在书名集合（本项目库中其他项目已使用的书名），用于过滤重复推荐
    existing_names = set()
    try:
        for _p in project_manager.list_projects():
            _n = (_p.get("name") or "").strip().strip("《》").strip()
            if _n:
                existing_names.add(_n)
    except Exception:
        existing_names = set()
    
    # 构建上下文
    context_parts = []
    if request.genre:
        context_parts.append(f"类型：{request.genre}")
    if request.style:
        context_parts.append(f"风格：{request.style}")
    if request.idea:
        context_parts.append(f"构思：{request.idea}")
    if request.protagonist:
        context_parts.append(f"主角：{request.protagonist}")
    if request.heroine:
        context_parts.append(f"女主：{request.heroine}")
    
    context = " | ".join(context_parts) if context_parts else request.context
    
    try:
        # 并发调用 3 个 Agent（世界观/剧情/写作风格），避免串行 LLM 调用导致长时间等待
        async def _suggest_one(role: str, perspective: str):
            agent = agents.get(role)
            if not agent:
                return None
            result = await agent.process({
                "task": "suggest_book_name",
                "genre": request.genre,
                "style": request.style,
                "project_idea": request.idea or request.context,
                "user_idea": request.user_idea,
                "protagonist": request.protagonist,
                "heroine": request.heroine,
                "perspective": perspective,
            })
            if not result.success:
                return None
            return {
                "name": extract_book_name(result.content),
                "reason": result.content[:100] if len(result.content) > 100 else result.content,
                "agent": role,
            }

        shijian_s, qingce_s, bimo_s = await asyncio.gather(
            _suggest_one("世建", "世界观"),
            _suggest_one("情策", "剧情"),
            _suggest_one("笔墨", "写作风格"),
        )
        suggestions = [s for s in (shijian_s, qingce_s, bimo_s) if s]

        # 如果没有获取到建议，生成默认建议
        if not suggestions:
            hero = request.protagonist or "主角"
            suggestions = [
                {"name": f"{hero}传奇", "reason": "经典叙事风格", "agent": "世建"},
                {"name": f"{request.genre or '奇幻'}世界：{hero}", "reason": "点明题材", "agent": "情策"},
                {"name": f"{hero}的故事", "reason": "简洁直白", "agent": "笔墨"},
            ]
            
    except Exception as e:
        # 如果AI调用失败，返回基础建议
        hero = request.protagonist or "主角"
        suggestions = [
            {"name": f"{hero}传奇", "reason": "经典叙事风格", "agent": "世建"},
            {"name": f"{request.genre or '奇幻'}纪元", "reason": "结合题材设定", "agent": "情策"},
            {"name": f"{request.style or '轻松'}版{hero}", "reason": "符合风格", "agent": "笔墨"},
        ]
    
    # 过滤掉空书名与已在库中存在的书名（避免推荐重复/撞名）
    if existing_names:
        _clean = []
        for s in suggestions:
            nm = (s.get("name") or "").strip().strip("《》").strip()
            if nm and nm not in existing_names:
                _clean.append(s)
        suggestions = _clean
        # 若全部撞名/无效，追加一条本地可用的兜底（“书名+数字”保证唯一）
        if not suggestions:
            hero = request.protagonist or "主角"
            base = f"{hero}传奇"
            i = 2
            while f"{base}·{i}" in existing_names:
                i += 1
            suggestions = [{"name": f"{base}·{i}", "reason": "经典叙事风格（已去重）", "agent": "世建"}]
    
    return {"suggestions": suggestions}

@router.post("/projects/{project_id}/discuss-book-name")
async def discuss_book_name(project_id: str, request: BookNameDiscuss, user: dict = Depends(require_auth)):
    """
    AI团队讨论书名
    
    世建、情策、人设等Agent根据项目设定讨论生成书名建议
    """
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 加载记忆管理器
    get_memory_manager(project_id)
    
    # 读取创作构思
    project_dir = os.path.join(project_manager.projects_root, project_id)
    idea_file = os.path.join(project_dir, "idea.txt")
    project_idea = ""
    if os.path.exists(idea_file):
        with open(idea_file, "r", encoding="utf-8") as f:
            project_idea = f.read()
    
    # 收集各Agent的书名建议
    suggestions = []
    discussion_log = []
    
    # 1. 世建从世界观角度建议
    shijian = agents.get("世建")
    shijian_result = await shijian.process({
        "task": "suggest_book_name",
        "project_name": project_manager.current_project.name,
        "genre": project_manager.current_project.genre,
        "style": project_manager.current_project.style,
        "project_idea": project_idea or request.context,
        "user_idea": request.user_idea,
        "perspective": "世界观"
    })
    if shijian_result.success:
        suggestions.append({
            "name": extract_book_name(shijian_result.content),
            "reason": shijian_result.content,
            "agent": "世建",
            "perspective": "世界观"
        })
        discussion_log.append(f"【世建】：{shijian_result.content}")
    
    # 2. 情策从剧情角度建议
    qingce = agents.get("情策")
    qingce_result = await qingce.process({
        "task": "suggest_book_name",
        "project_name": project_manager.current_project.name,
        "genre": project_manager.current_project.genre,
        "style": project_manager.current_project.style,
        "project_idea": project_idea or request.context,
        "user_idea": request.user_idea,
        "perspective": "剧情"
    })
    if qingce_result.success:
        suggestions.append({
            "name": extract_book_name(qingce_result.content),
            "reason": qingce_result.content,
            "agent": "情策",
            "perspective": "剧情"
        })
        discussion_log.append(f"【情策】：{qingce_result.content}")
    
    # 3. 人设从角色角度建议
    renshe = agents.get("人设")
    renshe_result = await renshe.process({
        "task": "suggest_book_name",
        "project_name": project_manager.current_project.name,
        "genre": project_manager.current_project.genre,
        "style": project_manager.current_project.style,
        "project_idea": project_idea or request.context,
        "user_idea": request.user_idea,
        "perspective": "角色"
    })
    if renshe_result.success:
        suggestions.append({
            "name": extract_book_name(renshe_result.content),
            "reason": renshe_result.content,
            "agent": "人设",
            "perspective": "角色"
        })
        discussion_log.append(f"【人设】：{renshe_result.content}")
    
    # 4. 综合讨论 - 情策汇总各Agent建议，给出最终推荐
    final_result = await qingce.process({
        "task": "finalize_book_names",
        "suggestions": suggestions,
        "genre": project_manager.current_project.genre,
        "style": project_manager.current_project.style,
        "project_idea": project_idea or request.context,
        "user_idea": request.user_idea
    })
    
    final_names = []
    if final_result.success:
        final_names = parse_book_name_list(final_result.content)
        discussion_log.append(f"【综合讨论】：{final_result.content}")
    
    return {
        "success": True,
        "suggestions": suggestions,
        "final_recommendations": final_names,
        "discussion_log": discussion_log
    }

def extract_book_name(content: str) -> str:
    """从Agent响应中提取书名"""
    import re
    # 尝试匹配书名格式
    patterns = [
        r'书名[：:]\s*["「『]([^"」』]+)["」』]',
        r'推荐书名[：:]\s*["「『]([^"」』]+)["」』]',
        r'["「『]([^"」』]+)["」』]',
    ]
    for pattern in patterns:
        match = re.search(pattern, content)
        if match:
            return match.group(1)
    # 如果没有匹配到，返回第一行
    return content.split('\n')[0][:20]

def parse_book_name_list(content: str) -> List[Dict[str, str]]:
    """解析最终书名推荐列表"""
    import re
    names = []
    # 匹配编号列表
    pattern = r'(\d+)[\.、]\s*(.+?)(?=\d+[\.、]|$)'
    matches = re.findall(pattern, content, re.DOTALL)
    for num, text in matches:
        # 提取书名和理由
        name_match = re.search(r'["「『]([^"」』]+)["」』]', text)
        if name_match:
            names.append({
                "name": name_match.group(1),
                "reason": text.strip(),
                "rank": int(num)
            })
    # 如果解析失败，返回原始内容作为参考
    if not names:
        names = [{"name": content[:30], "reason": content, "rank": 1}]
    return names

class BookNameCheck(BaseModel):
    """书名检查请求"""
    book_name: str

@router.post("/book-name/check")
async def check_book_name(request: BookNameCheck, user: dict = Depends(require_auth)):
    """
    检查书名唯一性
    
    搜索起点、番茄、晋江、飞卢等平台，检查书名是否已存在
    """
    from src.utils.book_name_checker import check_book_name_unique
    
    try:
        result = await check_book_name_unique(request.book_name)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/book-name/alternatives")
async def get_book_name_alternatives(request: BookNameCheck, count: int = 5, user: dict = Depends(require_auth)):
    """
    获取替代书名建议
    
    根据输入书名生成多个可用的替代书名
    """
    from src.utils.book_name_checker import BookNameChecker
    
    try:
        checker = BookNameChecker()
        alternatives = await checker.generate_alternative_names(request.book_name, count)
        return {
            "original_name": request.book_name,
            "alternatives": alternatives
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class BookNameConfirm(BaseModel):
    """书名确认请求"""
    project_id: str
    book_name: str
    platform_names: Optional[Dict[str, str]] = None

@router.post("/projects/{project_id}/book-name")
async def confirm_book_name(project_id: str, request: BookNameConfirm, user: dict = Depends(require_auth)):
    """确认书名"""
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 保存书名配置
    project_dir = os.path.join(project_manager.projects_root, project_id)
    book_config = {
        "main_name": request.book_name,
        "platform_names": request.platform_names or {},
        "confirmed_at": datetime.now().isoformat()
    }
    with open(os.path.join(project_dir, "book_name.json"), "w", encoding="utf-8") as f:
        json.dump(book_config, f, ensure_ascii=False, indent=2)
    
    return {"success": True, "book_name": request.book_name}

class NamesConfirm(BaseModel):
    """主角名字确认请求"""
    project_id: str
    protagonist_name: str = "林渊"
    heroine_name: str = "苏雨柔"
    save_as_preference: bool = False

@router.post("/projects/{project_id}/names")
async def confirm_names(project_id: str, request: NamesConfirm, user: dict = Depends(require_auth)):
    """确认主角名字"""
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    project_dir = os.path.join(project_manager.projects_root, project_id)
    names_config = {
        "protagonist": request.protagonist_name,
        "heroine": request.heroine_name,
        "save_as_preference": request.save_as_preference,
        "confirmed_at": datetime.now().isoformat()
    }
    with open(os.path.join(project_dir, "names.json"), "w", encoding="utf-8") as f:
        json.dump(names_config, f, ensure_ascii=False, indent=2)
    
    return {
        "success": True, 
        "protagonist": request.protagonist_name,
        "heroine": request.heroine_name
    }

class GenerateOutlineRequest(BaseModel):
    """生成大纲请求"""
    idea: str = ""
    genre: str = "奇幻"
    style: str = "轻松幽默"
    protagonist: str = "林渊"
    heroine: str = ""
    target_words: int = 500000

class GenerateBooknamesRequest(BaseModel):
    """生成书名请求"""
    idea: str = ""
    genre: str = "奇幻"
    style: str = "轻松幽默"
    protagonist: str = "林渊"
    heroine: str = ""
    outline: Optional[Dict[str, Any]] = None

@router.post("/generate-outline")
async def generate_outline_api(request: GenerateOutlineRequest, user: dict = Depends(require_auth)):
    """
    AI生成大纲
    
    根据用户构思生成完整大纲
    """
    try:
        # 构建大纲生成prompt
        prompt = f"""你是OpenNovel的剧情策划师。请为以下小说构思创建一个完整的大纲。

## 基本信息
- 类型：{request.genre}
- 风格：{request.style}
- 主角：{request.protagonist}
- 女主：{request.heroine or '待定'}
- 目标字数：{request.target_words}字

## 核心构思
{request.idea or '用户暂未提供具体构思，请根据类型和风格自由发挥'}

## 输出要求
请按以下结构输出大纲：

# 核心设定
[一句话概括故事核心]

# 故事背景
[时代背景、世界设定]

# 主线剧情
[故事的主要发展脉络]

# 卷册规划
[按目标字数规划卷数，每卷包含主题和章节概要]

# 关键节点
[重要转折点、高潮、结局]

请输出完整大纲："""

        # 直接调用模型
        result = await model_manager.call_model(
            model_manager.role_model_map.get("情策", "glm-5"),
            prompt
        )
        
        if result.get("success"):
            content = result.get("response", "")
            outline = parse_outline_content(content, request)
            return {"success": True, "outline": outline, "raw_content": content}
        else:
            raise HTTPException(status_code=500, detail=result.get("error", "模型调用失败"))
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

def parse_outline_content(content: str, request: GenerateOutlineRequest) -> Dict[str, Any]:
    """解析AI生成的大纲内容"""
    import re
    
    # 尝试从内容中提取结构化信息
    outline = {
        "premise": "",
        "mainPlot": "",
        "volumes": [],
        "climax": "",
        "ending": ""
    }
    
    lines = content.split('\n')
    current_section = None
    current_volume = None
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
            
        # 识别核心设定
        if '核心设定' in line or '故事背景' in line or '前提' in line:
            current_section = 'premise'
        # 识别主线剧情
        elif '主线' in line or '故事梗概' in line:
            current_section = 'mainPlot'
        # 识别卷/篇章
        elif re.match(r'^[第卷][一二三四五六七八九十\d]+[卷篇]', line) or re.match(r'^\d+[\.、]\s*卷', line):
            current_section = 'volumes'
            volume_title = re.sub(r'^[第卷\s\d\.、]+', '', line).strip()
            if volume_title:
                current_volume = {"title": volume_title, "summary": "", "chapters": []}
                outline["volumes"].append(current_volume)
        # 识别高潮
        elif '高潮' in line:
            current_section = 'climax'
        # 识别结局
        elif '结局' in line or '尾声' in line:
            current_section = 'ending'
        # 收集内容
        elif current_section and line:
            if current_section == 'premise' and not outline["premise"]:
                outline["premise"] = line
            elif current_section == 'mainPlot':
                outline["mainPlot"] += line + " "
            elif current_section == 'volumes' and current_volume:
                if re.match(r'^第[一二三四五六七八九十\d]+章', line) or re.match(r'^\d+\.', line):
                    chapter = re.sub(r'^[第章节\s\d\.、]+', '', line).strip()
                    if chapter:
                        current_volume["chapters"].append(chapter)
                elif not current_volume["summary"]:
                    current_volume["summary"] = line
            elif current_section == 'climax':
                outline["climax"] += line + " "
            elif current_section == 'ending':
                outline["ending"] += line + " "
    
    # 如果解析失败，使用原始内容
    if not outline["premise"]:
        outline["premise"] = request.idea or f"{request.protagonist}的故事由此展开"
    if not outline["mainPlot"]:
        outline["mainPlot"] = content[:200] if len(content) > 200 else content
    if not outline["volumes"]:
        outline["volumes"] = [
            {"title": "起始篇", "summary": "故事的开始", "chapters": ["第一章", "第二章", "第三章"]},
            {"title": "发展篇", "summary": "矛盾深化", "chapters": ["第四章", "第五章"]},
            {"title": "高潮篇", "summary": "命运抉择", "chapters": ["第六章", "第七章"]},
            {"title": "终章", "summary": "新的开始", "chapters": ["最终章"]},
        ]
    if not outline["climax"]:
        outline["climax"] = "命运的关键时刻"
    if not outline["ending"]:
        heroine_str = f"与{request.heroine}" if request.heroine else ""
        outline["ending"] = f"{request.protagonist}{heroine_str}的故事告一段落，新的篇章即将开启"
    
    # 清理多余空格
    outline["mainPlot"] = outline["mainPlot"].strip()
    outline["climax"] = outline["climax"].strip()
    outline["ending"] = outline["ending"].strip()
    
    return outline

@router.post("/generate-booknames")
async def generate_booknames_api(request: GenerateBooknamesRequest, user: dict = Depends(require_auth)):
    """
    AI生成书名
    
    调用世建、情策、人设Agent讨论生成书名建议
    """
    try:
        suggestions = []
        
        # 构建上下文
        context = f"""
        类型：{request.genre}
        风格：{request.style}
        主角：{request.protagonist}
        女主：{request.heroine or '无'}
        核心构思：{request.idea}
        """
        if request.outline:
            context += f"\n大纲概要：{request.outline.get('premise', '')}"
        
        # 世建从世界观角度建议
        shijian = agents.get("世建")
        if shijian:
            result = await shijian.process({
                "task": "suggest_book_name",
                "context": context,
                "perspective": "世界观"
            })
            if result.success:
                name = extract_first_bookname(result.content)
                if name:
                    suggestions.append({
                        "name": name,
                        "reason": result.content[:100],
                        "agent": "世建"
                    })
        
        # 情策从剧情角度建议
        qingce = agents.get("情策")
        if qingce:
            result = await qingce.process({
                "task": "suggest_book_name",
                "context": context,
                "perspective": "剧情"
            })
            if result.success:
                name = extract_first_bookname(result.content)
                if name:
                    suggestions.append({
                        "name": name,
                        "reason": result.content[:100],
                        "agent": "情策"
                    })
        
        # 人设从角色角度建议
        renshe = agents.get("人设")
        if renshe:
            result = await renshe.process({
                "task": "suggest_book_name",
                "context": context,
                "perspective": "角色"
            })
            if result.success:
                name = extract_first_bookname(result.content)
                if name:
                    suggestions.append({
                        "name": name,
                        "reason": result.content[:100],
                        "agent": "人设"
                    })
        
        # 笔墨从文风角度建议
        bimo = agents.get("笔墨")
        if bimo:
            result = await bimo.process({
                "task": "suggest_book_name",
                "context": context,
                "perspective": "文风"
            })
            if result.success:
                name = extract_first_bookname(result.content)
                if name:
                    suggestions.append({
                        "name": name,
                        "reason": result.content[:100],
                        "agent": "笔墨"
                    })
        
        return {"success": True, "suggestions": suggestions}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

def extract_first_bookname(content: str) -> str:
    """从AI响应中提取第一个书名"""
    import re
    
    # 尝试多种格式
    patterns = [
        r'["「『]([^"」』]+)["」』]',
        r'书名[：:]\s*(.+?)(?:\n|$)',
        r'推荐[：:]\s*(.+?)(?:\n|$)',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, content)
        if match:
            name = match.group(1).strip()
            # 清理多余字符
            name = re.sub(r'^[《》\s]+', '', name)
            name = re.sub(r'[《》\s]+$', '', name)
            if len(name) >= 2 and len(name) <= 15:
                return name
    
    return ""

class IntentRecognitionRequest(BaseModel):
    """意图识别请求"""
    user_input: str
    project_id: Optional[str] = None
    current_phase: Optional[str] = None
    has_chapters: Optional[bool] = False

class ChatInput(BaseModel):
    """对话输入"""
    message: str
    project_id: Optional[str] = None
    context: Optional[Dict[str, Any]] = None

@router.post("/chat")
async def chat_with_coordinator(request: ChatInput, user: dict = Depends(require_auth)):
    """
    与协调者对话
    
    当意图识别失败时，调用此 API 进行一般性对话
    """
    try:
        # 构建对话上下文
        context_info = ""
        if request.project_id and request.project_id != "standalone":
            project_manager.load_project(request.project_id)
            if project_manager.current_project:
                context_info = f"""
当前项目信息：
- 书名：{project_manager.current_project.name}
- 类型：{project_manager.current_project.genre}
- 风格：{project_manager.current_project.style}
"""
        
        phase_info = ""
        if request.context and request.context.get("phase"):
            phase_names = {
                "init": "项目初始化",
                "worldview": "世界观构建",
                "characters": "角色设计",
                "outline": "大纲规划",
                "writing": "正文撰写",
                "review": "审核修订"
            }
            phase = request.context.get("phase")
            phase_info = f"\n当前阶段：{phase_names.get(phase, phase)}"
        
        prompt = f"""你是流光，OpenNovel 的创作协调者。你帮助用户进行小说创作。

{context_info}{phase_info}

用户说：{request.message}

请友好、专业地回复用户。如果用户想要：
- 写章节：告诉他们说「写第X章」
- 修改内容：告诉他们说「修改第X章：具体要求」
- 审核内容：告诉他们说「审核第X章」
- 构建设定：告诉他们可以「设计世界观」「创建角色」「生成大纲」

回复要简洁，不超过200字。"""

        # 使用模型路由器调用模型
        from src.core.model_router import ModelRouter
        
        # 使用绝对路径加载配置
        config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), "config", "agent-config.json")
        router = ModelRouter(config_path=config_path)
        
        # 检查是否有可用模型
        available = router.get_available_models()
        if not available:
            # 尝试加载模型
            router._load_config()
            available = router.get_available_models()
        
        if not available:
            return {
                "success": False,
                "response": "抱歉，我暂时无法处理您的请求。请稍后再试。",
                "error": "没有可用的模型"
            }
        
        result = await router.call(
            prompt=prompt,
            task_type="simple_chat",
            max_tokens=500
        )
        
        if result.success:
            return {
                "success": True,
                "response": result.content
            }
        else:
            return {
                "success": False,
                "response": "抱歉，我暂时无法处理您的请求。请稍后再试。",
                "error": result.error,
                "error_code": result.error_code,
            }
            
    except Exception as e:
        return {
            "success": False,
            "response": f"处理请求时出错：{str(e)}",
            "error": str(e)
        }

@router.post("/intent/recognize")
async def recognize_intent(request: IntentRecognitionRequest, user: dict = Depends(require_auth)):
    """
    使用大模型识别用户意图并返回执行指令
    
    完全由大模型理解用户意图，不使用硬编码意图类型
    """
    try:
        # 获取项目信息
        project_info = ""
        chapter_count = 0
        if request.project_id and request.project_id != "standalone":
            project_manager.load_project(request.project_id)
            if project_manager.current_project:
                # 统计章节数
                project_dir = os.path.join(project_manager.projects_root, request.project_id)
                chapters_dir = os.path.join(project_dir, "章节")
                if os.path.exists(chapters_dir):
                    for vol in os.listdir(chapters_dir):
                        vol_path = os.path.join(chapters_dir, vol)
                        if os.path.isdir(vol_path):
                            chapter_count += len([f for f in os.listdir(vol_path) if f.endswith('.md')])
                
                # 加载主角名字
                names_file = os.path.join(project_dir, "names.json")
                protagonist_name = "林渊"
                heroine_name = "苏雨柔"
                if os.path.exists(names_file):
                    with open(names_file, "r", encoding="utf-8") as f:
                        names = json.load(f)
                        protagonist_name = names.get("protagonist", "林渊")
                        heroine_name = names.get("heroine", "苏雨柔")
                
                project_info = f"""
当前项目：
- 书名：{project_manager.current_project.name}
- 类型：{project_manager.current_project.genre}
- 风格：{project_manager.current_project.style}
- 章节数：{chapter_count}
- 主角：{protagonist_name}
- 女主：{heroine_name}
"""
        
        # 构建意图识别提示 - 不再硬编码意图类型，让大模型自由理解
        prompt = f"""你是流光，OpenNovel的智能助手，帮助用户进行小说创作。

用户输入：{request.user_input}

当前状态：
- 项目阶段：{request.current_phase or '未知'}
- 是否有章节：{'是' if request.has_chapters else '否'}
{project_info}

请分析用户的意图，判断他们想要做什么。根据用户的表述，自然地理解他们想要执行的操作：

- 如果用户说"开始写作"、"写第一章"、"开始写"、"写作"等，表示要写章节，action为"write"
- 如果用户想续写下一章，action为"write"
- 如果用户想修改已有章节，action为"modify"
- 如果用户想审核章节，action为"review"
- 如果用户想根据审核意见修改，action为"revise"
- 如果用户想批量写多个章节，action为"batch_write"
- 如果用户想构建世界观，action为"worldview"
- 如果用户想设计角色，action为"character"
- 如果用户想生成大纲，action为"outline"
- 如果用户想检查或查询数据，action为"check"
- 如果用户想重命名章节标题，action为"rename_title"
- 如果用户想重新生成所有标题，action为"regenerate_titles"
- 如果用户想查设定、查世界观/角色信息（"查一下设定"、"世界观里怎么写的"等），action为"query_setting"（插件/MCP：设定库查询）
- 如果用户想找灵感、翻灵感库（"找找灵感"、"查灵感卡"等），action为"idea_search"（插件/MCP：灵感宝库）
- 如果用户想知道字数/进度/连载节奏（"写了多少字"、"进度如何"等），action为"chapter_stats"（插件/MCP：章节统计）
- 如果用户想发布章节/上架到平台（"发布这章"、"上架"等），action为"publish"（插件/MCP：平台发布助手）
- 如果用户想要创作灵感（"给点灵感"、"想个点子"等），action为"generate_idea"（技能：灵感策划）
- 如果用户想创建/设置定时任务（"每天9点检查违禁词"、"每天早上写一章"、"定时发布"、"提醒我"等），action为"schedule_create"（技能：定时任务；params记录schedule_title/schedule_freq/schedule_cron/schedule_action/schedule_phase）
- 如果用户想查看定时任务（"有哪些定时任务"、"我的定时任务"、"定时任务列表"），action为"schedule_list"
- 如果用户想暂停或恢复定时任务（"停掉定时任务"、"暂停"、"恢复"、"启用"），action为"schedule_toggle"（params.schedule_title 或 schedule_id 用于定位）
- 如果用户想修改定时任务（"把X改成8点"、"改成每周"），action为"schedule_update"
- 如果用户想删除定时任务（"删掉定时任务"、"移除"），action为"schedule_delete"
- 如果用户说"下一步"、"继续"、"进入下一阶段"等，表示纯流程转换，action为"navigate"
- 如果是普通对话、提问、闲聊，action为"chat"

请返回JSON格式：
{{
  "action": "根据用户意图判断的操作类型",
  "params": {{
    "volume": 卷号（数字，如1）,
    "chapter": 章号（数字，如3）,
    "instruction": "修改指令",
    "check_type": "检查类型",
    "query": "查询内容",
    "new_title": "新标题",
    "review_all": true/false,
    "schedule_title": "定时任务名称",
    "schedule_freq": "每日/每周/仅执行一次/自定义周期",
    "schedule_time": "执行时间（如9点）",
    "schedule_cron": "cron表达式（自定义周期时，分 时 日 月 周）",
    "schedule_action": "到期动作（执行任务/发布检查/生成灵感）",
    "schedule_phase": "产出阶段（章节/大纲/设定/人物/审校）",
    "schedule_id": "定时任务ID（修改/暂停/删除时定位）"
  }},
  "reply": "给用户的简短回复（确认理解并告知将执行的操作）",
  "confidence": 0.95
}}

【重要规则】
1. 如果用户指定了章节号，提取为数字
2. 如果用户说"修改"但没指定章节，用最新章节
3. 如果用户问「哪个章节有问题」「检查主角名字」等，用 check 操作
4. confidence范围0-1
5. 只返回JSON，不要其他内容"""

        from src.core.model_router import ModelRouter
        
        config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), "config", "agent-config.json")
        router = ModelRouter(config_path=config_path)

        # v1.40 识别稳定性兜底：模型偶发解析失败（回退 chat）时重试一次
        # F4 修复：两次尝试（每次最长 300s）叠加会导致意图识别分钟级阻塞；
        # 外层包 45s 总超时，超时立即降级为 chat 意图，不让用户长时间等待。
        last_err: Optional[str] = None

        async def _recognize_attempts():
            inner_err: Optional[str] = None
            for attempt in (0, 1):
                _prompt = prompt if attempt == 0 else prompt + "\n（上次未能准确识别，请严格按上述 action 列表输出 JSON，不要返回 chat 以外的兜底）"
                result = await router.call(
                    prompt=_prompt,
                    task_type="intent_parse",
                    max_tokens=4096,
                    preferred_model=_preferred_model()
                )
                if result.success:
                    # json 已在文件顶部导入
                    json_match = re.search(r'\{[\s\S]*\}', result.content)
                    if json_match:
                        try:
                            intent_data = json.loads(json_match.group())
                            action = intent_data.get("action", "chat")
                            # 只有明确非 chat（或高置信度）才接受，避免偶发失败直接吞掉
                            if action != "chat" or float(intent_data.get("confidence", 0.3) or 0.3) >= 0.6:
                                params = intent_data.get("params", {})
                                reply = intent_data.get("reply", "好的，我来处理您的请求。")
                                confidence = intent_data.get("confidence", 0.5)

                                # 智能参数补充
                                if action in ["write", "modify", "review", "revise"]:
                                    if "volume" not in params:
                                        params["volume"] = 1
                                    if "chapter" not in params:
                                        if action == "review":
                                            params["review_all"] = True
                                        else:
                                            params["chapter"] = 1

                                # v1.40 确认边界：外部副作用 / 高风险动作需前端确认，只读自动执行
                                from src.core.capability_registry import policy_for
                                _need = policy_for(action).get("policy") in ("confirm", "block")

                                return {
                                    "success": True,
                                    "intent": action,
                                    "action": action,
                                    "params": params,
                                    "reply": reply,
                                    "confidence": confidence,
                                    "need_frontend_action": _need,
                                }, None
                        except json.JSONDecodeError:
                            pass
                else:
                    inner_err = result.error if hasattr(result, "error") else None
            return None, inner_err

        try:
            hit, last_err = await asyncio.wait_for(_recognize_attempts(), timeout=45)
            if hit:
                return hit
        except asyncio.TimeoutError:
            # F4：总超时降级——不阻塞对话，按普通对话处理并透出原因
            return {
                "success": True,
                "intent": "chat",
                "action": "chat",
                "params": {},
                "reply": "意图识别响应超时，已按普通对话处理，请稍后再试。",
                "confidence": 0.3,
                "model_error": "intent_recognize_timeout(>45s)",
            }
        
        # 解析失败（重试后仍 chat / 低置信度 / 模型不可用），返回chat意图并透出原因
        if last_err:
            return {
                "success": True,
                "intent": "chat",
                "action": "chat",
                "params": {},
                "reply": f"模型服务暂不可用：{last_err[:160]}",
                "confidence": 0.3,
                "model_error": last_err[:300],
            }
        return {
            "success": True,
            "intent": "chat",
            "action": "chat",
            "params": {},
            "reply": "我理解您想要做什么，请稍等...",
            "confidence": 0.3
        }
        
    except Exception as e:
        return {
            "success": False,
            "intent": "chat",
            "action": "chat",
            "params": {},
            "reply": f"处理请求时遇到问题：{str(e)}",
            "confidence": 0.0,
            "error": str(e)
        }


# ══════════════════ v1.38 意图执行（半自动确认后真实执行 + 自动调用技能） ══════════════════

# 意图 → 技能映射（基于能力市场已安装技能，动作级推荐）
_SKILL_BY_ACTION = {
    "write": "叙事引擎技能（规划→编排→写作→审计→修订）",
    "modify": "叙事引擎技能 · 修订模式",
    "revise": "叙事引擎技能 · 修订模式",
    "review": "叙事引擎技能 · 审校模式",
    "batch_write": "叙事引擎技能 · 批量写作",
    "outline": "书籍规划与润色技能（大纲模板）",
    "worldview": "书籍规划与润色技能（世界观构建）",
    "character": "书籍规划与润色技能（角色设计）",
    "rename_title": "章节管理技能（标题重命名）",
    "regenerate_titles": "章节管理技能（标题批量重生成）",
    "check": "叙事引擎技能 · 一致性检查",
    "schedule_create": "定时任务技能（创建）",
    "schedule_list": "定时任务技能（查询）",
    "schedule_toggle": "定时任务技能（暂停 / 恢复）",
    "schedule_update": "定时任务技能（修改）",
    "schedule_delete": "定时任务技能（删除）",
}


def _project_chapter_path(project_id: str, volume: int, chapter: int) -> str:
    """章节文件路径（与 extras.py 写入链路一致）。"""
    project_dir = os.path.join(project_manager.projects_root, project_id)
    return os.path.join(project_dir, "章节", f"卷{volume}", f"第{chapter:03d}章.md")


def _project_meta(project_id: str) -> dict:
    """读取项目设定（书名 / 主角 / 女主 / 每章目标字数）。"""
    meta = {"name": "", "protagonist": "林渊", "heroine": "苏雨柔", "chapter_words": 2500}
    if project_id and os.path.isdir(os.path.join(project_manager.projects_root, project_id)):
        pj = os.path.join(project_manager.projects_root, project_id, "project.json")
        if os.path.exists(pj):
            try:
                with open(pj, "r", encoding="utf-8") as f:
                    pdata = json.load(f)
                meta["chapter_words"] = int(pdata.get("chapter_words") or 2500)
            except Exception:  # noqa: BLE001
                pass
        project_manager.load_project(project_id)
        if project_manager.current_project:
            meta["name"] = project_manager.current_project.name
        names_file = os.path.join(project_manager.projects_root, project_id, "names.json")
        if os.path.exists(names_file):
            with open(names_file, "r", encoding="utf-8") as f:
                names = json.load(f)
                meta["protagonist"] = names.get("protagonist", meta["protagonist"])
                meta["heroine"] = names.get("heroine", meta["heroine"])
    return meta


def _backup_version(project_id: str, volume: int, chapter: int, content: str) -> str:
    """整章覆写前版本备份（版本记录/卷N/第N章/v_时间戳.md），返回版本号。"""
    project_dir = os.path.join(project_manager.projects_root, project_id)
    version_dir = os.path.join(project_dir, "版本记录", f"卷{volume}", f"第{chapter:03d}章")
    os.makedirs(version_dir, exist_ok=True)
    vid = f"v_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    with open(os.path.join(version_dir, f"{vid}.md"), "w", encoding="utf-8") as f:
        f.write(content)
    return vid


def _load_project_setting_context(pid: str, budget_chars: int = 2400) -> str:
    """v1.45：加载项目设定库（世界观/角色/大纲）+ 最近章节前文，供章节写入 prompt 注入。
    与 extras._load_project_setting_context 同构；失败静默降级为空串。"""
    try:
        root = os.path.join(project_manager.projects_root, pid)
        if not os.path.isdir(root):
            return ""
        chunks = []
        setting_dir = os.path.join(root, "设定库")
        for fname, label in (("世界观.md", "世界观设定"), ("角色.md", "角色档案"), ("大纲.md", "故事大纲")):
            p = os.path.join(setting_dir, fname)
            if os.path.exists(p):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        txt = f.read().strip()
                except Exception:  # noqa: BLE001
                    continue
                if txt:
                    chunks.append(f"【{label}】\n{txt[: max(200, budget_chars // 3)]}")
        chap_dir = os.path.join(root, "章节")
        if os.path.isdir(chap_dir):
            files = []
            for vol in sorted(os.listdir(chap_dir)):
                vdir = os.path.join(chap_dir, vol)
                if os.path.isdir(vdir):
                    for fn in sorted(os.listdir(vdir)):
                        if fn.endswith(".md"):
                            files.append(os.path.join(vdir, fn))
            for p in files[-2:]:
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        txt = f.read().strip()
                except Exception:  # noqa: BLE001
                    continue
                if txt:
                    chunks.append(f"【前文章节 {os.path.basename(p)}】\n{txt[: max(200, budget_chars // 5)]}")
        return "\n\n".join(chunks)
    except Exception:  # noqa: BLE001
        return ""


def _preferred_model() -> Optional[str]:
    """首选模型：OPENNOVEL_PREFERRED_MODEL 可覆盖，未设置则交由路由自动挑选（不再硬编码某个模型 ID）。"""
    return os.getenv("OPENNOVEL_PREFERRED_MODEL") or None


async def _llm(prompt: str, task_type: str = "intent_parse", max_tokens: int = 900) -> str:
    """调模型路由（tokenhub / 用户配置）。"""
    from src.core.model_router import ModelRouter
    config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), "config", "agent-config.json")
    router = ModelRouter(config_path=config_path)
    available = router.get_available_models()
    if not available:
        router._load_config()
    result = await router.call(prompt=prompt, task_type=task_type, max_tokens=max_tokens,
                               preferred_model=_preferred_model())
    return result.content if result.success else ""


_SETTING_FILE = {"大纲": "大纲.md", "设定": "世界观.md", "人物": "角色.md", "审校": "审校意见.md",
                 "outline": "大纲.md", "worldview": "世界观.md", "character": "角色.md", "review": "审校意见.md"}


def _persist_setting(pid: str, kind: str, content: str, append: bool = False) -> str:
    """把生成内容落盘到项目设定库：projects/<pid>/设定库/<kind>.md（大纲/世界观/角色覆写最新；审校追加带时间戳）。
    返回落盘相对路径；失败返回空串。"""
    try:
        from src.api.deps import project_manager
        fname = _SETTING_FILE.get(kind)
        if not fname:
            return ""
        d = os.path.join(project_manager.projects_root, pid, "设定库")
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, fname)
        if append:
            with open(path, "a", encoding="utf-8") as f:
                f.write(f"\n\n--- {datetime.now().strftime('%Y-%m-%d %H:%M')} ---\n{content.strip()}\n")
        else:
            with open(path, "w", encoding="utf-8") as f:
                f.write(content.strip())
        return f"设定库/{fname}"
    except Exception:  # noqa: BLE001
        return ""


class IntentExecuteRequest(BaseModel):
    project_id: Optional[str] = None
    intent: Dict[str, Any]   # recognize_intent 返回的 intent/action/params/reply
    confirmed: bool = False  # 二次确认执行（确认卡片同意后携带）


def _confirm_guard(action: str, params: Dict[str, Any], user_policy: str, confirmed: bool,
                   cap_name: str, side_effect: str, desc: str, target: str) -> Optional[Dict[str, Any]]:
    """三档确认守卫：档位 auto 或已确认 → 返回 None（放行执行）；否则返回需确认响应。"""
    from src.core.capability_registry import resolve_policy
    eff = resolve_policy(side_effect, user_policy)
    if eff == "auto" or confirmed:
        return None
    level_label = {"auto": "A · 完全自动", "balanced": "B · 敏感才确认（默认）", "confirm": "C · 全部确认"}.get(user_policy, user_policy)
    return {
        "success": True, "action": action, "capability": cap_name,
        "policy": "confirm", "requires_confirmation": True, "level": user_policy,
        "result_text": f"该操作将调用「{cap_name}」（{desc}），当前档位为 {level_label}，需你确认后执行",
        "preview": f"操作：{desc}｜目标：{target}｜影响：{'对外可见 / 写入外部系统' if side_effect in ('external_write', 'dangerous') else '写入平台内部（可回滚）'}",
        "skill_used": _SKILL_BY_ACTION.get(action),
    }


def _user_policy(user: dict) -> str:
    pol = (user or {}).get("agent_policy", "balanced")
    return pol if pol in ("auto", "balanced", "confirm") else "balanced"


async def _run_local_ability(cap: dict, params: Dict[str, Any], pid: Optional[str],
                             action: str, reply: str = "") -> Dict[str, Any]:
    """v1.56：已安装能力（含本地新增）运行时真实执行器，双通道：
      1) command 通道：能力 config.command 为本地命令（如 'python scripts/demo.py'），
         subprocess 执行，stdin 传 JSON {project_id, project_dir, action, instruction, params}，
         stdout 截断返回（用户消息只进 stdin JSON，不拼命令行，避免注入）。
      2) 注入式通道：无 command 时，用能力描述 + 用户指令调 LLM 产出（如实标注「本地能力 · 注入式执行」，
         开源 / 离线场景可挂任意 prompt 型能力）。
    返回 execute_intent 同构响应；任何异常都回退注入式或失败说明，不裸抛。"""
    item = cap.get("_item") or {}
    config = item.get("config") or {}
    command = (config.get("command") or "").strip()
    cwd = os.path.join(project_manager.projects_root, pid) if pid and os.path.isdir(
        os.path.join(project_manager.projects_root, pid)) else None
    if command:
        try:
            import subprocess
            payload = json.dumps({
                "project_id": pid, "project_dir": cwd,
                "action": action, "instruction": params.get("instruction", ""),
                "params": params, "message": reply,
            }, ensure_ascii=False)
            proc = await asyncio.wait_for(
                asyncio.create_subprocess_exec(
                    *command.split(), cwd=cwd,
                    stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.STDOUT,
                ), timeout=60,
            )
            out, _ = await proc.communicate(payload.encode("utf-8"))
            text = (out or b"").decode("utf-8", "replace").strip()
            if proc.returncode != 0:
                return {"success": False, "action": action, "capability": cap.get("name"),
                        "result_text": f"本地能力「{cap.get('name')}」命令执行失败（exit {proc.returncode}）：{text[:200]}",
                        "detail": text[:1200], "runtime": "command"}
            return {"success": True, "action": action, "capability": cap.get("name"),
                    "result_text": f"已执行本地能力「{cap.get('name')}」（命令式）：{text[:180]}",
                    "detail": text[:2000], "runtime": "command"}
        except asyncio.TimeoutError:
            return {"success": False, "action": action, "capability": cap.get("name"),
                    "result_text": f"本地能力「{cap.get('name')}」命令执行超时（60s）", "runtime": "command"}
        except Exception as e:  # noqa: BLE001
            return {"success": False, "action": action, "capability": cap.get("name"),
                    "result_text": f"本地能力「{cap.get('name')}」命令执行异常：{str(e)[:200]}", "runtime": "command"}
    # 注入式：能力描述 + 用户指令 → LLM
    instruction = params.get("instruction") or reply or "请按该能力说明执行"
    setting_ctx = _load_project_setting_context(pid) if pid else ""
    setting_block = f"\n\n## 项目设定库与已写前文\n{setting_ctx}" if setting_ctx else ""
    prompt = f"""你正在执行本地能力「{cap.get('name')}」（{cap.get('kind')}）。
能力说明：{cap.get('desc', '')}
用户指令：{instruction}{setting_block}
请以该能力为方法论完成任务并直接输出结果（不超过 800 字）。"""
    content = await _llm(prompt, task_type="chapter_write", max_tokens=5120)
    if not content:
        return {"success": False, "action": action, "capability": cap.get("name"),
                "result_text": f"本地能力「{cap.get('name')}」注入式执行未返回内容（请检查模型配置）",
                "runtime": "inject"}
    return {"success": True, "action": action, "capability": cap.get("name"),
            "result_text": f"已执行本地能力「{cap.get('name')}」（注入式 · LLM 按能力说明产出）",
            "detail": content.strip()[:2000], "runtime": "inject"}


def _auto_create_project_for_write(instruction: str, params: dict, user: dict) -> Optional[str]:
    """standalone / 无项目时自动创建项目承载章节（v1.67 P1 修复：独立对话写章节不落盘）。

    从指令提取《书名》（无则用 params.book_name / 默认名），创建项目并归属当前用户，
    返回新项目 project_id；失败返回 None。
    """
    m = re.search(r"《([^》]+)》", instruction or "")
    name = m.group(1).strip() if m else (params.get("book_name") or "未命名小说")
    genre = params.get("genre") or "玄幻"
    style = params.get("style") or ""
    try:
        proj = project_manager.create_project(
            name=name, genre=genre, style=style,
            mode=params.get("mode") or "inspiration",
            target_words=int(params.get("target_words") or 1000000),
            chapter_words=int(params.get("chapter_words") or 2500),
        )
    except Exception:  # noqa: BLE001
        return None
    try:
        add_project_to_user(user["id"], proj.project_id)
    except Exception:  # noqa: BLE001
        pass
    return proj.project_id


@router.post("/intent/execute")
async def execute_intent(request: IntentExecuteRequest, user: dict = Depends(require_auth)):
    """
    意图执行：半自动确认后调用（v1.38；v1.62 支持用户三档 A/B/C）。
    - 按 action 自动匹配已安装技能（skill_used）
    - 用户档位（agent_policy）：auto 完全自动 / balanced 敏感才确认（默认）/ confirm 全部确认
    - write：模型生成章节正文 → 整章写入（新章创建 / 已有章覆写 + 版本备份）
    - modify/revise：按 instruction 修订目标章节 → 覆写 + 版本备份
    - review：生成审校意见（不落盘，供用户采纳）
    - outline/worldview/character：创建创作任务（tasks store）
    - 能力注册表（插件 / MCP）：按档位 auto 执行真实动作（查询 / 统计 / 发布）或 confirm 返回预览
    - 其余：回执 reply（chat 等）
    """
    intent = request.intent or {}
    action = intent.get("action", "chat")
    params = intent.get("params", {}) or {}
    reply = intent.get("reply", "")
    pid = None if request.project_id in (None, "", "standalone") else request.project_id
    confirmed = request.confirmed
    u_policy = _user_policy(user)
    skill_used = _SKILL_BY_ACTION.get(action)
    volume = int(params.get("volume") or 1)
    chapter = int(params.get("chapter") or 1)

    try:
        if action in ("write", "modify", "revise"):
            g = _confirm_guard(action, params, u_policy, confirmed, "叙事引擎技能", "internal_write",
                               "规划→编排→写作→审计→修订", "项目章节（版本备份可回滚）")
            if g:
                return g
            if not pid:
                auto_pid = _auto_create_project_for_write(params.get("instruction", ""), params, user)
                if not auto_pid:
                    return {"success": False, "action": action, "result_text": "执行写入需指定项目（project_id），且自动创建项目失败", "skill_used": skill_used}
                pid = auto_pid
                auto_note = f"（已自动创建项目《{_project_meta(pid)['name'] or '未命名小说'}》承载章节）"
            else:
                auto_note = ""
            meta = _project_meta(pid)
            ch_path = _project_chapter_path(pid, volume, chapter)
            instruction = params.get("instruction", "")
            # v1.45：设定库 / 前文章节真实注入（无设定库时自动降级为仅 meta）
            setting_ctx = _load_project_setting_context(pid)
            setting_block = f"\n\n## 项目设定库与已写前文\n{setting_ctx}" if setting_ctx else ""
            if action == "write":
                # 新章节（已存在则视为续写覆写）
                cw = int(meta.get("chapter_words") or 2500)
                inst = f"\n本章情节要求（用户指令）：{instruction}" if instruction else ""
                prompt = f"""你是小说平台主笔「青鸾」。为《{meta['name'] or '未命名'}》写第 {volume} 卷第 {chapter} 章的正文。
设定：主角 {meta['protagonist']}，女主 {meta['heroine']}。{setting_block}{inst}
要求：严格遵循设定库（世界观 / 角色 / 大纲的专有名词与规则必须落到行文），保持人物性格 / 主线一致，情节推进自然，保留悬念；正文不少于 {cw} 字（目标 {cw} 字，允许 ±20%），全文使用简体中文，严禁夹杂任何外文或日文假名，只输出正文，不要标题与解释。"""
            else:
                cw = int(meta.get("chapter_words") or 2500)
                old = ""
                if os.path.exists(ch_path):
                    with open(ch_path, "r", encoding="utf-8") as f:
                        old = f.read()[:1200]
                prompt = f"""你是小说平台主笔「青鸾」。用户要求修订第 {volume} 卷第 {chapter} 章。
修订指令：{instruction or '优化文笔与节奏'}
现章节开头：{old or '（章节不存在，将新建）'}{setting_block}
输出修订后正文（不少于 {cw} 字，目标 {cw} 字，允许 ±20%），全文使用简体中文，严禁夹杂任何外文或日文假名，严格遵循设定库，只输出正文。"""
            content = await _llm(prompt, task_type="chapter_write", max_tokens=8192)
            if not content:
                return {"success": False, "action": action, "result_text": "模型未返回内容（请检查模型配置）", "skill_used": skill_used}
            # 最小字数保障：正文汉字数低于目标 80% 时自动续写补足（最多 1 轮）
            cw = int(meta.get("chapter_words") or 2500)
            han = len(re.findall(r"[\u4e00-\u9fff]", content))
            extra_note = ""
            if han < int(cw * 0.8):
                cont_prompt = f"""你是小说平台主笔「青鸾」。续写《{meta['name'] or '未命名'}》第 {volume} 卷第 {chapter} 章，使本章总字数不少于 {cw} 字（当前约 {han} 字，需再补充约 {cw - han} 字）。
接续上一段正文，情节自然推进，保持人物性格与世界观一致，保留悬念；全文使用简体中文，严禁夹杂任何外文或日文假名；只输出新增正文，不要标题与解释。
上一段结尾：{content[-200:]}"""
                extra = await _llm(cont_prompt, task_type="chapter_write", max_tokens=8192)
                if extra:
                    content = content.rstrip() + "\n\n" + extra.strip()
                    extra_note = "，并已自动续写补足字数"
            existed = os.path.exists(ch_path)
            if existed:
                _backup_version(pid, volume, chapter, open(ch_path, "r", encoding="utf-8").read())
            os.makedirs(os.path.dirname(ch_path), exist_ok=True)
            with open(ch_path, "w", encoding="utf-8") as f:
                f.write(content.strip())
            return {
                "success": True, "action": action, "skill_used": skill_used,
                "result_text": f"{'已重写' if existed else '已创建'}第 {volume} 卷第 {chapter} 章（约 {len(re.findall(r'[\u4e00-\u9fff]', content.strip()))} 字）{extra_note}{('，旧版已备份可回滚' if existed else '')}{auto_note}",
                "chapter_ref": f"卷{volume}-第{chapter}章",
                "project_id": pid,
                "detail": content.strip()[:220],
            }

        if action == "batch_write":
            # 批量写作：按 start_chapter + count 顺序生成 N 章（v1.46），每章与前文衔接并注入设定库
            g = _confirm_guard(action, params, u_policy, confirmed, "叙事引擎技能", "internal_write",
                               "规划→编排→写作→审计→修订", "项目章节（版本备份可回滚）")
            if g:
                return g
            if not pid:
                auto_pid = _auto_create_project_for_write(params.get("instruction", ""), params, user)
                if not auto_pid:
                    return {"success": False, "action": action, "result_text": "执行批量写作需指定项目（project_id），且自动创建项目失败", "skill_used": skill_used}
                pid = auto_pid
                auto_note = f"（已自动创建项目《{_project_meta(pid)['name'] or '未命名小说'}》承载章节）"
            else:
                auto_note = ""
            meta = _project_meta(pid)
            cw = int(meta.get("chapter_words") or 2500)
            volume = int(params.get("volume") or 1)
            start = int(params.get("start_chapter") or 1)
            count = min(max(int(params.get("count") or 3), 1), 10)
            inst = params.get("instruction", "")
            setting_ctx = _load_project_setting_context(pid)
            setting_block = f"\n\n## 项目设定库与已写前文\n{setting_ctx}" if setting_ctx else ""
            inst_block = f"\n本章情节要求（用户指令）：{inst}" if inst else ""
            results: List[str] = []
            written = 0
            for i in range(count):
                ch = start + i
                ch_path = _project_chapter_path(pid, volume, ch)
                prev = ""
                if ch > 1:
                    pp = _project_chapter_path(pid, volume, ch - 1)
                    if os.path.exists(pp):
                        prev = open(pp, "r", encoding="utf-8").read()[:900]
                prev_block = f"\n上一章末尾：{prev}" if prev else ""
                prompt = f"""你是小说平台主笔「青鸾」。为《{meta['name'] or '未命名'}》写第 {volume} 卷第 {ch} 章的正文。
设定：主角 {meta['protagonist']}，女主 {meta['heroine']}。{setting_block}{prev_block}{inst_block}
要求：严格遵循设定库，与上一章情节自然衔接，保持人物性格 / 世界观 / 大纲主线一致，保留章节悬念；正文不少于 {cw} 字（目标 {cw} 字，允许 ±20%），全文使用简体中文，严禁夹杂任何外文或日文假名，只输出正文，不要标题与解释。"""
                content = (await _llm(prompt, task_type="chapter_write", max_tokens=8192)).strip()
                if not content:
                    results.append(f"第{ch}章生成失败（模型无返回）")
                    continue
                # 最小字数保障：正文汉字数低于目标 80% 时自动续写补足（最多 1 轮）
                han = len(re.findall(r"[\u4e00-\u9fff]", content))
                if han < int(cw * 0.8):
                    cont_prompt = f"""你是小说平台主笔「青鸾」。续写《{meta['name'] or '未命名'}》第 {volume} 卷第 {ch} 章，使本章总字数不少于 {cw} 字（当前约 {han} 字，需再补充约 {cw - han} 字）。
接续上一段正文，情节自然推进，保持人物性格与世界观一致，保留悬念；全文使用简体中文，严禁夹杂任何外文或日文假名；只输出新增正文，不要标题与解释。
上一段结尾：{content[-200:]}"""
                    extra = (await _llm(cont_prompt, task_type="chapter_write", max_tokens=8192)).strip()
                    if extra:
                        content = content.rstrip() + "\n\n" + extra
                existed = os.path.exists(ch_path)
                if existed:
                    _backup_version(pid, volume, ch, open(ch_path, "r", encoding="utf-8").read())
                os.makedirs(os.path.dirname(ch_path), exist_ok=True)
                with open(ch_path, "w", encoding="utf-8") as f:
                    f.write(content)
                written += 1
                results.append(f"第{ch}章{'重写' if existed else '新建'}（{len(content)}字）")
            return {
                "success": written > 0, "action": action, "skill_used": skill_used,
                "result_text": f"批量写作完成：{written}/{count} 章成功（{'; '.join(results)}）{auto_note}",
                "project_id": pid,
                "detail": f"卷{volume} 第{start}-{start + count - 1}章 · 成功 {written} 章" if written else "全部失败，请检查模型配置",
            }

        if action == "review":
            # 审校只读生成意见，B 档自动执行；C 档需确认
            g = _confirm_guard(action, params, u_policy, confirmed, "叙事引擎技能", "read",
                               "审校意见生成（只读）", "项目章节（不落盘）")
            if g:
                return g
            if not pid:
                return {"success": False, "action": action, "result_text": "审校需指定项目", "skill_used": skill_used}
            ch_path = _project_chapter_path(pid, volume, chapter)
            text = open(ch_path, "r", encoding="utf-8").read()[:500] if os.path.exists(ch_path) else ""
            prompt = f"""你是审校「拾光」。审校《{_project_meta(pid)['name'] or '未命名'}》第 {volume} 卷第 {chapter} 章（节选）：
{text or '（章节不存在）'}
请直接输出 3-5 条审校意见，每条一行，格式「问题｜建议」，聚焦逻辑 / 一致性 / 文笔。"""
            content = await _llm(prompt, task_type="review", max_tokens=4000)
            lines = [l for l in (content or "").splitlines() if l.strip()]
            return {
                "success": True, "action": action, "skill_used": skill_used,
                "result_text": f"已生成审校意见 {len(lines)} 条",
                "detail": content.strip() or "（章节为空或模型无返回）",
            }

        if action in ("outline", "worldview", "character"):
            g = _confirm_guard(action, params, u_policy, confirmed, "书籍规划与润色技能", "internal_write",
                               "大纲模板 / 世界观构建 / 角色设计", "项目设定库（可回滚）")
            if g:
                return g
            if not pid:
                return {"success": False, "action": action, "result_text": "创建工作流需指定项目", "skill_used": skill_used}
            import uuid
            tid = f"T{uuid.uuid4().hex[:4].upper()}"
            phase_label = {"outline": "大纲规划", "worldview": "世界观构建", "character": "角色设计"}[action]
            now = datetime.utcnow().isoformat()
            # v1.41：真实生成内容并落盘项目设定库（大纲/世界观/角色）
            meta = _project_meta(pid)
            prompt_map = {
                "outline": f"你是大纲策划「墨渊」。为《{meta['name'] or '未命名'}》（主角 {meta['protagonist']} / 女主 {meta['heroine']}）生成三卷式大纲：卷名、主线、关键事件、结尾钩子。",
                "worldview": f"你是设定师「墨渊」。为《{meta['name'] or '未命名'}》构建世界观设定卡：力量体系 / 势力版图 / 核心规则，每条一行。",
                "character": f"你是角色设计师「墨渊」。为《{meta['name'] or '未命名'}》设计主角团角色卡：姓名 / 定位 / 动机 / 弧光，每条一人。",
            }
            kind = {"outline": "大纲", "worldview": "设定", "character": "人物"}[action]
            content = (await _llm(prompt_map[action], task_type="chapter_write", max_tokens=4000)).strip()
            outputs: list = []
            file_ref = ""
            if content:
                file_ref = _persist_setting(pid, kind, content)
                outputs.append(f"已生成 {phase_label} 内容并落盘（{file_ref}）" if file_ref else "已生成内容但落盘失败（检查项目目录权限）")
            else:
                outputs.append("模型未返回内容（请检查模型配置），任务仅落库")
            task = {
                "id": tid, "project_id": pid, "title": f"[意图] {params.get('instruction') or phase_label}",
                "phase": phase_label, "status": "进行中", "brief": f"意图执行：{phase_label}（{reply or ''}）",
                "assign_type": "伙伴", "assign_to": "墨渊", "assign_to_display": "墨渊 · 设定",
                "model": "自动调度", "tier": "均衡", "created_at": now, "updated_at": now,
                "due_at": None, "schedule_id": None, "outputs": outputs,
            }
            from src.core import platform_store
            platform_store.put("tasks", tid, task)
            return {
                "success": True, "action": action, "skill_used": skill_used,
                "result_text": f"已创建任务「{task['title']}」（{tid}），指派伙伴墨渊" + (f"；{outputs[0]}" if outputs else ""),
                "task_id": tid,
            }

        # 定时任务管理（对话自然语言，P0：创建 / 查询 / 暂停恢复 / 修改 / 删除）
        if action.startswith("schedule_"):
            from src.api.routers import schedules as _sched
            from src.core import platform_store as _ps
            _SCHED_NS = "schedules"
            g = _confirm_guard(action, params, u_policy, confirmed, "定时任务技能", "internal_write",
                               "定时任务创建 / 管理（平台内部，可暂停删除）", "平台定时任务（可随时暂停 / 删除）")
            if g:
                return g
            if action == "schedule_create":
                title = str(params.get("schedule_title") or params.get("title") or params.get("instruction") or "定时任务").strip() or "定时任务"
                freq_map = {"每日": "每日", "每天": "每日", "每周": "每周", "仅执行一次": "仅执行一次",
                            "一次性": "仅执行一次", "自定义周期": "自定义周期", "自定义": "自定义周期"}
                freq = freq_map.get(str(params.get("schedule_freq") or "每日").strip(), "每日")
                cron = params.get("schedule_cron")
                action_label = str(params.get("schedule_action") or "执行任务").strip() or "执行任务"
                phase = str(params.get("schedule_phase") or "章节").strip() or "章节"
                try:
                    sc = _sched.ScheduleCreate(project_id=pid, title=title, freq=freq, cron=cron,
                                               partner="自动调度", action=action_label, phase=phase, enabled=True)
                    item = await _sched.create_schedule(sc, user)
                except Exception as e:  # noqa: BLE001
                    return {"success": False, "action": action, "result_text": f"创建定时任务失败：{str(e)}", "skill_used": skill_used}
                return {
                    "success": True, "action": action, "skill_used": skill_used,
                    "result_text": f"已创建定时任务「{item.title}」：{item.freq.value} · {item.action} · {item.phase}，下次执行 {str(item.next_run)[:16].replace('T', ' ')}（UTC）",
                    "schedule": item.model_dump(mode="json"),
                }
            if action == "schedule_list":
                items = list(_ps.list_all(_SCHED_NS).values())
                if pid:
                    items = [s for s in items if s.get("project_id") == pid or not s.get("project_id") or s.get("scope") == "platform"]
                items.sort(key=lambda s: s.get("created_at", ""), reverse=True)
                if not items:
                    return {"success": True, "action": action, "skill_used": skill_used,
                            "result_text": "当前没有任何定时任务。你可以说「每天 9 点检查违禁词」来创建一个。"}
                lines = [
                    f"- {s.get('title')}（{s.get('freq')} · {s.get('action')} · {'运行中' if s.get('enabled') else '已暂停'} · 下次 {str(s.get('next_run'))[:16].replace('T', ' ')}）"
                    for s in items
                ]
                return {"success": True, "action": action, "skill_used": skill_used,
                        "result_text": f"当前共 {len(items)} 个定时任务：",
                        "detail": "\n".join(lines)}
            if action in ("schedule_toggle", "schedule_update", "schedule_delete"):
                sid = str(params.get("schedule_id") or "").strip()
                target = _ps.get(_SCHED_NS, sid) if sid else None
                if not target:
                    ttitle = str(params.get("schedule_title") or params.get("title") or params.get("instruction") or "").strip()
                    cands = [s for s in _ps.list_all(_SCHED_NS).values() if ttitle and ttitle in str(s.get("title", ""))]
                    if len(cands) == 1:
                        target = cands[0]
                        sid = target["id"]
                    elif len(cands) > 1:
                        return {"success": True, "action": action, "skill_used": skill_used,
                                "result_text": f"找到 {len(cands)} 个名称含「{ttitle}」的定时任务，请更具体指定：",
                                "detail": "\n".join(f"- {s.get('title')}（{s.get('id')}）" for s in cands)}
                    else:
                        return {"success": False, "action": action, "skill_used": skill_used,
                                "result_text": f"未找到定时任务「{ttitle or '（未指定）'}」，可用「查看我的定时任务」确认名称或 ID"}
                if action == "schedule_toggle":
                    new_enabled = not bool(target.get("enabled", True))
                    await _sched.update_schedule(sid, _sched.ScheduleUpdate(enabled=new_enabled), user)
                    return {"success": True, "action": action, "skill_used": skill_used,
                            "result_text": f"已{'恢复' if new_enabled else '暂停'}定时任务「{target.get('title')}」"}
                if action == "schedule_update":
                    ntitle = str(params.get("schedule_title") or "").strip() or None
                    freq_map = {"每日": "每日", "每天": "每日", "每周": "每周", "仅执行一次": "仅执行一次",
                                "一次性": "仅执行一次", "自定义周期": "自定义周期", "自定义": "自定义周期"}
                    nfreq_raw = str(params.get("schedule_freq") or "").strip()
                    nfreq = _sched.ScheduleFreq(freq_map.get(nfreq_raw, "每日")) if nfreq_raw else None
                    await _sched.update_schedule(sid, _sched.ScheduleUpdate(title=ntitle, freq=nfreq), user)
                    return {"success": True, "action": action, "skill_used": skill_used,
                            "result_text": f"已更新定时任务「{target.get('title')}」" + (f" → 频率 {nfreq.value}" if nfreq else "")}
                if action == "schedule_delete":
                    await _sched.delete_schedule(sid, user)
                    return {"success": True, "action": action, "skill_used": skill_used,
                            "result_text": f"已删除定时任务「{target.get('title')}」"}

        # chat / check / 其他：先查能力注册表（插件 / MCP，按用户三档 v1.62）
        from src.core.capability_registry import policy_for_user
        pol = policy_for_user(action, u_policy)
        cap = pol.get("capability")
        if cap is not None:
            name, side, kind = cap["name"], cap["side_effect"], cap["kind"]
            eff = pol["action"]
            if eff == "confirm" and not confirmed:
                # 档位要求确认（B 档外部副作用 / C 档全部），返回预览，前端确认后带 confirmed 重调
                return {
                    "success": True, "action": action, "skill_used": skill_used,
                    "capability": name, "policy": "confirm", "requires_confirmation": True, "level": u_policy,
                    "result_text": f"该操作将调用能力「{name}」（{kind}），当前档位为 {pol['level']}，需你确认后执行",
                    "preview": f"操作：{cap['desc']}｜目标：{cap['target']}｜影响：{side}（{'对外可见 / 写入外部系统' if side in ('external_write', 'dangerous') else '只读 / 内部写入'}）",
                }
            # 档位 auto（A 档全部 / B 档只读）或已确认：真实执行能力动作子集
            if action == "query_setting" and pid:
                root = os.path.join(project_manager.projects_root, pid, "设定库")
                parts = []
                for fn in ("世界观.md", "角色.md", "大纲.md"):
                    p = os.path.join(root, fn)
                    if os.path.exists(p):
                        try:
                            parts.append(f"【{fn}】\n" + open(p, "r", encoding="utf-8").read()[:600])
                        except Exception:  # noqa: BLE001
                            continue
                return {
                    "success": True, "action": action, "skill_used": skill_used,
                    "capability": name, "policy": "auto", "requires_confirmation": False, "level": u_policy,
                    "result_text": f"已自动调用「{name}」：返回项目设定 {len(parts)} 份",
                    "detail": "\n\n".join(parts) or "（项目设定库为空）",
                }
            if action == "chapter_stats" and pid:
                root = os.path.join(project_manager.projects_root, pid, "章节")
                chapters, total = 0, 0
                if os.path.isdir(root):
                    for vol in sorted(os.listdir(root)):
                        vdir = os.path.join(root, vol)
                        if os.path.isdir(vdir):
                            for fn in os.listdir(vdir):
                                if fn.endswith(".md"):
                                    chapters += 1
                                    try:
                                        total += len(open(os.path.join(vdir, fn), "r", encoding="utf-8").read())
                                    except Exception:  # noqa: BLE001
                                        continue
                return {
                    "success": True, "action": action, "skill_used": skill_used,
                    "capability": name, "policy": "auto", "requires_confirmation": False, "level": u_policy,
                    "result_text": f"已自动调用「{name}」：共 {chapters} 章 / 约 {total} 字",
                    "detail": f"章节数 {chapters} · 总字数 {total}",
                }
            if action == "publish":
                # 平台发布助手：真实上架到本平台（A 档自动执行；B/C 档确认后执行）
                try:
                    from src.api.routers.publish import publish_book as _pb
                    from src.api.routers.publish import BookCreate as _BC
                    meta = _project_meta(pid) if pid else {"name": ""}
                    book = await _pb(_BC(
                        project_id=pid, title=params.get("title") or meta.get("name") or "未命名作品",
                        intro=params.get("intro") or "（对话意图发布）", genre=params.get("genre") or "综合",
                        tags=params.get("tags") or [], cover="", author=user.get("username", ""),
                    ), user)
                    return {
                        "success": True, "action": action, "skill_used": skill_used,
                        "capability": name, "policy": "auto", "requires_confirmation": False, "level": u_policy,
                        "result_text": f"已发布《{book.title}》到本平台书架",
                        "book_id": book.id,
                    }
                except HTTPException as e:
                    return {"success": False, "action": action, "skill_used": skill_used,
                            "capability": name, "policy": "auto", "level": u_policy,
                            "result_text": f"发布被拦截：{e.detail}"}
            # 其余示例能力（灵感宝库 / 定时发布编排等）：自动档回执，不产生副作用
            if "_item" in cap:
                # v1.56：已安装能力（含本地新增）运行时真实执行：command 本地命令 / 注入式 LLM
                local = await _run_local_ability(cap, params, pid, action, reply)
                local.update({"skill_used": skill_used, "policy": "auto",
                              "requires_confirmation": False, "level": u_policy})
                return local
            return {
                "success": True, "action": action, "skill_used": skill_used,
                "capability": name, "policy": "auto", "requires_confirmation": False, "level": u_policy,
                "result_text": f"已自动调用能力「{name}」（{kind} · {side}）：{cap['desc']}",
                "preview": f"操作：{cap['desc']}｜目标：{cap['target']}｜影响：{side}",
            }
        # 已注册能力全部处理完仍未命中：纯回执动作（chat / check 等）正常返回；未知动作显式报错
        if action in ("chat", "check"):
            return {"success": True, "action": action, "skill_used": skill_used, "result_text": reply or "已理解，无需额外动作", "level": u_policy}
        raise HTTPException(status_code=400, detail=f"未知的意图动作「{action}」，请使用已注册能力或先通过意图识别生成动作")
    except HTTPException:
        raise
    except Exception as e:
        return {"success": False, "action": action, "result_text": f"执行失败：{str(e)}", "skill_used": skill_used}
