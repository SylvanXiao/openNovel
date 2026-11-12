# -*- coding: utf-8 -*-
"""
扩展功能路由（从 main.py 按域拆分生成，勿手改头部）
"""
import sys
import os
import json
import re
import asyncio
import logging
from collections import OrderedDict
from datetime import datetime
from typing import Optional, Dict, Any, List

from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends, Request, Header, Query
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
from src.core.intent_recognizer import detect_intent, get_available_skills
from src.core.ai_client import call_nvidia_ai, call_ai_with_fallback

router = APIRouter(tags=["扩展功能"])

from src.core.output_manager import OutputManager
from src.core.genre_manager import get_genre_manager
from src.utils.output_cleaner import count_effective_chars
from src.utils.word_stats import strip_chapter_title_line

class ExportRequest(BaseModel):
    """导出请求"""
    format: str = "all"  # markdown, txt, epub, pdf, all

@router.post("/projects/{project_id}/export")
async def export_book(project_id: str, request: ExportRequest = ExportRequest()):
    """导出成书"""
    project_id = _validate_project_id(project_id)
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    project_dir = os.path.join(project_manager.projects_root, project_id)
    output_manager = OutputManager(project_dir, project_manager.current_project.to_dict())
    
    results = {}
    
    try:
        if request.format == "all":
            results = output_manager.export_all()
        elif request.format == "markdown":
            results['markdown'] = output_manager.export_markdown()
        elif request.format == "txt":
            results['txt'] = output_manager.export_txt()
        elif request.format == "epub":
            results['epub'] = output_manager.export_epub()
        elif request.format == "pdf":
            results['pdf'] = output_manager.export_pdf()
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported format: {request.format}")
        
        # 失败项（空路径）显式标注，避免前端误以为导出成功
        warnings = [
            f"{fmt} 导出失败：缺少依赖（ebooklib/reportlab）或生成出错，请查看服务日志"
            for fmt, path in results.items() if not path
        ]
        return {"success": True, "files": results, "warnings": warnings}
    
    except Exception as e:
        return {"success": False, "error": str(e)}

@router.get("/projects/{project_id}/export/formats")
async def get_export_formats(project_id: str, user: dict = Depends(require_auth)):
    """获取支持的导出格式"""
    project_id = _validate_project_id(project_id)
    return {
        "formats": [
            {"id": "markdown", "name": "Markdown", "extension": ".md", "description": "适合阅读和编辑"},
            {"id": "txt", "name": "纯文本", "extension": ".txt", "description": "通用文本格式"},
            {"id": "epub", "name": "EPUB电子书", "extension": ".epub", "description": "适合电子阅读器"},
            {"id": "pdf", "name": "PDF文档", "extension": ".pdf", "description": "适合打印和分享"},
            {"id": "all", "name": "全部格式", "extension": "", "description": "导出所有支持的格式"}
        ]
    }

@router.get("/genres")
async def list_genres(user: dict = Depends(require_auth)):
    """列出所有可用题材"""
    gm = get_genre_manager()
    genres = gm.list_genres()
    return {"genres": genres}

@router.get("/genres/{genre_name}")
async def get_genre_config(genre_name: str, user: dict = Depends(require_auth)):
    """获取题材配置"""
    gm = get_genre_manager()
    config = gm.get_genre(genre_name)
    return config.to_dict()

@router.get("/genres/{genre_name}/fatigue-words")
async def get_genre_fatigue_words(genre_name: str, user: dict = Depends(require_auth)):
    """获取题材疲劳词库"""
    gm = get_genre_manager()
    words = gm.get_fatigue_words(genre_name)
    return {"genre": genre_name, "fatigue_words": words}

@router.get("/genres/{genre_name}/rules")
async def get_genre_rules(genre_name: str, user: dict = Depends(require_auth)):
    """获取题材叙述规则"""
    gm = get_genre_manager()
    rules = gm.get_narrative_rules(genre_name)
    return {
        "genre": genre_name,
        "rules": [
            {"forbidden": r.forbidden, "preferred": r.preferred, "reason": r.reason}
            for r in rules
        ]
    }

class ChapterChatRequest(BaseModel):
    """章节对话请求"""
    chapter_id: Optional[str] = None  # 格式：vol-chapter 如 "1-5"
    volume: Optional[int] = None
    chapter_num: Optional[int] = None
    message: str
    context: Optional[str] = None
    scope: Optional[str] = None  # v1.42.5：知识范围 project（当前项目，默认）| all（全平台）
    model: Optional[str] = None  # 显式指定模型；缺省用角色绑定模型
    abilities: Optional[List[str]] = None  # v1.42.4：本条消息启用的能力（skill:/plugin:/mcp: 前缀 + 能力名），注入提示词
    partner: Optional[str] = None  # v1.56：对话召唤的伙伴（平台级伙伴库，运行时注入人设）


class GeneralChatRequest(BaseModel):
    """通用对话请求（不需要绑定项目和章节）"""
    message: str
    context: Optional[str] = None
    model: Optional[str] = None
    project_id: Optional[str] = None  # 可选：如果用户已经在某个项目里
    history: Optional[list] = None  # 历史对话消息，用于上下文记忆

@router.post("/general-chat")
async def general_chat(request: GeneralChatRequest, user: dict = Depends(require_auth)):
    """
    通用对话 - 不需要绑定项目和章节
    自动识别用户意图，调用对应的技能
    """
    user_message = request.message.strip()
    
    # 把历史消息整理成上下文
    history_context = ""
    if request.history and len(request.history) > 0:
        history_context = "\n\n之前的对话历史：\n"
        for msg in request.history[-5:]:  # 最近5条历史
            role = "用户" if msg.get("role") == "user" else "AI助手"
            history_context += f"{role}: {msg.get('content', '')}\n"
    
    # 1. 识别意图
    detected = detect_intent(user_message)
    
    # 2. 构建提示词
    # 先加历史上下文
    base_prompt = history_context + "\n" if history_context else ""
    
    if detected:
        intent_id = detected["intent"]
        intent_name = detected["name"]
        
        # 根据不同意图，用不同的专业prompt
        if intent_id == "generate_title":
            prompt = f"""{base_prompt}你是一位资深网文编辑，精通各大平台爆款书名规律。
用户需求：{user_message}

请生成5-8个吸引人的小说书名，要求：
1. 符合当前网文流行趋势（书名带悬念/反差/爽点）
2. 每个书名不超过8个字，容易记忆
3. 风格多样：有霸气的、有悬念的、有搞笑的
4. 输出格式：每个书名一行，后面加一句简短的理由

示例：
《深渊觉醒》 - 暗示主角从底层崛起，有爽感
《末世进化》 - 点明题材，吸引末世爱好者
"""
        elif intent_id == "create_outline":
            prompt = f"""你是一位资深网文作者，擅长设计故事大纲。
用户需求：{user_message}

请设计一个完整的故事大纲，包括：
1. 核心设定（世界观/金手指/主角设定）
2. 故事主线（三幕式结构：开端-发展-高潮）
3. 主要冲突和爽点设计
4. 卷数规划和每卷的核心剧情

输出格式清晰，分点说明。
"""
        elif intent_id == "stuck_helper":
            prompt = f"""你是一位资深网文作者，最擅长帮卡文的作者找到灵感。
用户现在卡文了，说：{user_message}

请给出3个不同的剧情发展方向，每个方向：
1. 具体的剧情节点（接下来发生什么）
2. 为什么这样写会吸引人
3. 怎么自然过渡到下一段

要接地气，不要太虚。
"""
        elif intent_id == "install_ability":
            prompt = f"""你是一位网文创作助手，现在用户想看看有什么技能可以用。

目前已经内置的技能有：
1. 书名生成器 - 帮你起爆款书名
2. 大纲生成器 - 帮你写故事大纲
3. 卡文救星 - 卡文的时候给你灵感
4. 敏感词检查 - 检查章节有没有违规内容
5. 章末钩子检查 - 检查结尾够不够吸引人
6. 伏笔追踪 - 追踪前后逻辑一致性
7. 角色设计器 - 设计人物角色
8. 封面生成器 - 生成小说封面

你可以告诉用户这些技能已经内置了，直接说需求就行。如果用户想要新的技能，可以告诉他去能力市场页面看看。

用户说：{user_message}
请友好地回复，格式清晰。
"""
        elif intent_id == "create_project":
            # v1.65：通过对话真实创建项目（调用 projects API，自动建本地目录结构）
            try:
                from src.api.routers.projects import create_project as _cp
                from src.api.routers.projects import ProjectCreate
                name = user_message
                # 清理语气词与指令前缀，尽量提取书名
                m = re.sub(r"^(创建|新建|开个|新开|帮我|请|写一本|写个|写|做|来)", "", user_message)
                m = re.sub(r"^[（(]?[\u4e00-\u9fa5A-Za-z0-9]{0,4}小说[)）]?", "", m)
                name = (m or user_message)[:40]
                pc = ProjectCreate(
                    name=name,
                    genre="玄幻",
                    style="轻松",
                    protagonist_name="萧远行",
                    heroine_name="苏晚晴",
                )
                result = await _cp(pc, BackgroundTasks(), user)
                created = {
                    "ok": True,
                    "project_id": result["project"]["project_id"],
                    "name": result["project"]["name"],
                }
            except Exception as _e:  # noqa: BLE001
                created = {"ok": False, "error": str(_e)}
            prompt = f"""你是一位网文创作助手。用户通过对话创建小说项目。
{json.dumps(created, ensure_ascii=False) if created.get("ok") else '项目创建失败（' + str(created.get('error')) + '），请引导用户到项目页手动创建。'}
如创建成功，请告知用户项目已创建（名称/ID），并提示可在左侧「我的项目」查看、在对话中继续「写第一章」「设计角色」等推进创作。"""
        elif intent_id == "create_schedule":
            # v1.65：对话直接创建定时任务（不再只是文字引导）
            # 解析用户消息中的时间/频率与动作，调用 schedules API 真实落库
            try:
                from src.api.routers.schedules import create_schedule as _cs
                from src.api.routers.schedules import ScheduleCreate, ScheduleFreq
                freq = ScheduleFreq.DAILY
                if re.search(r"每周|周[一二三四五六日天]", user_message):
                    freq = ScheduleFreq.WEEKLY
                elif re.search(r"一次|一次性", user_message):
                    freq = ScheduleFreq.ONCE
                phase = "章节"
                if re.search(r"敏感词|违禁|查重", user_message):
                    phase = "审校"
                elif re.search(r"大纲", user_message):
                    phase = "大纲"
                elif re.search(r"设定|世界观", user_message):
                    phase = "设定"
                elif re.search(r"人物|角色", user_message):
                    phase = "人物"
                # 标题：截取用户表述中的动作短语
                title = re.sub(r"[（(].*?[)）]|[\s。！？!?，,]+", "", user_message)[:30] or "定时写作任务"
                sc = await _cs(ScheduleCreate(
                    project_id=request.project_id,
                    title=f"[对话] {title}",
                    freq=freq,
                    action="执行任务",
                    phase=phase,
                    partner="自动调度",
                ), user)
                created = {
                    "ok": True,
                    "schedule_id": sc.id,
                    "freq": sc.freq.value,
                    "phase": sc.phase,
                    "next_run": sc.next_run,
                }
            except Exception as _e:  # noqa: BLE001
                created = {"ok": False, "error": str(_e)}
            prompt = f"""你是一位网文创作助手。用户想创建定时自动写作任务。
{json.dumps(created, ensure_ascii=False) if created.get("ok") else '定时任务创建失败（' + str(created.get('error')) + '），请引导用户稍后重试或到定时任务页面设置。'}
如创建成功，请告知用户任务已创建（频率/动作/下次执行时间），并说明可在左侧「定时任务」查看与管理。"""

        else:
            # 其他意图，用通用prompt
            prompt = f"""你是一位专业的网文创作助手。用户想要：{intent_name}。
用户的具体需求是：{user_message}

请直接给出专业的结果，不要废话，格式清晰。
"""
    else:
        # 没有识别到意图，普通对话
        prompt = f"""你是一位专业的网文创作助手，名叫"墨墨"。
用户说：{user_message}

请友好地回复，帮助用户进行小说创作。如果你觉得用户可能需要某个工具，可以主动推荐。
你可以告诉用户你能做的事情：生成书名、设计角色、写大纲、写章节、检查敏感词、检查钩子等等。
"""
    
    # 3. 调用AI
    try:
        def fallback_reply():
            return "（AI暂时不可用，这是一个降级回复）你好！我是墨墨，你的网文创作助手。你可以让我帮你生成书名、设计角色、写大纲、写章节等等。试试说：帮我生成几个玄幻小说书名。"
        
        ai_result, is_ai = await call_ai_with_fallback(
            prompt,
            fallback_func=fallback_reply,
            max_tokens=1000,
        )
        
        return {
            "success": True,
            "reply": ai_result,
            "is_ai_generated": is_ai,
            "detected_intent": detected,
            "skills_available": get_available_skills(),
        }
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"通用对话失败: {e}")
        raise HTTPException(status_code=500, detail=f"对话失败: {str(e)}")


@router.post("/projects/{project_id}/chapter-chat")
async def chapter_chat(project_id: str, request: ChapterChatRequest, user: dict = Depends(require_auth)):
    """
    章节对话 - 与AI讨论特定章节
    
    返回AI回复，包含可能的标注（suggestion/question/reference）
    """
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 意图识别：检测用户是否想调用某个技能
    detected_intent = detect_intent(request.message)
    
    # 解析章节信息
    volume = request.volume
    chapter_num = request.chapter_num
    
    if request.chapter_id and not volume:
        parts = request.chapter_id.split("-")
        if len(parts) == 2:
            volume = int(parts[0])
            chapter_num = int(parts[1])
    
    if not volume or not chapter_num:
        raise HTTPException(status_code=400, detail="必须提供章节信息 (volume + chapter_num 或 chapter_id)")
    
    # 读取章节内容
    chapter_file = os.path.join(project_dir, "章节", f"卷{volume}", f"第{chapter_num:03d}章.md")
    if not os.path.exists(chapter_file):
        raise HTTPException(status_code=404, detail=f"Chapter {volume}-{chapter_num} not found")
    
    with open(chapter_file, "r", encoding="utf-8") as f:
        chapter_content = f.read()
    
    # 加载记忆管理器
    get_memory_manager(project_id)
    
    # 获取笔墨Agent进行对话
    agent = agents.get("笔墨")
    if not agent:
        return {"success": False, "error": "笔墨Agent未初始化"}
    
    # 提取正文内容用于对话
    body_content = chapter_content
    if "## 正文" in body_content:
        body_content = body_content.split("## 正文")[1]
    if "---" in body_content:
        body_content = body_content.split("---")[0]
    body_content = body_content.strip()
    
    # v1.45：项目设定库 / 前文章节注入（与用户附加资料并列，真实参与生成）
    setting_ctx = _load_project_setting_context(project_id)
    merged_context = "\n\n".join(x for x in (setting_ctx, request.context or "") if x.strip())
    # 构建对话提示
    chat_prompt = _build_chapter_chat_prompt(body_content, request.message, request.abilities, merged_context, request.scope, request.partner)

    try:
        if request.model:
            # 显式指定模型：保留角色注入，覆盖角色绑定模型
            result = await model_manager.call_model(
                request.model, agent._build_full_prompt(chat_prompt)
            )
        else:
            result = await agent.call_model(chat_prompt)
        if not result:
            return {"success": False, "error": "AI 调用无返回结果，请检查模型配置"}
        content = result.get("response") or result.get("content") or ""
        if result.get("success") is False or not content:
            return {"success": False, "error": result.get("error") or "AI 调用失败，请检查模型配置"}
        
        # 解析AI回复中的标注
        annotations = []
        
        # 提取【建议】标注
        import re
        for match in re.finditer(r'【建议】(.+?)(?=【|$)', content, re.DOTALL):
            suggestion_text = match.group(1).strip()
            annotations.append({
                "id": f"ann_{len(annotations)}",
                "type": "suggestion",
                "content": suggestion_text,
                "start": match.start(),
                "end": match.end()
            })
        
        # 提取【疑问】标注
        for match in re.finditer(r'【疑问】(.+?)(?=【|$)', content, re.DOTALL):
            annotations.append({
                "id": f"ann_{len(annotations)}",
                "type": "question",
                "content": match.group(1).strip(),
                "start": match.start(),
                "end": match.end()
            })
        
        return {
            "success": True,
            "response": content,
            "annotations": annotations,
            "chapter_id": f"{volume}-{chapter_num}",
            "injected": _inject_summary(project_id),
            "detected_intent": detected_intent,
        }
    except Exception as e:
        return {"success": False, "error": str(e)}

def _resolve_abilities(abilities: Optional[List[str]] = None) -> list:
    """v1.42.4：把前端能力面板启用项（skill:能力名 / plugin:能力名 / mcp:能力名）解析为注册表能力。
    v1.42.9：未注册项继续查「已安装能力」（能力市场安装并启用的技能/插件/MCP），命中则并入。
    未命中项忽略（不影响对话），返回 {name, kind, desc, side_effect, target} 列表。"""
    if not abilities:
        return []
    from src.core.capability_registry import CAPABILITY_REGISTRY
    resolved = []
    pending = []
    for item in abilities:
        name = item
        if ":" in item:
            name = item.split(":", 1)[1]
        cap = CAPABILITY_REGISTRY.get(name)
        if cap:
            resolved.append(cap)
        else:
            pending.append((name, item))
    if pending:
        try:
            from src.core import platform_store
            from src.api.routers.abilities import NS as AB_NS
            installed = platform_store.list_all(AB_NS)
        except Exception:  # noqa: BLE001
            installed = {}
        for name, raw in pending:
            if name not in installed:
                continue
            it = installed[name]
            if not it.get("enabled"):
                continue
            perm = it.get("permissions") or {}
            # side_effect 按能力声明权限范围推断（默认说明文案视为未声明 → 只读自动）
            ext_txt = (perm.get("external") or "").strip()
            wr_txt = (perm.get("write") or "").strip()
            has_external = bool(ext_txt) and ("无网络" not in ext_txt) and ("本地运行" not in ext_txt) and ("无外部" not in ext_txt)
            has_write = bool(wr_txt) and ("仅任务产物" not in wr_txt) and ("二次确认" not in wr_txt) and ("无" not in wr_txt)
            se = "L2_external" if has_external else ("L1_write" if has_write else "L0_read")
            resolved.append({
                "name": it.get("name", name),
                "kind": it.get("type", "mcp"),
                "desc": it.get("description", ""),
                "side_effect": se,
                "target": "安装能力·按权限范围执行",
            })
    return resolved


def _load_project_setting_context(project_id: str, budget_chars: int = 2600) -> str:
    """v1.45：加载项目设定库与最近章节前文，供章节对话 / 章节生成真实注入。
    - 设定库：projects/<pid>/设定库/{世界观,角色,大纲}.md（存在才读，各按比例截断）
    - 前文：章节/卷N/第NNN章.md 最近 2 章（各约 1/4 预算）
    返回拼接文本（无数据返回空串）；失败静默降级为空。"""
    import os
    try:
        from src.api.deps import project_manager
        root = os.path.join(project_manager.projects_root, project_id)
        if not os.path.isdir(root):
            return ""
        chunks = []
        remain = budget_chars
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
                    part = txt[: max(200, remain // 3)]
                    chunks.append(f"【{label}】\n{part}")
        # 最近 2 章前文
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
                    chunks.append(f"【前文章节 {os.path.basename(p)}】\n{txt[: max(200, remain // 5)]}")
        return "\n\n".join(chunks)[: budget_chars * 2]
    except Exception:  # noqa: BLE001
        return ""


def _inject_summary(project_id: str) -> str:
    """v1.46：本次注入的设定上下文摘要（供前端展示「设定参与生成」感知徽标）。"""
    try:
        from src.api.deps import project_manager
        root = os.path.join(project_manager.projects_root, project_id)
        parts = []
        setting_dir = os.path.join(root, "设定库")
        for fname, label in (("世界观.md", "世界观"), ("角色.md", "角色"), ("大纲.md", "大纲")):
            p = os.path.join(setting_dir, fname)
            if os.path.exists(p):
                try:
                    n = len(open(p, "r", encoding="utf-8").read().strip())
                except Exception:  # noqa: BLE001
                    continue
                if n:
                    parts.append(f"{label}.md({n // 1000}.{n % 1000 // 100}k)")
        chap_dir = os.path.join(root, "章节")
        nprev = 0
        if os.path.isdir(chap_dir):
            for vol in sorted(os.listdir(chap_dir)):
                vdir = os.path.join(chap_dir, vol)
                if os.path.isdir(vdir):
                    nprev += len([f for f in os.listdir(vdir) if f.endswith(".md")])
        if nprev:
            parts.append(f"前文{min(nprev, 2)}章")
        return " · ".join(parts) or ""
    except Exception:  # noqa: BLE001
        return ""


def _build_chapter_chat_prompt(body_content: str, message: str, abilities: Optional[List[str]] = None,
                               context: Optional[str] = None, scope: Optional[str] = None,
                               partner: Optional[str] = None) -> str:
    """构建章节对话提示（流式/非流式接口共用）。
    v1.42.5：context 为用户附加资料（本地电脑上传），独立于消息注入；scope 标注知识范围（当前项目 / 全平台）。
    v1.56：partner 为对话召唤的伙伴（平台级伙伴库），注入伙伴人设并以该伙伴身份回答。
    v1.66：partner='auto'（自动分配）时由主智能体按消息意图路由到最匹配的伙伴作答。"""
    if partner in ("auto", "自动分配", "__auto__"):
        # 主智能体自动分配：按消息意图路由（命中则注入该伙伴人设，兜底主智能体）
        try:
            from src.api.routers.tasks import _partners
            routed = _auto_route_partner(message, _partners())
        except Exception:  # noqa: BLE001
            routed = None
        persona = _partner_persona(routed) if routed else _partner_persona(None)
    else:
        persona = _partner_persona(partner)
    # 原先是 body_content[:3000] 硬截断：028 章 3,798 字，结尾 800 字根本没进提示词，
    # 作者问「结尾悬念够不够」，AI 看到的是断在句子中间的残稿，只能答「句子未完成」。
    # 改成：8000 字以内全量给；超过则保前 6000 + 后 2000（结尾必须完整），并显式标注省略。
    if len(body_content) <= 8000:
        body_for_prompt = body_content
    else:
        omitted = len(body_content) - 8000
        body_for_prompt = (
            body_content[:6000]
            + f"\n\n……（此处省略约 {omitted} 字中段，以下为本章结尾原文）……\n\n"
            + body_content[-2000:]
        )
    prompt = f"""## 章节内容
{body_for_prompt}

## 用户问题
{message}

请根据章节内容回答用户的问题。如果有修改建议，请明确指出原文位置和修改建议。

回答格式：
1. 直接回答问题
2. 如有建议，用【建议】标注，并说明原文中哪段需要修改以及如何修改
3. 如有问题，用【疑问】标注
4. 如需参考其他内容，用【参考】标注"""
    if persona:
        prompt = f"""## 当前伙伴
{persona}

""" + prompt
    if context and context.strip():
        prompt += f"""

## 用户附加资料（本地电脑上传，与消息内容并列，回答时可优先参考）
{context.strip()[:4000]}"""
    if scope:
        scope_note = "全平台（可参考平台上所有项目 / 设定 / 公开内容）" if scope == "all" else "当前项目（仅本项目章节 / 设定库，不引用其他项目内容）"
        prompt += f"""

## 知识范围
本次对话的检索 / 参考范围为：{scope_note}。回答时不要引用范围之外的内容。"""
    caps = _resolve_abilities(abilities)
    if caps:
        lines = "\n".join(
            f"- {c['name']}（{c['kind']}）：{c['desc']}｜影响级别 {c['side_effect']}｜作用对象 {c['target']}"
            for c in caps
        )
        prompt += f"""

## 本次启用能力（用户已在对话能力面板勾选）
{lines}

请结合以上启用能力回答：需要用到某项能力时，用【能力：能力名】标注；只读能力可直接说明可执行结果，写入 / 外部副作用能力需说明操作目标与影响，交由用户确认。"""
    return prompt

def _partner_persona(name: Optional[str]) -> str:
    """v1.56：按伙伴名从平台级伙伴库取人设，返回注入文本（无该伙伴 / 未指定返回空串）。
    有 persona 字段用 persona；缺省按 role 生成一句话人设。
    v1.66：'auto' / '自动分配' 表示由主智能体（青鸾）自动分配——若消息能命中某伙伴角色则
    由该伙伴作答（路由在 _build_chapter_chat_prompt 完成），兜底以主智能体身份作答。"""
    if not name:
        return ""
    if name in ("auto", "自动分配", "__auto__"):
        return "你是平台主智能体「青鸾」（主笔），负责调配各伙伴并按用户消息意图自动分配给最合适的伙伴作答；如无明确匹配，由你直接以主笔视角专业作答。"
    try:
        from src.api.routers.tasks import _partners
        p = _partners().get(name)
    except Exception:  # noqa: BLE001
        return ""
    if not p:
        return ""
    role = p.get("role") or "创作伙伴"
    persona = (p.get("persona") or "").strip()
    if persona:
        return f"你是平台伙伴「{name}」（角色：{role}）。人设：{persona}\n请完全以「{name}」的身份和专业视角回答，不要以通用助手口吻作答。"
    return f"你是平台伙伴「{name}」，担任「{role}」。请以「{name}」的身份和专业视角回答本章相关提问，不要以通用助手口吻作答。"


# 主智能体自动分配：按消息意图关键词路由到角色匹配的伙伴（未命中兜底主智能体）
_AUTO_ROUTE_KEYWORDS = {
    "设定": ["设定", "世界观", "人物卡", "角色", "大纲", "背景", "势力", "地理", "力量体系", "体系", "时间线"],
    "审校": ["审校", "检查", "连贯", "逻辑", "一致性", "bug", "修改建议", "错别字", "校对"],
    "文风": ["文风", "风格", "仿写", "语感", "语气", "笔触", "文字风格"],
    "伏笔": ["伏笔", "悬念", "回收", "埋设", "铺垫", "反转"],
    "查重": ["查重", "雷同", "版权", "重复", "抄袭", "相似"],
    "灵感": ["灵感", "点子", "金句", "桥段", "创意", "脑洞", "素材"],
}


def _auto_route_partner(message: str, partners: dict) -> str:
    """主智能体自动分配：按消息关键词路由到角色匹配的伙伴（按伙伴库当前角色），未命中回退主智能体。"""
    from src.api.routers.tasks import MAIN_AGENT_NAME
    if not message:
        return MAIN_AGENT_NAME
    text = message.lower()
    # 按角色关键词命中顺序路由（设定 > 审校 > 文风 > 伏笔 > 查重 > 灵感 > 主笔兜底）
    for role, kws in _AUTO_ROUTE_KEYWORDS.items():
        if any(kw in text for kw in kws):
            for pname, pinfo in partners.items():
                if (pinfo.get("role") or "") == role:
                    return pname
            break
    return MAIN_AGENT_NAME


def _parse_chat_annotations(content: str) -> list:
    """从AI回复中提取【建议】/【疑问】标注（流式/非流式接口共用）"""
    import re
    annotations = []
    for ann_type, tag in (("suggestion", "建议"), ("question", "疑问")):
        for match in re.finditer(rf'【{tag}】(.+?)(?=【|$)', content, re.DOTALL):
            annotations.append({
                "id": f"ann_{len(annotations)}",
                "type": ann_type,
                "content": match.group(1).strip(),
                "start": match.start(),
                "end": match.end()
            })
    return annotations


def _parse_capability_annotations(content: str) -> list:
    """v1.63：从AI回复中提取【能力：XXX】标注（对话自动调用技能/插件/MCP）。

    模型在回复中按 prompt 约定，用【能力：能力名】声明需要调用的能力；
    后端据此按用户三档确认边界自动执行（auto）或交用户确认（confirm）。
    """
    import re
    caps = []
    for m in re.finditer(r'【能力[：:]\s*([^】]+)】', content):
        name = m.group(1).strip()
        if name:
            caps.append({"name": name, "start": m.start(), "end": m.end()})
    return caps


async def _run_capability_annotation(project_id: str, name: str, user: dict) -> Dict[str, Any]:
    """v1.63：按用户三档确认边界执行能力标注（复用 execute_intent 能力分支，单一执行路径）。

    - auto（A 档全部 / B 档只读）→ 直接执行能力并返回结果
    - confirm（B 档敏感 / C 档全部）→ 返回需确认预览
    - 未注册能力 → 跳过（静默，不影响回复）
    """
    from src.core.capability_registry import policy_for_user
    u_policy = (user or {}).get("agent_policy", "balanced")
    pol = policy_for_user(name, u_policy)
    cap = pol.get("capability")
    if cap is None:
        return {"status": "skip", "name": name, "reason": "能力未注册"}
    eff = pol["action"]
    if eff == "confirm":
        return {
            "status": "confirm", "name": name, "capability": cap, "level": u_policy,
            "reason": pol.get("reason", f"{cap.get('kind')} · {cap.get('side_effect')} → 需确认"),
        }
    # auto：真实执行（查询 / 统计 / 发布 / 已安装本地能力等）
    from src.api.routers.generation import execute_intent, IntentExecuteRequest
    try:
        result = await execute_intent(
            IntentExecuteRequest(
                project_id=project_id,
                intent={"action": name, "params": {}, "reply": f"自动调用能力「{name}」"},
                confirmed=True,
            ),
            user,
        )
    except Exception as e:  # noqa: BLE001
        return {"status": "error", "name": name, "result": f"能力执行异常：{str(e)[:200]}"}
    return {
        "status": "done" if result.get("success") else "error",
        "name": name,
        "result": result.get("result_text") or result.get("error") or "执行完成",
        "detail": result.get("detail", "") or "",
    }

@router.post("/projects/{project_id}/chapter-chat/stream")
async def chapter_chat_stream(project_id: str, request: ChapterChatRequest, user: dict = Depends(require_auth)):
    """
    章节对话 - SSE 流式版本

    事件流（均为 data: {json}）：
    - {"type":"start","chapter_id":"1-1"}
    - {"type":"model","model":"claude-3-5-sonnet-latest"}
    - {"type":"delta","content":"文本增量"}
    - {"type":"capability","name":"敏感词查重","status":"done","result":"..."}   # v1.63 自动调用执行结果
    - {"type":"capability_confirm","name":"平台发布助手","level":"balanced","reason":"..."}  # v1.63 需用户确认
    - {"type":"done","chapter_id":"1-1","annotations":[...],"capability_annotations":[...]}
    - {"type":"error","error":"..."}
    """
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)

    # 解析章节信息
    volume = request.volume
    chapter_num = request.chapter_num
    if request.chapter_id and not volume:
        parts = request.chapter_id.split("-")
        if len(parts) == 2:
            try:
                volume = int(parts[0])
                chapter_num = int(parts[1])
            except ValueError:
                # 不是数字格式（比如d-xxxx这种dialog_id），当成通用对话处理
                volume = None
                chapter_num = None

    async def event_generator():
        def sse(data: dict) -> str:
            return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

        if not os.path.exists(project_dir) and (volume or chapter_num):
            yield sse({"type": "error", "error": "Project not found"})
            return
        
        # 通用对话模式：没有章节信息时，走通用对话逻辑
        if not volume or not chapter_num:
            # 通用对话也要知道项目现状：作者问「写到第几章、还差多少字」时，
            # 不注入项目数据，模型只能反问「请提供章节数和字数」——等于没回答。
            project_brief = ""
            try:
                meta = {}
                meta_path = os.path.join(project_dir, "project.json")
                if os.path.exists(meta_path):
                    with open(meta_path, "r", encoding="utf-8") as mf:
                        meta = json.load(mf) or {}
                n_chapters = 0
                chap_dir = os.path.join(project_dir, "章节")
                if os.path.isdir(chap_dir):
                    for vol in sorted(os.listdir(chap_dir)):
                        vdir = os.path.join(chap_dir, vol)
                        if os.path.isdir(vdir):
                            n_chapters += len([f for f in os.listdir(vdir) if f.endswith(".md")])
                cur = meta.get("current_words") or 0
                tgt = meta.get("target_words") or 0
                pct = f"{(cur / tgt * 100):.1f}%" if tgt else "未知"
                project_brief = (
                    f"书名《{meta.get('name') or ''}》，题材{meta.get('genre') or ''}/{meta.get('style') or ''}；"
                    f"已写 {n_chapters} 章、约 {cur} 字；目标 {tgt} 字，进度 {pct}；"
                    f"规划 {meta.get('volume_count') or 0} 卷。"
                )
            except Exception:  # noqa: BLE001
                project_brief = ""

            # 识别意图
            detected = detect_intent(request.message)
            
            # 构建提示词
            if detected:
                intent_name = detected["name"]
                prompt = f"""你是一位专业的网文创作助手。用户想要：{intent_name}。
当前项目情况：{project_brief}
用户的具体需求是：{request.message}

请结合上面的项目实际数据回答，不要反问用户「请提供章节数/字数」这类已经在项目里的事实。
请直接给出专业的结果，不要废话，格式清晰。
"""
            else:
                prompt = f"""你是一位专业的网文创作助手。
当前项目情况：{project_brief}
用户说：{request.message}

请友好地回复，帮助用户进行小说创作。
"""
            
            # 调用AI
            try:
                def fallback_reply():
                    return "（AI暂时不可用，这是一个降级回复）你好！我是墨墨，你的网文创作助手。你可以让我帮你生成书名、设计角色、写大纲、写章节等等。"
                
                ai_result, is_ai = await call_ai_with_fallback(
                    prompt,
                    fallback_func=fallback_reply,
                    max_tokens=4096,
                )
                
                # 流式输出（模拟，直接一次性返回）
                yield sse({"type": "start", "chapter_id": "general", "injected": None})
                yield sse({"type": "delta", "content": ai_result})
                yield sse({"type": "done", "chapter_id": "general"})
                return
            except Exception as e:
                yield sse({"type": "error", "error": f"通用对话失败: {str(e)}"})
                return
        
        chapter_file = os.path.join(project_dir, "章节", f"卷{volume}", f"第{chapter_num:03d}章.md")
        if not os.path.exists(chapter_file):
            yield sse({"type": "error", "error": f"Chapter {volume}-{chapter_num} not found"})
            return

        with open(chapter_file, "r", encoding="utf-8") as f:
            chapter_content = f.read()

        get_memory_manager(project_id)
        agent = agents.get("笔墨")
        if not agent:
            yield sse({"type": "error", "error": "笔墨Agent未初始化"})
            return

        body_content = chapter_content
        if "## 正文" in body_content:
            body_content = body_content.split("## 正文")[1]
        if "---" in body_content:
            body_content = body_content.split("---")[0]
        body_content = body_content.strip()

        # v1.45：项目设定库 / 前文章节注入（与用户附加资料并列，真实参与生成）
        setting_ctx = _load_project_setting_context(project_id)
        merged_context = "\n\n".join(x for x in (setting_ctx, request.context or "") if x.strip())
        chat_prompt = _build_chapter_chat_prompt(body_content, request.message, request.abilities, merged_context, request.scope, request.partner)
        chapter_id = f"{volume}-{chapter_num}"
        injected_summary = _inject_summary(project_id)

        yield sse({"type": "start", "chapter_id": chapter_id, "injected": injected_summary})

        full_content = ""
        try:
            if request.model:
                # 显式指定模型：保留角色注入，覆盖角色绑定模型
                gen = model_manager.call_model_stream(
                    request.model, agent._build_full_prompt(chat_prompt), max_tokens=8192
                )
            else:
                gen = agent.call_model_stream(chat_prompt, max_tokens=8192)
            async for event in gen:
                event_type = event.get("type")
                if event_type == "delta":
                    full_content += event.get("content", "")
                    yield sse({"type": "delta", "content": event.get("content", "")})
                elif event_type == "model":
                    yield sse({"type": "model", "model": event.get("model", "")})
                elif event_type == "error":
                    yield sse({"type": "error", "error": event.get("error", "流式调用失败")})
                    return
                elif event_type == "done":
                    # 结束标记在下方统一发送（附带解析出的标注）
                    pass

            # v1.63：对话自动调用技能链路——解析【能力：XX】标注并按三档确认边界执行
            cap_annotations = _parse_capability_annotations(full_content)
            if cap_annotations:
                seen = set()
                for ann in cap_annotations:
                    cap_name = ann["name"]
                    if cap_name in seen:
                        continue
                    seen.add(cap_name)
                    cap_run = await _run_capability_annotation(project_id, cap_name, user)
                    if cap_run["status"] == "confirm":
                        yield sse({
                            "type": "capability_confirm", "name": cap_name,
                            "capability": cap_run.get("capability"),
                            "level": cap_run.get("level"), "reason": cap_run.get("reason"),
                        })
                    elif cap_run["status"] in ("done", "error"):
                        yield sse({
                            "type": "capability", "name": cap_name, "status": cap_run["status"],
                            "result": cap_run.get("result", ""),
                        })
                    # skip：未注册能力静默，不影响回复

            yield sse({
                "type": "done",
                "chapter_id": chapter_id,
                "response": full_content,
                "annotations": _parse_chat_annotations(full_content),
                "capability_annotations": cap_annotations,
            })
        except Exception as e:
            yield sse({"type": "error", "error": str(e)})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )

class ApplySuggestionRequest(BaseModel):
    """应用建议请求"""
    chapter_id: str
    suggestion: str
    original_text: str
    reason: Optional[str] = None


class RewriteRequest(BaseModel):
    """整章覆写请求（生成链路写入章节正文）"""
    content: str
    reason: Optional[str] = None


@router.post("/projects/{project_id}/chapters/{volume}/{chapter}/rewrite")
async def rewrite_chapter(project_id: str, volume: int, chapter: int,
                          request: RewriteRequest, user: dict = Depends(require_auth)):
    """
    整章覆写：版本备份 + 日志后写入新章节正文（对话生成链路「应用为章节正文」）。
    与 chapter-apply（局部替换）互补：此端点为整章替换。
    """
    project_id = _validate_project_id(project_id)
    if not request.content or not request.content.strip():
        raise HTTPException(status_code=400, detail="内容不能为空")

    project_dir = os.path.join(project_manager.projects_root, project_id)
    chapter_file = os.path.join(project_dir, "章节", f"卷{volume}", f"第{chapter:03d}章.md")

    if not os.path.exists(chapter_file):
        raise HTTPException(status_code=404, detail="Chapter not found")

    with open(chapter_file, "r", encoding="utf-8") as f:
        original = f.read()

    # 版本备份
    version_dir = os.path.join(project_dir, "版本记录", f"卷{volume}", f"第{chapter:03d}章")
    os.makedirs(version_dir, exist_ok=True)
    version_file = os.path.join(version_dir, f"v_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md")
    with open(version_file, "w", encoding="utf-8") as f:
        f.write(original)

    # 修改日志
    logs_dir = os.path.join(project_dir, "修改记录")
    os.makedirs(logs_dir, exist_ok=True)
    log_file = os.path.join(logs_dir, "modifications.json")
    logs = []
    if os.path.exists(log_file):
        with open(log_file, "r", encoding="utf-8") as f:
            logs = json.load(f)
    logs.append({
        "timestamp": datetime.now().isoformat(),
        "volume": volume,
        "chapter": chapter,
        "action": "rewrite_chapter",
        "original_len": len(original),
        "new_len": len(request.content),
        "reason": request.reason,
        "user": user.get("username", "unknown")
    })
    with open(log_file, "w", encoding="utf-8") as f:
        json.dump(logs, f, ensure_ascii=False, indent=2)

    with open(chapter_file, "w", encoding="utf-8") as f:
        f.write(request.content)

    return {
        "success": True,
        "message": "章节已整章覆写",
        "chapter_id": f"{volume}-{chapter}",
        "word_count": len(request.content)
    }

@router.post("/projects/{project_id}/chapter-apply")
async def apply_suggestion(project_id: str, request: ApplySuggestionRequest, user: dict = Depends(require_auth)):
    """
    应用AI建议到章节
    
    直接修改章节文件
    """
    project_id = _validate_project_id(project_id)
    
    # 解析章节ID
    parts = request.chapter_id.split("-")
    if len(parts) != 2:
        raise HTTPException(status_code=400, detail="Invalid chapter_id format")
    
    volume = int(parts[0])
    chapter_num = int(parts[1])
    
    project_dir = os.path.join(project_manager.projects_root, project_id)
    chapter_file = os.path.join(project_dir, "章节", f"卷{volume}", f"第{chapter_num:03d}章.md")
    
    if not os.path.exists(chapter_file):
        raise HTTPException(status_code=404, detail="Chapter not found")
    
    # 读取原文
    with open(chapter_file, "r", encoding="utf-8") as f:
        original = f.read()
    
    # 创建版本备份
    version_dir = os.path.join(project_dir, "版本记录", f"卷{volume}", f"第{chapter_num:03d}章")
    os.makedirs(version_dir, exist_ok=True)
    
    # 保存当前版本
    version_file = os.path.join(version_dir, f"v_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md")
    with open(version_file, "w", encoding="utf-8") as f:
        f.write(original)
    
    # 应用修改（将原文替换为建议内容）
    new_content = original.replace(request.original_text, request.suggestion)
    
    # 记录修改日志
    logs_dir = os.path.join(project_dir, "修改记录")
    os.makedirs(logs_dir, exist_ok=True)
    
    log_file = os.path.join(logs_dir, "modifications.json")
    logs = []
    if os.path.exists(log_file):
        with open(log_file, "r", encoding="utf-8") as f:
            logs = json.load(f)
    
    logs.append({
        "timestamp": datetime.now().isoformat(),
        "volume": volume,
        "chapter": chapter_num,
        "action": "apply_suggestion",
        "original": request.original_text[:100] + "..." if len(request.original_text) > 100 else request.original_text,
        "suggested": request.suggestion[:100] + "..." if len(request.suggestion) > 100 else request.suggestion,
        "reason": request.reason,
        "user": user.get("username", "unknown")
    })
    
    with open(log_file, "w", encoding="utf-8") as f:
        json.dump(logs, f, ensure_ascii=False, indent=2)
    
    # 写入修改后的内容
    with open(chapter_file, "w", encoding="utf-8") as f:
        f.write(new_content)
    
    return {
        "success": True,
        "message": "建议已应用",
        "chapter_id": request.chapter_id
    }

class VersionRestoreRequest(BaseModel):
    """版本恢复请求"""
    version_id: str

@router.get("/projects/{project_id}/chapters/{volume}/{chapter}/versions")
async def list_chapter_versions(project_id: str, volume: int, chapter: int, user: dict = Depends(require_auth)):
    """获取章节版本列表"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    version_dir = os.path.join(project_dir, "版本记录", f"卷{volume}", f"第{chapter:03d}章")
    
    if not os.path.exists(version_dir):
        return {"versions": []}
    
    versions = []
    for filename in sorted(os.listdir(version_dir), reverse=True):
        if filename.endswith('.md'):
            filepath = os.path.join(version_dir, filename)
            version_id = filename.replace('.md', '')
            stat = os.stat(filepath)
            
            # 读取版本摘要
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()
            
            # 提取字数
            word_count = len(content)
            
            # 提取标题
            title = f"第{chapter}章"
            title_match = re.search(r'\*\*标题\*\*[：:]\s*([^\n]+)', content)
            if title_match:
                title = title_match.group(1).strip()
            
            versions.append({
                "version_id": version_id,
                "filename": filename,
                "created_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                "word_count": word_count,
                "title": title
            })
    
    return {"versions": versions}

@router.get("/projects/{project_id}/chapters/{volume}/{chapter}/versions/compare")
async def compare_chapter_versions(
    project_id: str,
    volume: int,
    chapter: int,
    from_version: str = Query(..., alias="from"),
    to_version: str = Query(..., alias="to"),
    user: dict = Depends(require_auth),
):
    """对比章节的两个版本（行级 diff）"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")

    version_dir = os.path.join(project_dir, "版本记录", f"卷{volume}", f"第{chapter:03d}章")
    if not os.path.exists(version_dir):
        raise HTTPException(status_code=404, detail="无版本记录")

    def _read_version(vid: str) -> str:
        vp = os.path.join(version_dir, f"{vid}.md")
        if not os.path.exists(vp):
            raise HTTPException(status_code=404, detail=f"Version not found: {vid}")
        with open(vp, "r", encoding="utf-8") as f:
            return f.read()

    a = _read_version(from_version)
    b = _read_version(to_version)

    import difflib
    la, lb = a.split("\n"), b.split("\n")
    sm = difflib.SequenceMatcher(None, la, lb)
    diff: List[dict] = []
    stats = {"added": 0, "removed": 0, "same": 0}
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for i in range(i1, i2):
                diff.append({"type": "same", "line": la[i]})
                stats["same"] += 1
        elif tag == "delete":
            for i in range(i1, i2):
                diff.append({"type": "removed", "line": la[i]})
                stats["removed"] += 1
        elif tag == "insert":
            for j in range(j1, j2):
                diff.append({"type": "added", "line": lb[j]})
                stats["added"] += 1
        elif tag == "replace":
            for i in range(i1, i2):
                diff.append({"type": "removed", "line": la[i]})
                stats["removed"] += 1
            for j in range(j1, j2):
                diff.append({"type": "added", "line": lb[j]})
                stats["added"] += 1

    return {
        "success": True,
        "from": from_version,
        "to": to_version,
        "from_word_count": len(a),
        "to_word_count": len(b),
        "stats": stats,
        "diff": diff,
    }

@router.get("/projects/{project_id}/chapters/{volume}/{chapter}/versions/{version_id}")
async def get_chapter_version(project_id: str, volume: int, chapter: int, version_id: str, user: dict = Depends(require_auth)):
    """获取指定版本内容"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    version_file = os.path.join(project_dir, "版本记录", f"卷{volume}", f"第{chapter:03d}章", f"{version_id}.md")
    
    if not os.path.exists(version_file):
        raise HTTPException(status_code=404, detail="Version not found")
    
    with open(version_file, "r", encoding="utf-8") as f:
        content = f.read()
    
    return {
        "success": True,
        "version_id": version_id,
        "volume": volume,
        "chapter": chapter,
        "content": content,
        "word_count": len(content)
    }

@router.post("/projects/{project_id}/chapters/{volume}/{chapter}/versions/restore")
async def restore_chapter_version(project_id: str, volume: int, chapter: int, request: VersionRestoreRequest, user: dict = Depends(require_auth)):
    """从指定版本恢复"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 获取当前版本（备份）
    current_file = os.path.join(project_dir, "章节", f"卷{volume}", f"第{chapter:03d}章.md")
    if os.path.exists(current_file):
        version_dir = os.path.join(project_dir, "版本记录", f"卷{volume}", f"第{chapter:03d}章")
        os.makedirs(version_dir, exist_ok=True)
        
        with open(current_file, "r", encoding="utf-8") as f:
            backup_content = f.read()
        
        backup_file = os.path.join(version_dir, f"v_{datetime.now().strftime('%Y%m%d_%H%M%S')}_backup.md")
        with open(backup_file, "w", encoding="utf-8") as f:
            f.write(backup_content)
    
    # 读取要恢复的版本
    version_file = os.path.join(project_dir, "版本记录", f"卷{volume}", f"第{chapter:03d}章", f"{request.version_id}.md")
    if not os.path.exists(version_file):
        raise HTTPException(status_code=404, detail="Version not found")
    
    with open(version_file, "r", encoding="utf-8") as f:
        restore_content = f.read()
    
    # 恢复内容
    with open(current_file, "w", encoding="utf-8") as f:
        f.write(restore_content)
    
    # 记录修改日志
    logs_dir = os.path.join(project_dir, "修改记录")
    os.makedirs(logs_dir, exist_ok=True)
    
    log_file = os.path.join(logs_dir, "modifications.json")
    logs = []
    if os.path.exists(log_file):
        with open(log_file, "r", encoding="utf-8") as f:
            logs = json.load(f)
    
    logs.append({
        "timestamp": datetime.now().isoformat(),
        "volume": volume,
        "chapter": chapter,
        "action": "restore_version",
        "version_id": request.version_id,
        "user": user.get("username", "unknown")
    })
    
    with open(log_file, "w", encoding="utf-8") as f:
        json.dump(logs, f, ensure_ascii=False, indent=2)
    
    return {
        "success": True,
        "message": f"已恢复到版本 {request.version_id}",
        "chapter_id": f"{volume}-{chapter}"
    }

@router.get("/projects/{project_id}/chapters/{volume}/{chapter}/logs")
async def get_chapter_logs(project_id: str, volume: int, chapter: int, user: dict = Depends(require_auth)):
    """获取章节修改记录"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    log_file = os.path.join(project_dir, "修改记录", "modifications.json")
    
    if not os.path.exists(log_file):
        return {"logs": []}
    
    with open(log_file, "r", encoding="utf-8") as f:
        all_logs = json.load(f)
    
    # 过滤当前章节的记录
    chapter_logs = [log for log in all_logs if log.get("volume") == volume and log.get("chapter") == chapter]
    
    return {"logs": chapter_logs}

@router.get("/projects/{project_id}/logs")
async def get_all_logs(project_id: str, user: dict = Depends(require_auth)):
    """获取项目所有修改记录"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    log_file = os.path.join(project_dir, "修改记录", "modifications.json")
    
    if not os.path.exists(log_file):
        return {"logs": []}
    
    with open(log_file, "r", encoding="utf-8") as f:
        logs = json.load(f)
    
    return {"logs": logs}

class VersionCleanupRequest(BaseModel):
    """版本清理请求"""
    volume: Optional[int] = None
    chapter: Optional[int] = None
    keep_count: int = 10  # 保留最近N个版本
    before_date: Optional[str] = None  # 只清理此日期之前的版本

@router.post("/projects/{project_id}/chapters/{volume}/{chapter}/versions/cleanup")
async def cleanup_chapter_versions(
    project_id: str,
    volume: int,
    chapter: int,
    request: VersionCleanupRequest,
    user: dict = Depends(require_auth)
):
    """清理章节旧版本"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    version_dir = os.path.join(project_dir, "版本记录", f"卷{volume}", f"第{chapter:03d}章")
    
    if not os.path.exists(version_dir):
        return {"success": True, "deleted": 0, "message": "没有版本文件"}
    
    # 获取所有版本文件
    files = sorted(
        [f for f in os.listdir(version_dir) if f.endswith('.md')],
        key=lambda x: os.path.getmtime(os.path.join(version_dir, x)),
        reverse=True
    )
    
    deleted_count = 0
    
    # 保留最近N个版本
    files_to_keep = set(files[:request.keep_count])
    
    # 检查日期过滤
    before_dt = None
    if request.before_date:
        try:
            before_dt = datetime.fromisoformat(request.before_date)
        except:
            pass
    
    # 删除旧版本
    for filename in files:
        if filename in files_to_keep:
            continue
        
        if before_dt:
            filepath = os.path.join(version_dir, filename)
            mtime = datetime.fromtimestamp(os.path.getmtime(filepath))
            if mtime > before_dt:
                continue
        
        filepath = os.path.join(version_dir, filename)
        try:
            os.remove(filepath)
            deleted_count += 1
        except Exception as e:
            print(f"Failed to delete {filepath}: {e}")
    
    return {
        "success": True,
        "deleted": deleted_count,
        "kept": len(files_to_keep),
        "total_before": len(files)
    }

@router.get("/projects/{project_id}/versions")
async def list_project_versions(project_id: str, user: dict = Depends(require_auth)):
    """项目级版本概览：聚合所有章节的当前字数与版本列表"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")

    chapters_dir = os.path.join(project_dir, "章节")
    chapters: List[dict] = []
    if os.path.exists(chapters_dir):
        for vol_name in sorted(os.listdir(chapters_dir)):
            vm = re.match(r"^卷(\d+)$", vol_name)
            if not vm:
                continue
            volume = int(vm.group(1))
            vol_path = os.path.join(chapters_dir, vol_name)
            if not os.path.isdir(vol_path):
                continue
            for fn in sorted(os.listdir(vol_path)):
                cm = re.match(r"^第(\d+)章\.md$", fn)
                if not cm:
                    continue
                chapter = int(cm.group(1))
                cur_content = ""
                cur_file = os.path.join(vol_path, fn)
                if os.path.exists(cur_file):
                    with open(cur_file, "r", encoding="utf-8") as f:
                        cur_content = f.read()

                version_dir = os.path.join(project_dir, "版本记录", f"卷{volume}", f"第{chapter:03d}章")
                versions: List[dict] = []
                if os.path.exists(version_dir):
                    for vf in sorted(os.listdir(version_dir), reverse=True):
                        if not vf.endswith(".md"):
                            continue
                        vpath = os.path.join(version_dir, vf)
                        with open(vpath, "r", encoding="utf-8") as f:
                            vcontent = f.read()
                        versions.append({
                            "version_id": vf.replace(".md", ""),
                            "created_at": datetime.fromtimestamp(os.stat(vpath).st_mtime).isoformat(),
                            "word_count": len(vcontent),
                            "is_backup": "_backup" in vf,
                        })

                # 提取章节标题（正文首个一级标题，回退 第N章）
                title = f"第{chapter}章"
                tm = re.search(r"^#\s+(.+)$", cur_content, re.MULTILINE)
                if tm:
                    title = tm.group(1).strip()

                chapters.append({
                    "volume": volume,
                    "chapter": chapter,
                    "title": title,
                    # 字数口径与工作台/写作统计统一：剔除章节标题行，
                    # 否则版本页会比工作台多出「28 个标题行」的字数（实测 88,999 vs 88,704）。
                    "current_word_count": count_effective_chars(strip_chapter_title_line(cur_content)),
                    "total_versions": len(versions),
                    "versions": versions,
                })

    # 按 卷->章 排序
    chapters.sort(key=lambda c: (c["volume"], c["chapter"]))
    total_versions = sum(c["total_versions"] for c in chapters)
    total_words = sum(c["current_word_count"] for c in chapters)
    return {
        "success": True,
        "project_id": project_id,
        "total_chapters": len(chapters),
        "total_versions": total_versions,
        "total_words": total_words,
        "chapters": chapters,
    }

class UserPreferences(BaseModel):
    """用户偏好设置"""
    theme: Optional[str] = "system"  # light, dark, system
    language: Optional[str] = "zh-CN"
    auto_review: Optional[bool] = False  # 自动审核开关
    review_threshold: Optional[int] = 80  # 自动审核阈值
    preferred_agent: Optional[str] = "笔墨"  # 偏好的AI Agent
    writing_style: Optional[str] = "自然流畅"  # 写作风格偏好
    notification_settings: Optional[Dict[str, bool]] = None  # 通知设置
    shortcut_keys: Optional[Dict[str, str]] = None  # 快捷键设置

class ConversationMessage(BaseModel):
    """对话消息"""
    role: str  # user, assistant, system
    content: str
    timestamp: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

@router.get("/users/me/preferences")
async def get_user_preferences(user: dict = Depends(require_auth)):
    """获取当前用户偏好设置"""
    user_id = user.get("id")
    if not user_id:
        raise HTTPException(status_code=400, detail="Invalid user")
    
    prefs_dir = "./data/user_preferences"
    os.makedirs(prefs_dir, exist_ok=True)
    
    prefs_file = os.path.join(prefs_dir, f"{user_id}_preferences.json")
    
    if not os.path.exists(prefs_file):
        # 返回默认偏好
        default_prefs = UserPreferences().model_dump()
        return {"success": True, "preferences": default_prefs}
    
    with open(prefs_file, "r", encoding="utf-8") as f:
        preferences = json.load(f)
    
    return {"success": True, "preferences": preferences}

@router.put("/users/me/preferences")
async def update_user_preferences(request: UserPreferences, user: dict = Depends(require_auth)):
    """更新用户偏好设置"""
    user_id = user.get("id")
    if not user_id:
        raise HTTPException(status_code=400, detail="Invalid user")
    
    prefs_dir = "./data/user_preferences"
    os.makedirs(prefs_dir, exist_ok=True)
    
    prefs_file = os.path.join(prefs_dir, f"{user_id}_preferences.json")
    
    # 合并更新
    current_prefs = {}
    if os.path.exists(prefs_file):
        with open(prefs_file, "r", encoding="utf-8") as f:
            current_prefs = json.load(f)
    
    new_prefs = request.model_dump(exclude_none=True)
    current_prefs.update(new_prefs)
    
    with open(prefs_file, "w", encoding="utf-8") as f:
        json.dump(current_prefs, f, ensure_ascii=False, indent=2)
    
    return {"success": True, "preferences": current_prefs}

@router.get("/projects/{project_id}/conversation-history")
async def get_conversation_history(project_id: str, limit: int = 50, offset: int = 0, user: dict = Depends(require_auth)):
    """获取项目对话历史"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    history_file = os.path.join(project_dir, "对话记录", "history.json")
    
    if not os.path.exists(history_file):
        return {"success": True, "messages": [], "total": 0}
    
    with open(history_file, "r", encoding="utf-8") as f:
        all_messages = json.load(f)
    
    total = len(all_messages)
    messages = all_messages[offset:offset + limit]
    
    return {
        "success": True,
        "messages": messages,
        "total": total,
        "limit": limit,
        "offset": offset
    }

@router.post("/projects/{project_id}/conversation-history")
async def save_conversation_message(project_id: str, message: ConversationMessage, user: dict = Depends(require_auth)):
    """保存对话消息到历史"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    history_dir = os.path.join(project_dir, "对话记录")
    os.makedirs(history_dir, exist_ok=True)
    
    history_file = os.path.join(history_dir, "history.json")
    
    messages = []
    if os.path.exists(history_file):
        with open(history_file, "r", encoding="utf-8") as f:
            messages = json.load(f)
    
    # 添加新消息
    new_msg = message.model_dump()
    if not new_msg.get("timestamp"):
        new_msg["timestamp"] = datetime.now().isoformat()
    
    messages.append(new_msg)
    
    # 保留最近1000条消息
    if len(messages) > 1000:
        messages = messages[-1000:]
    
    with open(history_file, "w", encoding="utf-8") as f:
        json.dump(messages, f, ensure_ascii=False, indent=2)
    
    return {"success": True, "message_count": len(messages)}

@router.delete("/projects/{project_id}/conversation-history")
async def clear_conversation_history(project_id: str, user: dict = Depends(require_auth)):
    """清除项目对话历史"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    history_file = os.path.join(project_dir, "对话记录", "history.json")
    
    if os.path.exists(history_file):
        # 先备份
        backup_file = os.path.join(project_dir, "对话记录", f"history_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        with open(history_file, "r", encoding="utf-8") as f:
            content = f.read()
        with open(backup_file, "w", encoding="utf-8") as f:
            f.write(content)
        
        # 清空
        with open(history_file, "w", encoding="utf-8") as f:
            json.dump([], f)
    
    return {"success": True, "message": "对话历史已清除"}

@router.get("/projects/{project_id}/team-memory")
async def get_team_memory(project_id: str, user: dict = Depends(require_auth)):
    """获取团队记忆（共享上下文）"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    memory_file = os.path.join(project_dir, "团队记忆", "memory.json")
    
    if not os.path.exists(memory_file):
        return {"success": True, "memory": [], "summary": ""}
    
    with open(memory_file, "r", encoding="utf-8") as f:
        memory_data = json.load(f)
    
    return {
        "success": True,
        "memory": memory_data.get("entries", []),
        "summary": memory_data.get("summary", ""),
        "last_updated": memory_data.get("last_updated")
    }

@router.post("/projects/{project_id}/team-memory")
async def add_team_memory(project_id: str, entry: Dict[str, Any], user: dict = Depends(require_auth)):
    """添加团队记忆条目"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    memory_dir = os.path.join(project_dir, "团队记忆")
    os.makedirs(memory_dir, exist_ok=True)
    
    memory_file = os.path.join(memory_dir, "memory.json")
    
    memory_data = {"entries": [], "summary": "", "last_updated": None}
    if os.path.exists(memory_file):
        with open(memory_file, "r", encoding="utf-8") as f:
            memory_data = json.load(f)
    
    # 添加新条目
    new_entry = {
        "id": f"mem_{len(memory_data['entries']) + 1}",
        "content": entry.get("content", ""),
        "type": entry.get("type", "note"),  # note, decision, context, reminder
        "created_by": user.get("username", "unknown"),
        "created_at": datetime.now().isoformat(),
        "tags": entry.get("tags", []),
        "pinned": entry.get("pinned", False)
    }
    
    memory_data["entries"].append(new_entry)
    memory_data["last_updated"] = datetime.now().isoformat()
    
    with open(memory_file, "w", encoding="utf-8") as f:
        json.dump(memory_data, f, ensure_ascii=False, indent=2)
    
    return {"success": True, "entry": new_entry}

@router.delete("/projects/{project_id}/team-memory/{memory_id}")
async def delete_team_memory(project_id: str, memory_id: str, user: dict = Depends(require_auth)):
    """删除团队记忆条目"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    memory_file = os.path.join(project_dir, "团队记忆", "memory.json")
    
    if not os.path.exists(memory_file):
        raise HTTPException(status_code=404, detail="Memory not found")
    
    with open(memory_file, "r", encoding="utf-8") as f:
        memory_data = json.load(f)
    
    original_count = len(memory_data["entries"])
    memory_data["entries"] = [
        e for e in memory_data["entries"] if e.get("id") != memory_id
    ]
    
    if len(memory_data["entries"]) == original_count:
        raise HTTPException(status_code=404, detail="Memory entry not found")
    
    memory_data["last_updated"] = datetime.now().isoformat()
    
    with open(memory_file, "w", encoding="utf-8") as f:
        json.dump(memory_data, f, ensure_ascii=False, indent=2)
    
    return {"success": True, "message": "记忆已删除"}

class GenerateImageRequest(BaseModel):
    """Agnes 图像生成请求（默认 agnes-image-2.5-flash，多图合成自动切 2.1-flash）"""
    prompt: str
    size: str = "2K"                 # 1K/2K/3K/4K
    ratio: str = "1:1"              # 1:1、3:4、16:9、9:16 等
    image: Optional[List[str]] = None  # 参考图（公网 URL 或 Data URI），用于图生图/多图合成
    return_base64: bool = False     # True 时返回 b64_json 而非 URL
    response_format: Optional[str] = None  # "url" / "b64_json"
    model: Optional[str] = None     # 显式指定图像模型；缺省按 image 数量自动选择

class GenerateVideoRequest(BaseModel):
    """Agnes 视频生成请求（agnes-video-2.5-flash，异步任务）"""
    prompt: str
    mode: str = "text"              # text / keyframe / reference
    seconds: str = "5"              # "4"~"12"
    aspect_ratio: str = "16:9"
    seed: Optional[int] = None
    first_frame: Optional[str] = None  # keyframe 模式
    last_frame: Optional[str] = None   # keyframe 模式
    images: Optional[List[str]] = None  # reference 模式（≤5）
    audios: Optional[List[str]] = None  # reference 模式（≤3）

@router.post("/projects/{project_id}/generate-image")
async def generate_image(
    project_id: str,
    request: GenerateImageRequest,
    user: dict = Depends(require_auth),
):
    """调用 Agnes 图像模型生成 / 编辑图片（同步）。"""
    _validate_project_id(project_id)
    if not media_generator.configured:
        raise HTTPException(status_code=400, detail="AGNES_API_KEY 未配置，无法生成图像")
    try:
        result = await media_generator.generate_image(
            prompt=request.prompt,
            size=request.size,
            ratio=request.ratio,
            image=request.image,
            return_base64=request.return_base64,
            response_format=request.response_format,
            model=request.model,
        )
    except MediaError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return {"success": True, **result}

@router.post("/projects/{project_id}/generate-video")
async def generate_video(
    project_id: str,
    request: GenerateVideoRequest,
    user: dict = Depends(require_auth),
):
    """创建 Agnes 视频生成任务（异步）。返回 video_id，随后轮询查询接口取结果。"""
    _validate_project_id(project_id)
    if not media_generator.configured:
        raise HTTPException(status_code=400, detail="AGNES_API_KEY 未配置，无法生成视频")
    try:
        result = await media_generator.create_video(
            prompt=request.prompt,
            mode=request.mode,
            seconds=request.seconds,
            aspect_ratio=request.aspect_ratio,
            seed=request.seed,
            first_frame=request.first_frame,
            last_frame=request.last_frame,
            images=request.images,
            audios=request.audios,
        )
    except MediaError as e:
        raise HTTPException(status_code=502, detail=str(e))

    video_id = result.get("video_id")
    resp = {"success": True, **result}
    if video_id:
        resp["poll_path"] = f"/projects/{project_id}/video-status/{video_id}"
    return resp

@router.get("/projects/{project_id}/video-status/{video_id}")
async def video_status(
    project_id: str,
    video_id: str,
    user: dict = Depends(require_auth),
):
    """查询 Agnes 视频任务状态；status=completed 时返回视频 URL。"""
    _validate_project_id(project_id)
    if not media_generator.configured:
        raise HTTPException(status_code=400, detail="AGNES_API_KEY 未配置")
    try:
        result = await media_generator.get_video_status(video_id)
    except MediaError as e:
        raise HTTPException(status_code=502, detail=str(e))
class QuoteAddRequest(BaseModel):
    """金句收藏请求"""
    text: str
    source: Optional[str] = ""
    note: Optional[str] = ""


def _quotes_path(project_id: str) -> str:
    return os.path.join(project_manager.projects_root, project_id, "金句收藏", "quotes.json")


def _load_quotes(path: str) -> list:
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, list) else []
        except (json.JSONDecodeError, TypeError):
            return []
    return []


@router.get("/projects/{project_id}/quotes")
async def list_quotes(project_id: str, user: dict = Depends(require_auth)):
    """获取项目金句收藏列表"""
    project_id = _validate_project_id(project_id)
    path = _quotes_path(project_id)
    return {"success": True, "quotes": _load_quotes(path)}


@router.post("/projects/{project_id}/quotes")
async def add_quote(project_id: str, request: QuoteAddRequest, user: dict = Depends(require_auth)):
    """收藏一条金句"""
    project_id = _validate_project_id(project_id)
    text = (request.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="金句内容不能为空")
    path = _quotes_path(project_id)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    quotes = _load_quotes(path)
    quote = {
        "id": "q_" + datetime.now().strftime("%Y%m%d%H%M%S") + "_" + str(len(quotes)),
        "text": text,
        "source": (request.source or "").strip(),
        "note": (request.note or "").strip(),
        "created_at": datetime.now().isoformat(),
    }
    quotes.append(quote)
    from src.utils.atomic_io import atomic_write_json
    atomic_write_json(path, quotes)
    return {"success": True, "quote": quote, "count": len(quotes)}


@router.delete("/projects/{project_id}/quotes/{quote_id}")
async def delete_quote(project_id: str, quote_id: str, user: dict = Depends(require_auth)):
    """删除一条金句"""
    project_id = _validate_project_id(project_id)
    path = _quotes_path(project_id)
    quotes = _load_quotes(path)
    remain = [q for q in quotes if q.get("id") != quote_id]
    if len(remain) == len(quotes):
        raise HTTPException(status_code=404, detail="金句不存在")
    from src.utils.atomic_io import atomic_write_json
    atomic_write_json(path, remain)
class ChatMessageItem(BaseModel):
    """聊天消息"""
    id: str = ""
    type: str = "user"
    role: str = ""
    content: str = ""
    timestamp: int = 0
    chapter_id: Optional[str] = ""


class ChatsSaveRequest(BaseModel):
    """聊天记录保存请求"""
    channel: str = "chapter"
    messages: List[ChatMessageItem] = []


def _chats_path(project_id: str, channel: str) -> str:
    return os.path.join(project_manager.projects_root, project_id, "聊天记录", channel + ".json")


@router.get("/projects/{project_id}/chats")
async def get_chats(project_id: str, channel: str = "chapter", user: dict = Depends(require_auth)):
    """获取项目聊天记录"""
    project_id = _validate_project_id(project_id)
    channel = channel if channel in ("chapter", "team") else "chapter"
    path = _chats_path(project_id, channel)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return {"success": True, "messages": data if isinstance(data, list) else []}
        except (json.JSONDecodeError, TypeError):
            return {"success": True, "messages": []}
    return {"success": True, "messages": []}


@router.post("/projects/{project_id}/chats")
async def save_chats(project_id: str, request: ChatsSaveRequest, user: dict = Depends(require_auth)):
    """保存项目聊天记录（全量覆盖，最多保留 200 条）"""
    project_id = _validate_project_id(project_id)
    channel = request.channel if request.channel in ("chapter", "team") else "chapter"
    path = _chats_path(project_id, channel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    msgs = [m.model_dump() for m in request.messages][-200:]
    from src.utils.atomic_io import atomic_write_json
    atomic_write_json(path, msgs)
    return {"success": True, "count": len(msgs)}


@router.get("/projects/{project_id}/dashboard")
async def get_dashboard(project_id: str, user: dict = Depends(require_auth)):
    """创作数据看板：字数/章节统计、更新日历、金句统计

    字数统一由 `scan_chapter_words` 计算（有效字数口径），与 /progress 同源。
    """
    import collections
    from src.utils.word_stats import scan_chapter_words
    project_id = _validate_project_id(project_id)
    proj_root = os.path.join(project_manager.projects_root, project_id)
    daily_words = collections.Counter()   # 日期 -> 字数（按版本记录 mtime）
    daily_chapters = collections.Counter()  # 日期 -> 章节数

    stats = scan_chapter_words(proj_root)
    for c in stats["chapters"]:
        day = datetime.fromtimestamp(c["mtime"]).strftime("%Y-%m-%d")
        daily_words[day] += c["words"]
        daily_chapters[day] += 1

    chapter_stats = [
        {"volume": c["volume"], "chapter": c["chapter"], "title": c["title"],
         "words": c["words"], "file": c["file"]}
        for c in stats["chapters"]
    ]
    total_words = stats["total_words"]

    # 金句统计
    quotes_path = os.path.join(proj_root, "金句收藏", "quotes.json")
    quotes = []
    if os.path.exists(quotes_path):
        try:
            with open(quotes_path, "r", encoding="utf-8") as f:
                qd = json.load(f)
            quotes = qd if isinstance(qd, list) else []
        except (json.JSONDecodeError, TypeError):
            quotes = []

    recent = sorted(daily_chapters.keys(), reverse=True)[:30]
    calendar = [
        {"date": d, "chapters": daily_chapters[d], "words": daily_words[d]}
        for d in recent
    ]

    return {
        "success": True,
        "total_words": total_words,
        "total_chapters": len(chapter_stats),
        "total_quotes": len(quotes),
        "chapters": chapter_stats,
        "calendar": calendar,
        "recent_days": len(recent),
    }

