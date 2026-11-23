# -*- coding: utf-8 -*-
"""网文增强工具"""
import asyncio, os, json, re
from typing import Dict
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from src.api.deps import project_manager, require_auth

router = APIRouter(tags=["网文工具"])


async def _ai_suggestion(prompt: str, max_tokens: int = 400, timeout: float = 40):
    """统一的"AI 建议"调用入口。

    返回 (建议文本, 失败原因)。失败不抛异常（工具本身还有规则类结果可看），
    但原因必须带回界面——以前多处 except: pass，作者只看到结果少了半截，
    分不清是模型没配上、被限流，还是这章真的没建议。
    """
    try:
        from src.core.model_manager import ModelManager
        mm = ModelManager(enable_router=False)
        result = await asyncio.wait_for(
            mm.call_model(mm.default_model, prompt, max_tokens=max_tokens), timeout=timeout
        )
        if result.get('success') and result.get('response'):
            return result['response'].strip(), None
        return None, result.get('error') or '模型未返回内容'
    except asyncio.TimeoutError:
        return None, f'模型 {int(timeout)} 秒未返回（大概率触发限流）'
    except Exception as e:
        return None, f'AI 调用异常：{e}'


SENSITIVE_WORDS = {
    "政治敏感": [
        "政府", "官员", "腐败", "贪污", "上访", "游行", "示威",
        "革命", "起义", "造反", "专制", "独裁",
    ],
    "色情低俗": [
        "做爱", "性交", "上床", "床戏", "裸", "胸", "臀",
        "强奸", "猥亵", "卖淫", "嫖娼", "妓",
        "呻吟", "高潮", "性爱", "情欲", "肉欲",
    ],
    "暴力血腥": [
        "杀人", "血腥", "屠杀", "虐杀", "酷刑", "折磨",
        "断肢", "残肢", "血肉模糊", "脑浆", "肠子",
        "跳楼", "上吊", "自杀", "自残",
    ],
    "违法犯罪": [
        "毒品", "吸毒", "贩毒", "走私", "偷渡", "赌博",
        "诈骗", "抢劫", "盗窃", "绑架", "勒索",
        "枪支", "弹药", "炸药", "炸弹",
    ],
    "其他雷区": [
        "自杀", "自残", "抑郁症", "精神分裂",
        "黑社会", "黑帮", "混混", "地痞",
        "迷信", "算命", "风水", "巫术",
    ],
}

class SensCheckReq(BaseModel):
    volume: int
    chapter: int

@router.post("/projects/{project_id}/sensitive-check")
async def sensitive_check(project_id: str, req: SensCheckReq, user: dict = Depends(require_auth)):
    pdir = os.path.join(project_manager.projects_root, project_id)
    cf = os.path.join(pdir, "章节", f"卷{req.volume}", f"第{req.chapter:03d}章.md")
    if not os.path.exists(cf):
        raise HTTPException(404, "Chapter not found")
    with open(cf, "r", encoding="utf-8") as f:
        content = f.read()
    issues = {}
    total = 0
    for cat, words in SENSITIVE_WORDS.items():
        ci = []
        for w in words:
            c = content.count(w)
            if c > 0:
                ci.append({"word": w, "count": c})
                total += c
        if ci:
            issues[cat] = ci
    return {"total": total, "issues": issues}

class HookCheckReq(BaseModel):
    volume: int
    chapter: int


def _hook_features(ending: str) -> dict:
    """章末钩子的可解释判定。

    旧实现只认「？ 竟然 居然 难道 到底 究竟」6 个字面词，像「它记住你了」
    这种最典型的"未解信息"式钩子一个都不命中，被误判成弱钩子。
    这里补上未解实体一类（声音/目光/记住/等着…），并把命中依据一起返回，
    让每一条判定都能被人工复核，而不是只给一个真假。
    """
    text = ending or ""
    patterns = {
        "suspense": r"[？?…]|竟然|居然|难道|到底|究竟|怎么|为什么|是谁|谁在|还没|尚未|没有回答|沉默",
        "reversal": r"原来|竟然|居然|没想到|谁知|反转|却是|并不是|反而",
        "conflict": r"杀|战|打|怒|仇|敌|冲|撞|死|血|拼|斗|剑|刀|掌|轰|碎|裂",
        "emotion": r"泪|哭|笑|痛|爱|恨|心|情|感|颤|抖|喘|热|冷",
        "unresolved": r"声音|呼吸|目光|影子|脚步|气息|记住|等着|来了|响起|传来|凝望|回头|睁眼|名字|忘了|认得",
    }
    hits = {k: bool(re.search(v, text)) for k, v in patterns.items()}
    # "一个不该出现的东西出现/被提到"本身就是悬念，归入 suspense 计分
    suspense = hits["suspense"] or hits["unresolved"]
    score = sum([suspense * 25, hits["reversal"] * 25, hits["conflict"] * 25, hits["emotion"] * 25])
    return {
        "suspense": suspense,
        "reversal": hits["reversal"],
        "conflict": hits["conflict"],
        "emotion": hits["emotion"],
        "unresolved": hits["unresolved"],
        "hit": [k for k, v in hits.items() if v],
        "score": score,
    }


@router.post("/projects/{project_id}/hook-check")
async def hook_check(project_id: str, req: HookCheckReq, user: dict = Depends(require_auth)):
    pdir = os.path.join(project_manager.projects_root, project_id)
    cf = os.path.join(pdir, "章节", f"卷{req.volume}", f"第{req.chapter:03d}章.md")
    if not os.path.exists(cf):
        raise HTTPException(404, "Chapter not found")
    with open(cf, "r", encoding="utf-8") as f:
        content = f.read()
    ending = content[-500:] if len(content) > 500 else content
    feats = _hook_features(ending)
    has_suspense = feats["suspense"]
    has_reversal = feats["reversal"]
    has_conflict = feats["conflict"]
    has_emotion = feats["emotion"]
    score = feats["score"]
    level = "strong" if score >= 75 else ("medium" if score >= 50 else "weak")
    
    # 先尝试调用 AI 模型生成改进建议
    ai_suggestion = None
    ai_error = None
    try:
        from src.core.model_manager import ModelManager
        mm = ModelManager(enable_router=False)
        prompt = f"""你是一位资深网文编辑。请评估下面这段章末结尾的"钩子"质量，并给出具体的改进建议。

章末结尾：
{ending}

当前评分：{score}/100（{level}）

请输出：
1. 一段简短的评价（50字以内）
2. 一条具体的改进建议（怎么改能让钩子更强）

直接输出文字，不要 JSON 或其他格式。"""
        
        result = await asyncio.wait_for(mm.call_model(mm.default_model, prompt, max_tokens=200), timeout=75)
        if result.get('success') and result.get('response'):
            ai_suggestion = result['response'].strip()
        else:
            ai_error = result.get('error') or '模型返回空内容'
    except asyncio.TimeoutError:
        # TimeoutError 的 str() 是空的，直接拼到消息里会变成"AI 调用异常："孤零零一句
        # 超时预算已按工具不同放到 75–85 秒，写死「40 秒」会与真实行为不符
        ai_error = '模型超时未返回（大概率触发限流），请稍后重试'
    except Exception as e:
        ai_error = f'AI 调用异常：{e}'
    
    return {
        "score": score,
        "level": level,
        "has_suspense": has_suspense,
        "has_reversal": has_reversal,
        "has_conflict": has_conflict,
        "has_emotion": has_emotion,
        "hook_signals": feats["hit"],
        "ai_suggestion": ai_suggestion,
        "is_ai": ai_suggestion is not None,
        "ai_error": ai_error,
    }

# 伏笔的读写统一由 tracking.py 的 /foreshadows + ForeshadowingTracker 提供。
# 这里原来的 GET/POST 读的是项目根 foreshadows.json（该文件从不生成，恒为空表），
# 且被先注册的 tracking 路由遮蔽；PUT 未被遮蔽却会写进空表，属于幽灵写入，已一并删除。

class StuckRescueReq(BaseModel):
    volume: int
    current_chapter: int

@router.post("/projects/{project_id}/stuck-rescue")
async def stuck_rescue(project_id: str, req: StuckRescueReq, user: dict = Depends(require_auth)):
    pdir = os.path.join(project_manager.projects_root, project_id)
    recent = ""
    for ch in range(max(1, req.current_chapter - 3), req.current_chapter + 1):
        ch_file = os.path.join(pdir, "章节", f"卷{req.volume}", f"第{ch:03d}章.md")
        if os.path.exists(ch_file):
            with open(ch_file, "r", encoding="utf-8") as f:
                recent += f.read()[-500:] + "\n\n"
    
    # 模板降级方案
    template_options = [
        {"title": "方向A：稳扎稳打", "summary": "延续当前剧情线，主角按计划推进，解决眼前的小冲突。适合稳定更新期。", "tone": "平稳推进"},
        {"title": "方向B：插入小高潮", "summary": "突然插入意外事件：反派提前出现、神秘人现身、主角发现惊天秘密。把爽点提前。", "tone": "小高潮"},
        {"title": "方向C：突然反转", "summary": "最信任的人原来是反派？死掉的人其实没死？制造一个让读者炸锅的反转。", "tone": "大反转"}
    ]
    template_analysis = "已读取最近 3 章剧情，建议根据当前卷节奏选择：最近 3 章平淡就选 B 或 C；刚打完大 BOSS 就选 A 缓一缓。"
    
    # 先尝试调用 AI 模型
    ai_options = None
    ai_analysis = None
    ai_error = None
    try:
        from src.core.model_manager import ModelManager
        mm = ModelManager(enable_router=False)
        prompt = f"""你是一位资深网文作者。作者现在卡文了，请根据最近 3 章的剧情，给出 3 个接下来的剧情方向建议。

最近 3 章剧情摘要：
{recent[:1000]}

请输出：
1. 3 个不同的剧情方向（每个方向要有：标题、一句话简介、适合的节奏）
2. 一段简短的分析，告诉作者当前剧情处于什么阶段，适合选哪个方向

格式要求：用 JSON 格式输出，不要有其他解释文字。"""
        
        result = await asyncio.wait_for(mm.call_model(mm.default_model, prompt, max_tokens=500), timeout=75)
        if result.get('success') and result.get('response'):
            # 尝试解析 AI 返回的 JSON
            try:
                import json
                ai_result = json.loads(result['response'])
                ai_options = ai_result.get('options', template_options)
                ai_analysis = ai_result.get('analysis', template_analysis)
            except:
                # JSON 解析失败，用模板
                pass
    except Exception as e:
        ai_error = f'AI 调用异常，已改用模板：{e}'

    return {
        "options": ai_options or template_options,
        "analysis": ai_analysis or template_analysis,
        "is_ai": ai_options is not None,
        "ai_error": ai_error,
    }

# 完整敏感词库

# 敏感词管理 API
class AddWordReq(BaseModel):
    category: str
    word: str

@router.get('/sensitive-words')
async def get_words(user: dict = Depends(require_auth)):
    return SENSITIVE_WORDS

@router.post('/sensitive-words')
async def add_word(req: AddWordReq, user: dict = Depends(require_auth)):
    if req.category not in SENSITIVE_WORDS:
        SENSITIVE_WORDS[req.category] = []
    if req.word not in SENSITIVE_WORDS[req.category]:
        SENSITIVE_WORDS[req.category].append(req.word)
    return {'ok': True}

# 伏笔更新 API 已删除：原 PUT 写项目根 foreshadows.json（空表），状态改不动还把
# 幽灵写入坐实。回收改走 POST /projects/{id}/foreshadows/resolve（tracking.py）。

# 爽点密度分析 API
SHUANG_WORDS = {
    "升级": ["突破", "升级", "晋级", "进阶", "突破瓶颈", "顿悟"],
    "打脸": ["嘲讽", "打脸", "震惊", "不敢相信", "傻眼", "目瞪口呆"],
    "收获": ["获得", "得到", "捡到", "收获", "宝物", "秘籍"],
    "复仇": ["报仇", "复仇", "血债血偿", "手刃", "干掉", "灭了"],
    "认可": ["崇拜", "敬佩", "敬畏", "女神", "美女", "倒追"]
}

@router.post('/projects/{project_id}/shuang-analysis')
async def shuang_analysis(project_id: str, req: SensCheckReq, user: dict = Depends(require_auth)):
    pdir = os.path.join(project_manager.projects_root, project_id)
    cf = os.path.join(pdir, '章节', f'卷{req.volume}', f'第{req.chapter:03d}章.md')
    if not os.path.exists(cf):
        raise HTTPException(404, 'Chapter not found')
    with open(cf, 'r', encoding='utf-8') as f:
        content = f.read()
    # 爽点密度按有效字数算：用 len(content) 会把标题行和换行算进去，与全站口径不一致
    from src.utils.word_stats import count_effective_chars, strip_chapter_title_line
    total_chars = count_effective_chars(strip_chapter_title_line(content))
    results = {}
    matched = {}
    total_hits = 0
    for cat, words in SHUANG_WORDS.items():
        hits = 0
        hit_words = []
        for w in words:
            c = content.count(w)
            if c:
                hits += c
                hit_words.append(f'{w}×{c}')
        results[cat] = hits
        matched[cat] = hit_words
        total_hits += hits
    density = round(total_hits / max(total_chars / 1000, 1), 1)
    if density >= 5:
        level = '高爽点'
    elif density >= 2:
        level = '中等'
    else:
        level = '平淡'
    
    # 先尝试调用 AI 模型生成改进建议
    ai_suggestion = None
    ai_error = None
    try:
        from src.core.model_manager import ModelManager
        mm = ModelManager(enable_router=False)
        prompt = f"""你是一位资深网文编辑。请分析下面这一章的爽点分布，并给出改进建议。

章节内容摘要：
{content[:1000]}

当前爽点密度：{density}/千字（{level}）

各类型统计：
{results}

请输出：
1. 一段简短的评价（50字以内）：这一章的爽点节奏是否合理？
2. 一条具体的改进建议（如果需要的话）

直接输出文字，不要 JSON 或其他格式。"""
        
        result = await asyncio.wait_for(mm.call_model(mm.default_model, prompt, max_tokens=200), timeout=75)
        if result.get('success') and result.get('response'):
            ai_suggestion = result['response'].strip()
        else:
            ai_error = result.get('error') or '模型返回空内容'
    except asyncio.TimeoutError:
        # TimeoutError 的 str() 是空的，直接拼到消息里会变成"AI 调用异常："孤零零一句
        # 超时预算已按工具不同放到 75–85 秒，写死「40 秒」会与真实行为不符
        ai_error = '模型超时未返回（大概率触发限流），请稍后重试'
    except Exception as e:
        ai_error = f'AI 调用异常：{e}'
    
    return {
        'density': density,
        'level': level,
        'details': results,
        # 0 命中到底意味着什么，作者看不出来。把命中词和词典覆盖面一起返回：
        # 「全 0」= 这一章没出现升级/打脸/收获/复仇/认可这五类显性词，
        # 不等于本章没有爽点（谈判章、疑云章本来就靠悬念）。
        'matched': matched,
        'basis': '按升级/打脸/收获/复仇/认可五类共 ' + str(sum(len(v) for v in SHUANG_WORDS.values())) + ' 个显性关键词的字面命中数统计；0 命中只说明没有这些词，不能据此判定本章平淡。',
        'total_chars': total_chars,
        'ai_suggestion': ai_suggestion,
        'is_ai': ai_suggestion is not None,
        'ai_error': ai_error,
    }

# 章末预告生成 API
@router.post('/projects/{project_id}/chapter-preview')
async def chapter_preview(project_id: str, req: SensCheckReq, user: dict = Depends(require_auth)):
    pdir = os.path.join(project_manager.projects_root, project_id)
    cf = os.path.join(pdir, '章节', f'卷{req.volume}', f'第{req.chapter:03d}章.md')
    if not os.path.exists(cf):
        raise HTTPException(404, 'Chapter not found')
    with open(cf, 'r', encoding='utf-8') as f:
        content = f.read()
    last_para = content.strip().split('\n')[-3:]
    preview = '下一章预告：' + ' '.join(last_para) + '...（未完待续）'
    return {'preview': preview, 'next_chapter': req.chapter + 1}

# 书名 A/B 方案 API
class TitleReq(BaseModel):
    genre: str = ''
    keywords: str = ''

@router.post('/title-suggest')
async def title_suggest(req: TitleReq, user: dict = Depends(require_auth)):
    titles = [
        {'name': '《{kw}：我在{genre}逆天改命》', 'type': '爽文型', 'desc': '突出主角逆袭'},
        {'name': '《{kw}：从{genre}开始无敌》', 'type': '无敌流', 'desc': '突出主角实力'},
        {'name': '《{kw}：{genre}之最强传说》', 'type': '传说型', 'desc': '突出史诗感'},
        {'name': '《{kw}》', 'type': '简洁型', 'desc': '直接用核心关键词'},
    ]
    result = []
    kw = req.keywords or '主角'
    g = req.genre or '异界'
    for t in titles:
        name = t['name'].replace('{kw}', kw).replace('{genre}', g)
        result.append({'name': name, 'type': t['type'], 'desc': t['desc']})
    return {'titles': result}

# 读者视角弃书预判 API
@router.post('/projects/{project_id}/dropout-analysis')
async def dropout_analysis(project_id: str, req: SensCheckReq, user: dict = Depends(require_auth)):
    pdir = os.path.join(project_manager.projects_root, project_id)
    cf = os.path.join(pdir, '章节', f'卷{req.volume}', f'第{req.chapter:03d}章.md')
    if not os.path.exists(cf):
        raise HTTPException(404, 'Chapter not found')
    with open(cf, 'r', encoding='utf-8') as f:
        content = f.read()
    issues = []
    total = len(content)
    paragraphs = [p for p in content.split(chr(10)) if p.strip()]
    avg_para_len = total / max(len(paragraphs), 1)
    if avg_para_len > 200:
        issues.append({'type': '段落过长', 'level': 'warn', 'desc': '平均段落过长，读者容易疲劳'})
    if total < 2000:
        issues.append({'type': '章节过短', 'level': 'warn', 'desc': '本章字数不足'})
    dialogues = [p for p in paragraphs if ('「' in p and '」' in p) or ('“' in p and '”' in p)]
    if len(dialogues) < 3:
        issues.append({'type': '对话太少', 'level': 'warn', 'desc': '本章对话太少，太像旁白流水账'})
    cliff_words = ['突然', '忽然', '就在这时', '没想到']
    has_cliff = any(w in content[-500:] for w in cliff_words)
    if not has_cliff:
        issues.append({'type': '结尾平淡', 'level': 'warn', 'desc': '章末没有悬念钩子'})
    dropout_score = len(issues) * 20
    level = '高风险' if dropout_score >= 60 else '中风险' if dropout_score >= 30 else '低风险'
    
    # 先尝试调用 AI 模型生成改进建议
    ai_suggestion = None
    ai_error = None
    try:
        from src.core.model_manager import ModelManager
        mm = ModelManager(enable_router=False)
        prompt = f"""你是一位挑剔的网文读者。请站在读者视角，评估下面这一章的弃书风险，并给出改进建议。

章节内容摘要：
{content[:1000]}

当前弃书风险评分：{dropout_score}/100（{level}）

发现的问题：
{issues}

请输出：
1. 一段简短的评价（50字以内）：作为读者，你会想继续看下去吗？
2. 一条最关键的改进建议：怎么改能让读者不弃书？

直接输出文字，不要 JSON 或其他格式。"""
        
        result = await asyncio.wait_for(mm.call_model(mm.default_model, prompt, max_tokens=200), timeout=75)
        if result.get('success') and result.get('response'):
            ai_suggestion = result['response'].strip()
        else:
            ai_error = result.get('error') or '模型返回空内容'
    except asyncio.TimeoutError:
        # TimeoutError 的 str() 是空的，直接拼到消息里会变成"AI 调用异常："孤零零一句
        # 超时预算已按工具不同放到 75–85 秒，写死「40 秒」会与真实行为不符
        ai_error = '模型超时未返回（大概率触发限流），请稍后重试'
    except Exception as e:
        ai_error = f'AI 调用异常：{e}'
    
    return {
        'dropout_score': dropout_score,
        'level': level,
        'issues': issues,
        'ai_suggestion': ai_suggestion,
        'is_ai': ai_suggestion is not None,
        'ai_error': ai_error,
    }

# 平台规则适配 API
# 字数口径统一由 src.core.platform_rules 提供，避免同一平台出现两套数字
from src.core.platform_rules import PLATFORM_WORD_LIMITS

_PLATFORM_SHORT_NAMES = {'qidian': '起点', 'fanqie': '番茄', 'jjwxc': '晋江'}
PLATFORM_RULES = {
    k: {'min_words': v['min'], 'max_words': v['max'], 'name': _PLATFORM_SHORT_NAMES[k]}
    for k, v in PLATFORM_WORD_LIMITS.items()
    if k in _PLATFORM_SHORT_NAMES
}

@router.post('/projects/{project_id}/platform-check')
async def platform_check(project_id: str, req: SensCheckReq, platform: str = 'qidian', user: dict = Depends(require_auth)):
    pdir = os.path.join(project_manager.projects_root, project_id)
    cf = os.path.join(pdir, '章节', f'卷{req.volume}', f'第{req.chapter:03d}章.md')
    if not os.path.exists(cf):
        raise HTTPException(404, 'Chapter not found')
    with open(cf, 'r', encoding='utf-8') as f:
        content = f.read()
    # 与其他工具统一到 word_stats 唯一口径：剥掉首部标题行，避免出现 3709/3697 两个数
    from src.utils.word_stats import count_effective_chars, strip_chapter_title_line
    raw_chars = len(content)
    total = count_effective_chars(strip_chapter_title_line(content))
    rule = PLATFORM_RULES.get(platform, PLATFORM_RULES['qidian'])
    issues = []
    if total < rule['min_words']:
        issues.append({'type': '字数不足', 'desc': '字数不够'})
    if total > rule['max_words']:
        issues.append({'type': '字数超标', 'desc': '字数太多'})
    return {'platform': rule['name'], 'total_words': total, 'raw_chars': raw_chars, 'issues': issues}

# 角色对话风格一致性检查 API
@router.post('/projects/{project_id}/dialogue-check')
async def dialogue_check(project_id: str, req: SensCheckReq, user: dict = Depends(require_auth)):
    pdir = os.path.join(project_manager.projects_root, project_id)
    cf = os.path.join(pdir, '章节', f'卷{req.volume}', f'第{req.chapter:03d}章.md')
    if not os.path.exists(cf):
        raise HTTPException(404, 'Chapter not found')
    with open(cf, 'r', encoding='utf-8') as f:
        content = f.read()
    lines = content.split(chr(10))
    dialogues = []
    for line in lines:
        # 中文正文的对话既可能用「」，也可能用“”；只认「」会把整章判成 0 句对话
        for lq, rq in (('「', '」'), ('“', '”')):
            if lq in line and rq in line and line.index(rq) > line.index(lq):
                start = line.index(lq) + 1
                end = line.index(rq)
                dialogues.append(line[start:end])
                break
    if not dialogues:
        return {'total': 0, 'issues': [], 'msg': '本章没有对话'}
    lengths = [len(d) for d in dialogues]
    avg_len = sum(lengths) / len(lengths)
    issues = []
    for i, (d, l) in enumerate(zip(dialogues, lengths)):
        if l > avg_len * 2:
            issues.append({'type': '对话过长', 'line': i+1, 'desc': f'第{i+1}句对话{l}字，远超平均{int(avg_len)}字，可能是旁白写成了对话'})
        if l < 2:
            issues.append({'type': '对话过短', 'line': i+1, 'desc': f'第{i+1}句对话只有{l}字，可能是标点错误'})
    
    # 先尝试调用 AI 模型生成改进建议
    ai_suggestion = None
    ai_error = None
    try:
        from src.core.model_manager import ModelManager
        mm = ModelManager(enable_router=False)
        prompt = f"""你是一位资深网文编辑。请检查下面这一章的对话质量，并给出改进建议。

对话列表（共{len(dialogues)}句）：
{dialogues[:10]}

平均对话长度：{int(avg_len)}字

发现的问题：
{issues}

请输出：
1. 一段简短的评价（50字以内）：对话质量如何？是否自然？
2. 一条具体的改进建议

直接输出文字，不要 JSON 或其他格式。"""
        
        result = await asyncio.wait_for(mm.call_model(mm.default_model, prompt, max_tokens=200), timeout=75)
        if result.get('success') and result.get('response'):
            ai_suggestion = result['response'].strip()
        else:
            ai_error = result.get('error') or '模型返回空内容'
    except asyncio.TimeoutError:
        # TimeoutError 的 str() 是空的，直接拼到消息里会变成"AI 调用异常："孤零零一句
        # 超时预算已按工具不同放到 75–85 秒，写死「40 秒」会与真实行为不符
        ai_error = '模型超时未返回（大概率触发限流），请稍后重试'
    except Exception as e:
        ai_error = f'AI 调用异常：{e}'
    
    return {
        'total': len(dialogues),
        'avg_len': int(avg_len),
        'issues': issues,
        'ai_suggestion': ai_suggestion,
        'is_ai': ai_suggestion is not None,
        'ai_error': ai_error,
    }

# F01 - 竞品书名分析 API
class TitleAnalysisReq(BaseModel):
    genre: str = '末世'
    platform: str = 'qidian'

@router.post('/title-analysis')
async def title_analysis(req: TitleAnalysisReq, user: dict = Depends(require_auth)):
    genre = (req.genre or '').strip() or '玄幻'
    platform_names = {'qidian': '起点中文网', 'fanqie': '番茄小说', 'jjwxc': '晋江文学城'}
    platform_name = platform_names.get(req.platform, req.platform)

    # 爆款书名公式（模板兜底用）
    formulas = {
        "玄幻": ["[废柴]+[金手指]+[逆袭]", "[宗门]+[复仇]+[登顶]", "[异火]+[炼药]+[帝位]"],
        "末世": ["[身份]+[金手指]+[反差]", "[重生]+[时间]+[逆袭]", "[系统]+[任务]+[爽点]"],
        "系统": ["[开局]+[奖励]+[升级]", "[诸天]+[穿梭]+[收集]", "[反派]+[洗白]+[逆袭]"],
        "重生": ["[年代]+[回忆]+[改变]", "[学霸]+[竞赛]+[打脸]", "[都市]+[商战]+[逆袭]"],
    }

    # 这一版以前是纯模板：书名一律是 f"{genre}之开局觉醒超级系统" 这类拼接，
    # 什么题材都长一个样，也完全不看平台。现在交给模型；失败时返回空列表，
    # 由界面显示失败原因，不再拿模板冒充结果。

    titles = None
    ai_error = None
    try:
        from src.core.model_manager import ModelManager
        mm = ModelManager(enable_router=False)
        prompt = f"""你是{platform_name}的网文主编，非常熟悉当下读者的取名口味。请针对「{genre}」题材给出 5 个书名。

要求：
1. 每个书名要能看出题材和卖点，符合{platform_name}的榜单风格
2. 每个书名给出 1-10 分、一个风格类型（如 系统流/逆袭流/复仇流）、一句话套路拆解
3. 只输出 JSON，不要解释：
{{"titles":[{{"name":"书名","score":8,"type":"逆袭流","formula":"[废柴]+[金手指]+[打脸]"}}]}}
"""
        result = await asyncio.wait_for(mm.call_model(mm.default_model, prompt, max_tokens=700), timeout=75)
        if result.get('success') and result.get('response'):
            raw = result['response'].strip()
            m = re.search(r'\{.*\}', raw, re.S)
            if m:
                data = json.loads(m.group(0))
                if isinstance(data.get('titles'), list) and data['titles']:
                    titles = data['titles']
            if not titles:
                ai_error = '模型返回的内容无法解析为书名 JSON'
        else:
            ai_error = result.get('error') or '模型返回空内容'
    except asyncio.TimeoutError:
        # 超时预算已按工具不同放到 75–85 秒，写死「40 秒」会与真实行为不符
        ai_error = '模型超时未返回（大概率触发限流），请稍后重试'
    except Exception as e:
        ai_error = f'AI 调用异常：{e}'

    return {
        'genre': genre,
        'platform': req.platform,
        'formulas': formulas.get(genre, formulas['玄幻']),
        'titles': titles or [],
        'is_ai': titles is not None,
        'ai_error': ai_error,
    }

# F02 - 大纲自动拆章 API
class OutlineSplitReq(BaseModel):
    outline: str = ''
    rhythm: str = 'three-chapter'  # three-chapter: 三章一小爽, big-chapter: 十章一大爽, slow-fast: 前慢后快

@router.post('/outline-split')
async def outline_split(req: OutlineSplitReq, user: dict = Depends(require_auth)):
    outline = (req.outline or '').strip()
    if not outline:
        return {'error': '请先填写卷级大纲，拆章需要依据大纲内容'}
    rhythm = req.rhythm
    
    # 根据节奏模式生成不同的章节结构
    rhythm_config = {
        'three-chapter': {'name': '三章一小爽', 'chapters': 30, 'nodes_per_chapter': 2},
        'big-chapter': {'name': '十章一大爽', 'chapters': 40, 'nodes_per_chapter': 3},
        'slow-fast': {'name': '前慢后快', 'chapters': 35, 'nodes_per_chapter': 2},
    }
    config = rhythm_config.get(rhythm, rhythm_config['three-chapter'])
    
    # 以前这里是纯模板：章节标题按 i%4 循环、节点按 i%3/5/10 拼，
    # 大纲填什么都只被原样回显，拆出来的 30 章长得一模一样。
    chapters = None
    ai_error = None
    try:
        from src.core.model_manager import ModelManager
        mm = ModelManager(enable_router=False)
        prompt = f"""你是资深网文编辑。请把下面这份卷级大纲拆成章节。

大纲：
{outline}

节奏：{config['name']}，本卷规划约 {config['chapters']} 章。

要求：
1. 这次只拆出前 10 章（后续可以再拆），不要一次把整卷列完 —— 一次列 {config['chapters']} 章会让模型输出截断
2. 每章一个贴合的标题，2 个关键节点（爽点/伏笔/冲突），内容必须来自大纲，不要套用通用模板句
3. 只输出 JSON，不要解释：
{{"chapters":[{{"number":1,"title":"章节标题","nodes":["节点1","节点2"]}}]}}
"""
        # 实测：同一份拆章 prompt，glm-5.3 / nemotron / sensenova 在 45 秒内全部无返回；
        # deepseek-v4-flash 28 秒返回 10 章且内容贴大纲，所以拆章固定优先用它。
        preferred = 'deepseek-v4-flash' if 'deepseek-v4-flash' in mm.credentials else mm.default_model
        result = await asyncio.wait_for(
            mm.call_model(preferred, prompt, max_tokens=1200, single_timeout=40), timeout=75
        )
        if result.get('success') and result.get('response'):
            raw = result['response'].strip()
            m = re.search(r'\{.*\}', raw, re.S)
            if m:
                data = json.loads(m.group(0))
                if isinstance(data.get('chapters'), list) and data['chapters']:
                    chapters = data['chapters']
            if not chapters:
                ai_error = '模型返回的内容无法解析为章节 JSON'
        else:
            ai_error = result.get('error') or '模型返回空内容'
    except asyncio.TimeoutError:
        ai_error = '模型 50 秒未返回（大概率触发限流），请稍后重试'
    except Exception as e:
        ai_error = f'AI 调用异常：{e}'

    if not chapters:
        # 不再回退 30 章通用模板：那套标题对任何大纲都一样，
        # 作者看到「第1章 开篇引入」会误以为是按自己大纲拆出来的结果。
        chapters = []
    
    return {
        'outline': outline,
        'rhythm': config['name'],
        'total_chapters': len(chapters),
        'chapters': chapters,
        'is_ai': ai_error is None,
        'ai_error': ai_error,
    }

# F03 - 角色人设一致性检查 API
class CharacterCheckReq(BaseModel):
    volume: int
    chapter: int
    character_name: str = '主角'

@router.post('/projects/{project_id}/character-check')
async def character_check(project_id: str, req: CharacterCheckReq, user: dict = Depends(require_auth)):
    pdir = os.path.join(project_manager.projects_root, project_id)
    cf = os.path.join(pdir, '章节', f'卷{req.volume}', f'第{req.chapter:03d}章.md')
    if not os.path.exists(cf):
        raise HTTPException(404, 'Chapter not found')
    with open(cf, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 模拟人设检查（关键词匹配）
    issues = []
    
    # 检查 OOC 关键词
    ooc_patterns = [
        {'type': '性格崩坏', 'words': ['圣母', '心软', '犹豫', '善良'], 'desc': '主角性格突然变软，不符合之前的设定'},
        {'type': '能力崩坏', 'words': ['突然变强', '莫名其妙', '开挂'], 'desc': '主角能力突然提升，没有铺垫'},
        {'type': '智商下线', 'words': ['居然信了', '上当了', '被忽悠'], 'desc': '主角智商突然下降，做出不合理决策'},
    ]
    
    for pattern in ooc_patterns:
        for w in pattern['words']:
            if w in content:
                # 找到位置
                pos = content.index(w)
                # 获取上下文
                start = max(0, pos - 20)
                end = min(len(content), pos + 20)
                context = content[start:end].replace('\n', ' ')
                issues.append({
                    'type': pattern['type'],
                    'word': w,
                    'context': context,
                    'desc': pattern['desc'],
                })
    
    # 检查人物称呼一致性
    # 原先这里写死「林默/陈凡/苏宇」——模板书的主角名，对本书一次都不会命中，
    # 这项"称呼混乱"检查等于空转。改为读本书 names.json + 用户填写的角色名。
    known_names = []
    names_path = os.path.join(pdir, 'names.json')
    if os.path.exists(names_path):
        try:
            with open(names_path, 'r', encoding='utf-8') as f:
                _nm = json.load(f)
            known_names = [v for v in _nm.values() if isinstance(v, str) and v.strip()]
        except Exception:
            known_names = []
    target = (req.character_name or '').strip()
    if target and target not in known_names:
        known_names.append(target)

    if target and target != '主角' and target not in content:
        issues.append({
            'type': '角色缺席',
            'word': target,
            'context': '本章正文未出现该角色名',
            'desc': f'你检查的是「{target}」，但本章正文里没有出现这个名字，无法判断人设是否一致',
        })
    
    # 先尝试调用 AI 模型生成改进建议
    ai_suggestion = None
    ai_error = None
    try:
        from src.core.model_manager import ModelManager
        mm = ModelManager(enable_router=False)
        prompt = f"""你是一位资深网文编辑。请检查下面这一章的角色人设一致性，并给出改进建议。

章节内容摘要：
{content[:1000]}

检查角色：{req.character_name}

发现的问题：
{issues}

请输出：
1. 一段简短的评价（50字以内）：人设有没有 OOC（崩坏）？
2. 一条最关键的改进建议

直接输出文字，不要 JSON 或其他格式。"""
        
        result = await asyncio.wait_for(mm.call_model(mm.default_model, prompt, max_tokens=200), timeout=75)
        if result.get('success') and result.get('response'):
            ai_suggestion = result['response'].strip()
        else:
            ai_error = result.get('error') or '模型返回空内容'
    except asyncio.TimeoutError:
        # TimeoutError 的 str() 是空的，直接拼到消息里会变成"AI 调用异常："孤零零一句
        # 超时预算已按工具不同放到 75–85 秒，写死「40 秒」会与真实行为不符
        ai_error = '模型超时未返回（大概率触发限流），请稍后重试'
    except Exception as e:
        ai_error = f'AI 调用异常：{e}'
    
    return {
        'character': req.character_name,
        'total_issues': len(issues),
        'issues': issues,
        'ai_suggestion': ai_suggestion,
        'is_ai': ai_suggestion is not None,
        'ai_error': ai_error,
    }

# F04 - 断章点智能推荐 API
class CliffReq(BaseModel):
    volume: int
    chapter: int

@router.post('/projects/{project_id}/cliff-recommend')
async def cliff_recommend(project_id: str, req: CliffReq, user: dict = Depends(require_auth)):
    pdir = os.path.join(project_manager.projects_root, project_id)
    cf = os.path.join(pdir, '章节', f'卷{req.volume}', f'第{req.chapter:03d}章.md')
    if not os.path.exists(cf):
        raise HTTPException(404, 'Chapter not found')
    with open(cf, 'r', encoding='utf-8') as f:
        content = f.read()

    # 与全站唯一口径一致（src/utils/word_stats.py）：有效字数，且不含首部标题行
    from src.utils.word_stats import strip_chapter_title_line
    from src.utils.output_cleaner import count_effective_chars
    body = strip_chapter_title_line(content)
    total = count_effective_chars(body)
    # 按段落拆分
    paragraphs = [p.strip() for p in body.split('\n') if p.strip()]
    n = len(paragraphs)

    # 识别断章点候选：
    # 1. 冲突最高点：包含「突然/突然/就在这时/没想到/竟然/居然」等冲突词的段落
    # 2. 悬念点：包含「？/到底/究竟/怎么会/为什么/是谁」等疑问的段落
    # 3. 情绪最高点：包含感叹号、激烈情绪词的段落
    conflict_words = ['突然', '就在这时', '没想到', '竟然', '居然', '猛地', '赫然']
    suspense_words = ['？', '?', '到底', '究竟', '怎么会', '为什么', '是谁', '究竟']
    emotion_words = ['！', '!', '怒吼', '咆哮', '崩溃', '绝望', '狂喜', '愤怒']

    candidates = []
    for i, p in enumerate(paragraphs):
        pos = int(i / max(n, 1) * total)  # 估算位置
        # 只考虑后 60% 的段落（前半段不适合断章）
        if i < n * 0.4:
            continue
        score = 0
        types = []
        if any(w in p for w in conflict_words):
            score += 3
            types.append('冲突')
        if any(w in p for w in suspense_words):
            score += 3
            types.append('悬念')
        if any(w in p for w in emotion_words):
            score += 2
            types.append('情绪')
        if score > 0:
            candidates.append({
                'paragraph_index': i,
                'position': pos,
                'types': types,
                'score': score,
                'preview': p[:80] + ('...' if len(p) > 80 else ''),
            })

    # 按分数排序，取 top 3
    candidates.sort(key=lambda x: x['score'], reverse=True)
    top3 = candidates[:3]

    # 当前断章位置（章节末尾）的追读率预测
    ending = content[-300:] if len(content) > 300 else content
    ending_score = 0
    if any(w in ending for w in conflict_words):
        ending_score += 1
    if any(w in ending for w in suspense_words):
        ending_score += 2
    if any(w in ending for w in emotion_words):
        ending_score += 1
    if ending_score >= 3:
        current_retention = '高'
    elif ending_score >= 1:
        current_retention = '中'
    else:
        current_retention = '低'

    return {
        'total_chars': total,
        'total_paragraphs': n,
        'current_ending_position': total,
        'current_retention_prediction': current_retention,
        'recommendations': top3,
    }

# F05 - 章节字数自适应推荐 API
# 与 platform-check 共用同一份口径，不再各自维护一套数字
PLATFORM_WORD_RULES = PLATFORM_WORD_LIMITS

@router.get('/word-rules')
async def get_word_rules(user: dict = Depends(require_auth)):
    return {'platforms': PLATFORM_WORD_RULES}

@router.post('/projects/{project_id}/word-check')
async def word_check(project_id: str, req: CliffReq, platform: str = 'qidian', user: dict = Depends(require_auth)):
    pdir = os.path.join(project_manager.projects_root, project_id)
    cf = os.path.join(pdir, '章节', f'卷{req.volume}', f'第{req.chapter:03d}章.md')
    if not os.path.exists(cf):
        raise HTTPException(404, 'Chapter not found')
    with open(cf, 'r', encoding='utf-8') as f:
        content = f.read()

    from src.utils.output_cleaner import count_effective_chars
    from src.utils.word_stats import strip_chapter_title_line
    raw_chars = len(content)
    body = strip_chapter_title_line(content)
    total = count_effective_chars(body)   # 有效字数：汉字 + 中文标点 + 英文/数字 token，不含首部标题行
    rule = PLATFORM_WORD_RULES.get(platform)
    if rule is None:
        raise HTTPException(400, f"未知平台 {platform}，可选: {', '.join(PLATFORM_WORD_RULES)}")

    # 状态判断
    if total < rule['min']:
        status = '不足'
        suggestion = f'还差 {rule["min"] - total} 字到达最低要求，建议再写一个小情节'
    elif total > rule['max']:
        status = '超标'
        suggestion = f'已超出 {total - rule["max"]} 字，建议拆分成两章或精简冗余描写'
    elif abs(total - rule['best']) <= 300:
        status = '最佳'
        suggestion = f'字数在最佳区间（{rule["best"]}±300），可以在此结束'
    else:
        status = '适中'
        suggestion = f'字数在合理范围，建议在 {rule["best"]} 字附近找一个断章点结束'

    # 最佳结束位置提醒（按段落定位）
    paragraphs = [p.strip() for p in body.split('\n') if p.strip()]
    best_end_chars = rule['best']
    # 找最接近最佳字数的段落末尾
    cumulative = 0
    best_para_idx = len(paragraphs) - 1
    for i, p in enumerate(paragraphs):
        cumulative += count_effective_chars(p) + 1
        if cumulative >= best_end_chars:
            best_para_idx = i
            break

    return {
        'platform': rule['name'],
        'platform_id': platform,
        'current_words': total,
        'raw_chars': raw_chars,
        'effective_chars': total,
        'min_words': rule['min'],
        'max_words': rule['max'],
        'best_words': rule['best'],
        'status': status,
        'suggestion': suggestion,
        'best_end_paragraph': best_para_idx + 1,
    }

# F06 - 重复用词检测 API
@router.post('/projects/{project_id}/repeat-check')
async def repeat_check(project_id: str, req: CliffReq, user: dict = Depends(require_auth)):
    pdir = os.path.join(project_manager.projects_root, project_id)
    cf = os.path.join(pdir, '章节', f'卷{req.volume}', f'第{req.chapter:03d}章.md')
    if not os.path.exists(cf):
        raise HTTPException(404, 'Chapter not found')
    with open(cf, 'r', encoding='utf-8') as f:
        content = f.read()

    # 常见高频词/口头禅（网文常见）
    common_words = [
        '突然', '忽然', '竟然', '居然', '果然', '显然', '当然',
        '缓缓', '慢慢', '静静', '默默',
        '冷哼', '冷笑', '大笑', '苦笑', '狞笑',
        '眼眸', '瞳孔', '嘴角', '眉头', '脸庞',
        '身形', '身影', '气息', '气势', '威压',
    ]
    word_counts = []
    for w in common_words:
        c = content.count(w)
        if c >= 2:
            word_counts.append({'word': w, 'count': c})
    word_counts.sort(key=lambda x: x['count'], reverse=True)

    # 高频句式检测
    patterns = [
        {'pattern': '...地说', 'count': content.count('地说')},
        {'pattern': '...的声音', 'count': content.count('的声音')},
        {'pattern': '...的目光', 'count': content.count('的目光')},
        {'pattern': '...般的', 'count': content.count('般的')},
    ]
    pattern_counts = [p for p in patterns if p['count'] >= 3]
    pattern_counts.sort(key=lambda x: x['count'], reverse=True)

    # 替换建议
    suggestions = []
    for wc in word_counts[:5]:
        suggestions.append({
            'word': wc['word'],
            'count': wc['count'],
            'suggestion': f'建议替换：{wc["word"]} → 可换用其他表达方式，如"{wc["word"]}了一下"→简化为动作描写',
        })
    
    # 先尝试调用 AI 模型生成改进建议
    ai_suggestion = None
    ai_error = None
    try:
        from src.core.model_manager import ModelManager
        mm = ModelManager(enable_router=False)
        prompt = f"""你是一位资深网文编辑。请检查下面这一章的重复词/口头禅问题，并给出改进建议。

高频词列表：
{word_counts[:10]}

高频句式：
{pattern_counts}

请输出：
1. 一段简短的评价（50字以内）：重复词问题严重吗？
2. 一条最关键的改进建议

直接输出文字，不要 JSON 或其他格式。"""
        
        result = await asyncio.wait_for(mm.call_model(mm.default_model, prompt, max_tokens=200), timeout=75)
        if result.get('success') and result.get('response'):
            ai_suggestion = result['response'].strip()
        else:
            ai_error = result.get('error') or '模型返回空内容'
    except asyncio.TimeoutError:
        # TimeoutError 的 str() 是空的，直接拼到消息里会变成"AI 调用异常："孤零零一句
        # 超时预算已按工具不同放到 75–85 秒，写死「40 秒」会与真实行为不符
        ai_error = '模型超时未返回（大概率触发限流），请稍后重试'
    except Exception as e:
        ai_error = f'AI 调用异常：{e}'
    
    return {
        'total_chars': len(content),
        'high_freq_words': word_counts[:10],
        'high_freq_patterns': pattern_counts,
        'suggestions': suggestions,
        'ai_suggestion': ai_suggestion,
        'is_ai': ai_suggestion is not None,
        'ai_error': ai_error,
    }

# F07 - 读者代入感检测 API
@router.post('/projects/{project_id}/immersive-check')
async def immersive_check(project_id: str, req: CliffReq, user: dict = Depends(require_auth)):
    pdir = os.path.join(project_manager.projects_root, project_id)
    cf = os.path.join(pdir, '章节', f'卷{req.volume}', f'第{req.chapter:03d}章.md')
    if not os.path.exists(cf):
        raise HTTPException(404, 'Chapter not found')
    with open(cf, 'r', encoding='utf-8') as f:
        content = f.read()

    issues = []

    # 装逼检测：过度炫耀、打脸情节
    zhuangbi_words = ['装逼', '打脸', '看不起', '瞧不起', '震惊', '惊呆了', '不敢相信', '跪舔']
    zb_count = sum(content.count(w) for w in zhuangbi_words)
    if zb_count >= 3:
        issues.append({
            'type': '装逼过多',
            'level': 'warn',
            'count': zb_count,
            'desc': '本章装逼打脸情节过多，读者可能审美疲劳，建议减少炫耀式描写',
        })

    # 圣母检测：对敌人过于仁慈
    shengmu_words = ['心软', '不忍', '放过', '饶了', '算了', '毕竟', '可怜']
    sm_count = sum(content.count(w) for w in shengmu_words)
    if sm_count >= 2:
        issues.append({
            'type': '圣母行为',
            'level': 'warn',
            'count': sm_count,
            'desc': '主角对敌人过于仁慈，读者可能吐槽"圣母心"，建议立场更坚定',
        })

    # 降智检测：不合理的愚蠢决策
    jiangzhi_words = ['居然信了', '上当了', '被骗了', '大意了', '疏忽了', '没想到会这样']
    jz_count = sum(content.count(w) for w in jiangzhi_words)
    if jz_count >= 2:
        issues.append({
            'type': '智商下线',
            'level': 'warn',
            'count': jz_count,
            'desc': '主角做出不合理的愚蠢决策，读者可能吐槽"降智"，建议增加铺垫',
        })

    # 整体评分
    # 这个分数只反映「有没有踩到装逼/圣母/降智三组词」，不做任何语义判断。
    # 100 分只代表这三组词一个都没命中，不代表代入感优秀，所以等级不再写「优秀」。
    score = 100 - len(issues) * 15
    if not issues:
        level = '未检出风险项'
    elif score >= 60:
        level = '有风险项'
    else:
        level = '风险较高'
    basis = ('只做三组关键词的字面命中统计：装逼 ' + str(len(zhuangbi_words)) + ' 词、圣母 '
             + str(len(shengmu_words)) + ' 词、降智 ' + str(len(jiangzhi_words)) + ' 词。'
             '满分只说明没有这些词，不等于读者代入感好。')
    
    # 先尝试调用 AI 模型生成改进建议
    ai_suggestion = None
    ai_error = None
    try:
        from src.core.model_manager import ModelManager
        mm = ModelManager(enable_router=False)
        prompt = f"""你是一位资深网文编辑。请评估下面这一章的读者代入感，并给出改进建议。

章节内容摘要：
{content[:1000]}

当前代入感评分：{score}/100（{level}）

发现的问题：
{issues}

请输出：
1. 一段简短的评价（50字以内）：读者代入感如何？会出戏吗？
2. 一条最关键的改进建议

直接输出文字，不要 JSON 或其他格式。"""
        
        result = await asyncio.wait_for(mm.call_model(mm.default_model, prompt, max_tokens=200), timeout=75)
        if result.get('success') and result.get('response'):
            ai_suggestion = result['response'].strip()
        else:
            ai_error = result.get('error') or '模型返回空内容'
    except asyncio.TimeoutError:
        # TimeoutError 的 str() 是空的，直接拼到消息里会变成"AI 调用异常："孤零零一句
        # 超时预算已按工具不同放到 75–85 秒，写死「40 秒」会与真实行为不符
        ai_error = '模型超时未返回（大概率触发限流），请稍后重试'
    except Exception as e:
        ai_error = f'AI 调用异常：{e}'
    
    return {
        'immersive_score': score,
        'level': level,
        'basis': basis,
        'issues': issues,
        'ai_suggestion': ai_suggestion,
        'is_ai': ai_suggestion is not None,
        'ai_error': ai_error,
    }

# F08 - 多视角改写 API
class RewriteReq(BaseModel):
    text: str = ''
    mode: str = 'hot'  # hot: 更燃, sad: 更虐, cool: 更爽

# 模板降级方案（AI 不可用时使用）
REWRITE_TEMPLATES = {
    'hot': {
        'mode': '更燃',
        'icon': '🔥',
        'result': '他猛地站在山巅，衣袍猎猎作响！眼前是万里河山，胸中是万丈豪情！"今日我在此立誓——定要让这天地，都记住我的名字！"双拳紧握，眼中是燃烧的战意！',
    },
    'sad': {
        'mode': '更虐',
        'icon': '💔',
        'result': '他孤独地站在山顶，山风凛冽，吹起他凌乱的发丝。远方云雾缭绕，像极了她离去时的背影。"你说过会等我回来的……可如今，只剩我一个人了。"一滴泪无声滑落，被山风吹散。',
    },
    'cool': {
        'mode': '更爽',
        'icon': '✨',
        'result': '他轻蔑地扫了一眼脚下的群山，嘴角勾起一抹不屑的弧度。"就这点本事？"随手一挥，一道恐怖的气浪席卷而出，整座山峰轰然震动！"弱者，连让我认真的资格都没有。"',
    },
}

@router.post('/rewrite')
async def rewrite(req: RewriteReq, user: dict = Depends(require_auth)):
    text = req.text or '他站在山顶，看着远方的风景，心中充满了决心。'
    mode = req.mode

    # 先尝试调用 AI 模型
    ai_rewritten = None
    ai_error = None
    try:
        from src.core.model_manager import ModelManager
        # 创建一个临时的 model manager 实例
        mm = ModelManager(enable_router=False)
        prompt = f"""请把下面这段文字改写成网文风格的【{REWRITE_TEMPLATES.get(mode, REWRITE_TEMPLATES['hot'])['mode']}】版本：

原文：{text}

要求：
1. 保持原意，但更有网文的感觉
2. 更有画面感和情绪张力
3. 不要超过 100 字
4. 直接输出改写后的文字，不要解释"""
        
        result = await asyncio.wait_for(mm.call_model(mm.default_model, prompt, max_tokens=200), timeout=75)
        if result.get('success') and result.get('response'):
            ai_rewritten = result['response'].strip()
        else:
            ai_error = result.get('error') or '模型返回空内容'
    except asyncio.TimeoutError:
        # 超时的 str() 是空串，不写死文案界面上就只剩一句"AI 调用异常"
        # 超时预算已按工具不同放到 75–85 秒，写死「40 秒」会与真实行为不符
        ai_error = '模型超时未返回（大概率触发限流），请稍后重试'
    except Exception as e:
        ai_error = f'AI 调用异常：{e}' if str(e) else 'AI 调用异常'

    # AI 成功就用它的结果；失败不再拿 REWRITE_TEMPLATES 冒充改写结果
    # （那套模板句和用户输入的原文毫无关系，只是"看起来像改写过"）。
    tpl = REWRITE_TEMPLATES.get(mode, REWRITE_TEMPLATES['hot'])
    return {
        'original': text,
        'mode': tpl['mode'],
        'icon': tpl.get('icon', ''),
        'rewritten': ai_rewritten or '',
        'is_ai': ai_rewritten is not None,
        'ai_error': ai_error,
    }

# 中文里「X母亲」和「X的母亲」指同一人，但字面匹配只认其中一种。
# 角色表登记的是「苏雨柔母亲」，正文第 20 章写的是「苏雨柔的母亲」，
# 结果这个角色被算成「从未出场」，工作台提示「太久没出场：苏雨柔母亲」，误导作者。
_REL_SUFFIXES = ('母亲', '父亲', '祖母', '祖父', '叔父', '婶母', '兄长', '姐姐', '妹妹', '哥哥', '弟弟', '师父', '师娘')


def _character_name_variants(name: str) -> set:
    variants = {name}
    for suf in _REL_SUFFIXES:
        if name.endswith(suf) and len(name) > len(suf):
            variants.add(f"{name[:-len(suf)]}的{suf}")
    return variants


# N02 - 全书健康度仪表盘 API
@router.get('/projects/{project_id}/health-dashboard')
async def health_dashboard(project_id: str, user: dict = Depends(require_auth)):
    pdir = os.path.join(project_manager.projects_root, project_id)
    from src.utils.output_cleaner import count_effective_chars
    from src.utils.word_stats import strip_chapter_title_line
    
    # 1. 遍历所有章节，统计基本数据
    total_chapters = 0
    total_words = 0
    chapter_list = []
    foreshadow_list = []
    character_counts = {}
    
    # 角色候选来自 TruthManager 角色表（权威源），不再用硬编码示例名
    try:
        from src.api.deps import get_truth_manager
        truth = get_truth_manager(project_id)
        truth_chars = dict(getattr(truth.world_state, "characters", {}) or {})
        current_chapter_no = int(getattr(truth.world_state, "current_chapter", 0) or 0)
    except Exception:
        truth_chars = {}
        current_chapter_no = 0
    common_chars = list(truth_chars.keys())
    title_chars = [
        n for n, v in truth_chars.items()
        if isinstance(v, dict) and (v.get("kind") or "").strip() == "职务"
    ]
    
    chapters_dir = os.path.join(pdir, '章节')
    if os.path.exists(chapters_dir):
        for volume_dir in os.listdir(chapters_dir):
            vpath = os.path.join(chapters_dir, volume_dir)
            if not os.path.isdir(vpath):
                continue
            for fname in os.listdir(vpath):
                if not fname.endswith('.md'):
                    continue
                fpath = os.path.join(vpath, fname)
                try:
                    with open(fpath, 'r', encoding='utf-8') as f:
                        content = f.read()
                    words = count_effective_chars(strip_chapter_title_line(content))
                    total_chapters += 1
                    total_words += words
                    chapter_list.append({'file': fname, 'words': words})
                    
                    # 统计角色出现次数（含「X母亲 / X的母亲」这类变体写法）
                    for char in common_chars:
                        count = 0
                        for variant in _character_name_variants(char):
                            count += content.count(variant)
                        if count > 0:
                            character_counts[char] = character_counts.get(char, 0) + count
                    
                    # 简单伏笔检测（包含"伏笔"、"悬念"、"暗示"等关键词）
                    foreshadow_words = ['伏笔', '悬念', '暗示', '埋下', '铺垫', '秘密', '真相']
                    for fw in foreshadow_words:
                        if fw in content:
                            foreshadow_list.append({'file': fname, 'type': fw})
                            break
                except Exception:
                    continue
    
    # 2. 计算健康度指标
    # 伏笔：以 ForeshadowingTracker 为准（与 /foreshadowing 同源）
    fs_items = []
    try:
        from src.api.routers.foreshadowing import _get_tracker
        _tr = _get_tracker(project_id)
        _tr._load()
        fs_items = list(getattr(_tr, "items", []) or [])
    except Exception:
        fs_items = []

    total_foreshadow = len(fs_items)
    resolved_foreshadow = len([i for i in fs_items if getattr(i, "status", "") == "payoff"])

    def _fs_chapter(item):
        digits = re.sub(r"\D", "", str(getattr(item, "planted_chapter", "") or ""))
        return int(digits) if digits else 0

    # 逾期口径：仍为 planted 且距埋设章 >= 10 章未回收
    overdue_foreshadow = len([
        i for i in fs_items
        if getattr(i, "status", "") == "planted" and current_chapter_no - _fs_chapter(i) >= 10
    ])

    # 角色活跃度：名字来自角色表，活跃度按正文实际出现次数
    active_chars = sorted(character_counts.items(), key=lambda x: x[1], reverse=True)
    active_names = [c for c, _n in active_chars]
    inactive_chars = [c for c in common_chars if c not in character_counts]

    # 存稿数（字数 > 1000 的章节）
    draft_count = sum(1 for c in chapter_list if c['words'] > 1000)
    buffer_days = draft_count // 2  # 按日更 2 章算

    # 健康度评分：以前基础分写死 85，任何一本书、只要没踩到两个扣分条件就永远显示 85「优秀」，
    # 分数没有任何区分度。现在从 100 起按可核实的指标扣分，并把扣分项一起返回，
    # 作者能看到分数是怎么算出来的，不是一个不知从哪冒出来的数字。
    health_deductions = []
    health_score = 100
    if total_chapters == 0:
        health_score -= 30
        health_deductions.append('还没有章节，扣 30 分')
    else:
        overdue_rate = (overdue_foreshadow / total_foreshadow) if total_foreshadow else 0
        cut = 0
        if total_foreshadow >= 3 and overdue_rate >= 0.4:
            cut = 15
        elif total_foreshadow >= 3 and overdue_rate >= 0.2:
            cut = 8
        if cut:
            health_score -= cut
            health_deductions.append(f'伏笔逾期 {overdue_foreshadow}/{total_foreshadow}（{overdue_rate:.0%}），扣 {cut} 分')
        if len(inactive_chars) > 3:
            health_score -= 5
            health_deductions.append(f'{len(inactive_chars)} 个登记角色从未在正文出现，扣 5 分')
        if buffer_days < 3:
            health_score -= 10
            health_deductions.append(f'存稿 {buffer_days} 天（按日更 2 章算），低于 3 天，扣 10 分')

    return {
        'overview': {
            'total_chapters': total_chapters,
            'total_words': total_words,
            'health_score': health_score,
            'health_deductions': health_deductions,
            'level': '优秀' if health_score >= 80 else '一般' if health_score >= 60 else '较差',
        },
        'foreshadow': {
            'total': total_foreshadow,
            'resolved': resolved_foreshadow,
            'overdue': overdue_foreshadow,
            'status': '健康' if total_foreshadow == 0 or overdue_foreshadow < total_foreshadow * 0.4 else '需要关注',
        },
        'characters': {
            'active': active_names,      # 正文有出场的角色（完整列表，前端取 length）
            'inactive': inactive_chars,  # 角色表内但正文 0 出场
            'roles': title_chars,        # 职务泛称（掌教/长老），不计入具体角色数
        },
        'update': {
            'draft_count': draft_count,
            'buffer_days': buffer_days,
            'daily_goal': 4000,
        },
    }

# N05 - 章节连贯性检查 API
class ContinuityReq(BaseModel):
    volume: int
    chapter: int

@router.post('/projects/{project_id}/continuity-check')
async def continuity_check(project_id: str, req: ContinuityReq, user: dict = Depends(require_auth)):
    pdir = os.path.join(project_manager.projects_root, project_id)
    
    # 读取当前章节
    cf = os.path.join(pdir, '章节', f'卷{req.volume}', f'第{req.chapter:03d}章.md')
    if not os.path.exists(cf):
        raise HTTPException(404, 'Chapter not found')
    with open(cf, 'r', encoding='utf-8') as f:
        current_content = f.read()
    
    # 读取上一章
    prev_chapter = req.chapter - 1
    if prev_chapter <= 0:
        return {'issues': [], 'message': '这是第一章，没有上一章可以对比'}
    
    prev_cf = os.path.join(pdir, '章节', f'卷{req.volume}', f'第{prev_chapter:03d}章.md')
    if not os.path.exists(prev_cf):
        return {'issues': [], 'message': '上一章文件不存在'}
    
    with open(prev_cf, 'r', encoding='utf-8') as f:
        prev_content = f.read()
    
    issues = []
    
    # 1. 时间线检查
    # 上一章结尾的时间提示词
    prev_time_words = ['三天后', '两天后', '一天后', '一周后', '一个月后', '第二天', '当晚', '半夜']
    current_time_words = ['三天后', '两天后', '一天后', '一周后', '一个月后', '第二天', '当晚', '半夜']
    
    prev_time = None
    for tw in prev_time_words:
        if tw in prev_content[-200:]:  # 看上一章结尾200字
            prev_time = tw
            break
    
    current_time = None
    for tw in current_time_words:
        if tw in current_content[:200]:  # 看这一章开头200字
            current_time = tw
            break
    
    if prev_time and current_time:
        # 简单判断：如果上一章说"三天后"，这一章开头又说"一个月后"，可能有问题
        time_map = {'一天后': 1, '两天后': 2, '三天后': 3, '一周后': 7, '一个月后': 30}
        prev_days = time_map.get(prev_time, 0)
        current_days = time_map.get(current_time, 0)
        if current_days < prev_days:
            issues.append({
                'type': '时间线矛盾',
                'severity': 'warn',
                'desc': f'上一章结尾提到"{prev_time}"，但本章开头又提到"{current_time}"，时间似乎倒流了',
            })
    
    # 2. 主角状态检查（简化版）
    # 上一章结尾提到受伤/生病
    injury_words = ['受伤', '重伤', '生病', '晕倒', '昏迷', '吐血']
    prev_injury = any(w in prev_content[-300:] for w in injury_words)
    current_healthy = any(w in current_content[:300] for w in ['活蹦乱跳', '生龙活虎', '精神抖擞', '没事人一样'])
    
    if prev_injury and current_healthy:
        issues.append({
            'type': '状态矛盾',
            'severity': 'warn',
            'desc': '上一章结尾主角似乎受伤/生病了，但本章开头就活蹦乱跳了，恢复速度是不是太快了？',
        })
    
    # 3. 地点一致性检查（简化版）
    # 上一章结尾提到的地点
    place_words = ['在', '位于', '回到', '来到', '抵达']
    # 简单检测：上一章结尾和本章开头有没有明显的地点跳跃
    # 这个比较复杂，先跳过
    
    # 4. 人物出场检查
    # 上一章结尾主要角色，本章开头是否还在
    # 原先写死「林默/陈凡/苏宇」——模板书的人名，对本书永远不会命中，这项检查等于空转。
    main_chars = []
    _names_path = os.path.join(pdir, 'names.json')
    if os.path.exists(_names_path):
        try:
            with open(_names_path, 'r', encoding='utf-8') as f:
                _nm = json.load(f)
            main_chars = [v for v in _nm.values() if isinstance(v, str) and v.strip()]
        except Exception:
            main_chars = []
    prev_chars = [c for c in main_chars if c in prev_content[-200:]]
    current_chars = [c for c in main_chars if c in current_content[:200]]
    
    if prev_chars and not current_chars:
        issues.append({
            'type': '人物跳跃',
            'severity': 'info',
            'desc': f'上一章结尾主要角色 {prev_chars} 还在场，但本章开头没有提到他们，是视角切换了吗？',
        })
    
    # 先尝试调用 AI 模型生成连贯性分析
    ai_analysis = None
    ai_error = None
    try:
        from src.core.model_manager import ModelManager
        mm = ModelManager(enable_router=False)
        prompt = f"""你是一位资深网文编辑。请对比下面两章的内容，检查连贯性，并给出改进建议。

上一章结尾：
{prev_content[-300:]}

本章开头：
{current_content[:300]}

发现的问题：
{issues}

请输出：
1. 一段简短的评价（50字以内）：两章衔接自然吗？
2. 一条最关键的改进建议

直接输出文字，不要 JSON 或其他格式。"""
        
        # 40s 硬超时：这个接口要挂在界面上同步等待，不能让请求无限拖住
        result = await asyncio.wait_for(
            mm.call_model(mm.default_model, prompt, max_tokens=600), timeout=75
        )
        if result.get('success') and result.get('response'):
            ai_analysis = result['response'].strip()
        else:
            # 单次失败（常见是 429 限流）再换一个有凭证的模型试一次，
            # 不能让作者看到"未返回"却不知道是限流。总耗时由下面的 wait_for 兜住。
            alt = next(
                (m for m in ('glm-5.2', 'nvidia/nemotron-3.5-lightning-30b-a3b', 'deepseek-v4-flash')
                 if m in mm.credentials and m != mm.default_model),
                None,
            )
            first_err = result.get('error') or '模型未返回内容'
            if alt:
                retry = await asyncio.wait_for(mm.call_model(alt, prompt, max_tokens=600), timeout=30)
                if retry.get('success') and retry.get('response'):
                    ai_analysis = retry['response'].strip()
                    ai_error = None
                else:
                    ai_error = f'{mm.default_model} 失败（{first_err}）；换 {alt} 也失败（{retry.get("error") or "空响应"}）'
            else:
                ai_error = first_err
    except asyncio.TimeoutError:
        # 超时预算已按工具不同放到 75–85 秒，写死「40 秒」会与真实行为不符
        ai_error = '模型超时未返回（大概率触发限流），请稍后重试'
    except Exception as e:
        # 不再静默吞掉：把原因带回界面，作者才知道是模型没配上而不是"没问题"
        ai_error = f'AI 调用异常：{e}'
    
    return {
        'current_chapter': req.chapter,
        'prev_chapter': prev_chapter,
        'total_issues': len(issues),
        'issues': issues,
        'ai_analysis': ai_analysis,
        'ai_error': ai_error,
        'is_ai': ai_analysis is not None,
    }

# N04 - 角色关系图谱 API（从项目真实提取）
@router.get('/projects/{project_id}/character-relations')
async def character_relations(project_id: str, user: dict = Depends(require_auth)):
    pdir = os.path.join(project_manager.projects_root, project_id)
    
    # 遍历所有章节，提取角色名
    character_counts = {}
    chapters_dir = os.path.join(pdir, '章节')

    # 书名里的片段会被姓氏正则误抓（本项目「万古丹帝」就抓出了「万古丹」）
    namespace_words = set()
    try:
        with open(os.path.join(pdir, 'project.json'), 'r', encoding='utf-8') as pf:
            pname = (json.load(pf) or {}).get('name') or ''
        for i in range(len(pname)):
            for j in (i + 2, i + 3):
                if j <= len(pname):
                    namespace_words.add(pname[i:j])
    except Exception:
        pass
    
    # 常见角色名模式：2-3个汉字，常见姓氏开头
    common_surnames = '林陈苏李王张刘黄赵周吴徐孙马朱胡郭何高林罗郑梁谢宋唐许韩冯邓曹彭曾肖田董潘袁蔡蒋余于杜叶程苏魏吕丁任沈姚卢姜崔钟谭陆汪范金石廖贾夏韦付方白邹孟熊秦邱江尹薛闫段雷侯龙史陶黎贺顾毛郝龚邵万钱严覃武戴莫孔向汤'
    
    if os.path.exists(chapters_dir):
        for volume_dir in os.listdir(chapters_dir):
            vpath = os.path.join(chapters_dir, volume_dir)
            if not os.path.isdir(vpath):
                continue
            for fname in os.listdir(vpath):
                if not fname.endswith('.md'):
                    continue
                fpath = os.path.join(vpath, fname)
                try:
                    with open(fpath, 'r', encoding='utf-8') as f:
                        content = f.read()
                    
                    # 简单提取：统计常见角色名出现次数
                    # 这里用一个简化的方法：找所有2-3个字的词，统计频率
                    # 实际应该用 NLP 分词，这里简化处理
                    import re
                    # 匹配常见人名模式：姓氏 + 1-2个字
                    name_pattern = re.compile(f'[{common_surnames}][\\u4e00-\\u9fa5]{{1,2}}')
                    matches = name_pattern.findall(content)
                    
                    # 过滤掉常见非人名词
                    stop_words = ['我们', '你们', '他们', '自己', '这个', '那个', '什么', '怎么',
                                  '可以', '一个', '没有', '知道', '觉得', '现在', '然后', '但是',
                                  '因为', '所以', '如果', '虽然', '不过', '而且', '或者', '还是']
                    
                    # 名字末字不能是虚词：否则「林渊的」「苏雨柔母」这类"姓氏+虚词/称谓"
                    # 会被当成角色，出现在关系图里（实测榜上就有「林渊的」65 次）
                    bad_suffix = set('的了着是在和与说看道过把被让给对从向往么们个只种些这那没有要会能得地又都还就才去来很最更')
                    for name in matches:
                        if len(name) < 2 or len(name) > 3:
                            continue
                        if name in stop_words:
                            continue
                        if name in namespace_words:
                            continue
                        if name[-1] in bad_suffix:
                            continue
                        character_counts[name] = character_counts.get(name, 0) + 1
                except Exception:
                    continue
    
    # 只保留出现至少 3 次的（注释早就这么写，但一直没实现），全都不足 3 次时退回前 3
    ranked = sorted(character_counts.items(), key=lambda x: x[1], reverse=True)
    top_characters = [(n, c) for n, c in ranked if c >= 3][:5] or ranked[:3]
    
    # 角色定位以本书 names.json 为准：原先按出现次数排序把第 0 名标成「主角」，
    # 结果女主戏份多时就被标成了主角（本书实测把苏雨柔标成主角，林渊成了重要角色）。
    _names_path = os.path.join(pdir, 'names.json')
    _role_map = {}
    if os.path.exists(_names_path):
        try:
            with open(_names_path, 'r', encoding='utf-8') as f:
                _nm = json.load(f)
            if _nm.get('protagonist'):
                _role_map[_nm['protagonist']] = '主角'
            if _nm.get('heroine'):
                _role_map[_nm['heroine']] = '女主角'
        except Exception:
            _role_map = {}

    characters = {}
    for i, (name, count) in enumerate(top_characters):
        role = _role_map.get(name) or ('重要角色' if i < 3 else '配角')
        characters[name] = {
            'role': role,
            'appearance_count': count,
            'description': f'在本项目中出现 {count} 次',
        }
    
    # 生成简单的关系列表（基于共现）
    relations = []
    char_names = list(characters.keys())
    for i in range(len(char_names)):
        for j in range(i + 1, len(char_names)):
            relations.append({
                'from': char_names[i],
                'to': char_names[j],
                'type': '相关',
                'description': f'在同一章节中多次共同出现',
            })
    
    return {
        'characters': characters,
        'relations': relations,
        'total_characters': len(characters),
    }

# N06 - 灵感箱 API（存到项目文件，跟着项目走）
IDEAS_FILE = 'ideas.json'

def _get_ideas_path(pdir: str) -> str:
    return os.path.join(pdir, IDEAS_FILE)

@router.get('/projects/{project_id}/ideas')
async def get_ideas(project_id: str, user: dict = Depends(require_auth)):
    pdir = os.path.join(project_manager.projects_root, project_id)
    ideas_path = _get_ideas_path(pdir)
    if not os.path.exists(ideas_path):
        return {'ideas': []}
    try:
        with open(ideas_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return {'ideas': data.get('ideas', [])}
    except Exception:
        return {'ideas': []}

class AddIdeaReq(BaseModel):
    content: str

@router.post('/projects/{project_id}/ideas')
async def add_idea(project_id: str, req: AddIdeaReq, user: dict = Depends(require_auth)):
    pdir = os.path.join(project_manager.projects_root, project_id)
    ideas_path = _get_ideas_path(pdir)
    
    # 读取现有灵感
    ideas = []
    if os.path.exists(ideas_path):
        try:
            with open(ideas_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                ideas = data.get('ideas', [])
        except Exception:
            ideas = []
    
    # 添加新灵感
    from datetime import datetime
    new_idea = {
        'id': len(ideas) + 1,
        'content': req.content,
        'created_at': datetime.now().isoformat(),
    }
    ideas.insert(0, new_idea)
    
    # 保存
    with open(ideas_path, 'w', encoding='utf-8') as f:
        json.dump({'ideas': ideas}, f, ensure_ascii=False, indent=2)
    
    return {'idea': new_idea, 'total': len(ideas)}

@router.delete('/projects/{project_id}/ideas/{idea_id}')
async def delete_idea(project_id: str, idea_id: int, user: dict = Depends(require_auth)):
    pdir = os.path.join(project_manager.projects_root, project_id)
    ideas_path = _get_ideas_path(pdir)
    
    if not os.path.exists(ideas_path):
        raise HTTPException(404, 'Ideas not found')
    
    try:
        with open(ideas_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        ideas = data.get('ideas', [])
        ideas = [i for i in ideas if i.get('id') != idea_id]
        data['ideas'] = ideas
        
        with open(ideas_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        return {'success': True, 'total': len(ideas)}
    except Exception as e:
        raise HTTPException(500, str(e))

# ============================================================
# 🚀 P0: 一键综合检查 API
# ============================================================
class FullCheckReq(BaseModel):
    volume: int
    chapter: int

@router.post('/projects/{project_id}/full-check')
async def full_check(project_id: str, req: FullCheckReq, user: dict = Depends(require_auth)):
    """一键综合检查：跑完所有检查，给综合评分和AI改进建议"""
    pdir = os.path.join(project_manager.projects_root, project_id)
    cf = os.path.join(pdir, '章节', f'卷{req.volume}', f'第{req.chapter:03d}章.md')
    if not os.path.exists(cf):
        raise HTTPException(404, 'Chapter not found')
    
    with open(cf, 'r', encoding='utf-8') as f:
        content = f.read()
    
    issues_summary = []
    total_score = 100
    
    # 1. 敏感词检查
    sens_issues = []
    sens_total = 0
    for cat, words in SENSITIVE_WORDS.items():
        ci = []
        for w in words:
            c = content.count(w)
            if c > 0:
                ci.append({'word': w, 'count': c})
                sens_total += c
        if ci:
            sens_issues.append({'category': cat, 'words': ci})
    if sens_total > 0:
        issues_summary.append({'type': '敏感词', 'level': 'warn', 'desc': f'发现 {sens_total} 个敏感词'})
        total_score -= sens_total * 2
    
    # 2. 章末钩子检查
    import re
    ending = content[-500:] if len(content) > 500 else content
    feats = _hook_features(ending)
    has_suspense = feats["suspense"]
    has_reversal = feats["reversal"]
    has_conflict = feats["conflict"]
    has_emotion = feats["emotion"]
    hook_score = feats["score"]
    if hook_score < 50:
        issues_summary.append({'type': '章末钩子', 'level': 'warn', 'desc': '钩子太弱，可能留不住读者'})
        total_score -= 15
    
    # 3. 爽点密度（词表用模块级 SHUANG_WORDS，别再抄一份，否则两处会慢慢走散）
    total_chars = len(content)
    total_hits = 0
    for cat, words in SHUANG_WORDS.items():
        for w in words:
            total_hits += content.count(w)
    density = round(total_hits / max(total_chars / 1000, 1), 1)
    if density < 2:
        issues_summary.append({'type': '爽点密度', 'level': 'info', 'desc': '爽点偏少，可能有点平淡'})
        total_score -= 10
    
    # 4. 对话检查
    lines = content.split('\n')
    dialogues = []
    for line in lines:
        # 中文正文的对话既可能用「」，也可能用“”；只认「」会把整章判成 0 句对话
        for lq, rq in (('「', '」'), ('“', '”')):
            if lq in line and rq in line and line.index(rq) > line.index(lq):
                start = line.index(lq) + 1
                end = line.index(rq)
                dialogues.append(line[start:end])
                break
    if len(dialogues) < 3:
        issues_summary.append({'type': '对话', 'level': 'info', 'desc': '对话偏少，可能像流水账'})
        total_score -= 5
    
    # 5. 段落长度检查
    paragraphs = [p for p in content.split('\n') if p.strip()]
    avg_para_len = total_chars / max(len(paragraphs), 1)
    if avg_para_len > 200:
        issues_summary.append({'type': '段落', 'level': 'info', 'desc': '平均段落过长，读者容易疲劳'})
        total_score -= 5
    
    # 6. 字数检查
    if total_chars < 2000:
        issues_summary.append({'type': '字数', 'level': 'warn', 'desc': '本章字数不足 2000'})
        total_score -= 10
    
    # 计算最终评分
    final_score = max(0, min(100, total_score))
    if final_score >= 90:
        level = '优秀'
    elif final_score >= 75:
        level = '良好'
    elif final_score >= 60:
        level = '一般'
    else:
        level = '需要改进'
    
    # AI 综合改进建议
    ai_advice = None
    ai_error = None
    try:
        from src.core.model_manager import ModelManager
        mm = ModelManager(enable_router=False)
        prompt = f"""你是一位资深网文编辑。请综合评估下面这一章的质量，给出改进建议。

章节内容摘要：
{content[:1000]}

本章检查结果：
- 敏感词：{sens_total} 个
- 章末钩子评分：{hook_score}/100
- 爽点密度：{density}/千字
- 对话数量：{len(dialogues)} 句
- 总字数：{total_chars} 字

发现的问题：
{issues_summary}

请输出：
1. 一段简短的总评（80字以内）
2. 3条最关键的改进建议（每条一句话）

直接输出文字，不要 JSON 或其他格式。"""
        
        result = await asyncio.wait_for(mm.call_model(mm.default_model, prompt, max_tokens=300), timeout=75)
        if result.get('success') and result.get('response'):
            ai_advice = result['response'].strip()
        else:
            ai_error = result.get('error') or '模型未返回内容'
    except Exception as e:
        # 以前这里是 pass：AI 建议永远不出现，界面上看不出是限流还是没配模型
        ai_error = f'AI 调用异常：{e}'
    
    return {
        'score': final_score,
        'level': level,
        'total_chars': total_chars,
        'issues_count': len(issues_summary),
        'issues': issues_summary,
        'details': {
            'sensitive_words': {'total': sens_total, 'categories': sens_issues},
            'hook_score': hook_score,
            'shuang_density': density,
            'dialogue_count': len(dialogues),
        },
        'ai_advice': ai_advice,
        'ai_error': ai_error,
        'is_ai': ai_advice is not None,
    }

# ============================================================
# 🚀 P1: 对话式AI追问 API
# ============================================================
class ChatReq(BaseModel):
    volume: int
    chapter: int
    messages: list  # [{role: "user"/"assistant", content: "..."}]

@router.post('/projects/{project_id}/ai-chat')
async def ai_chat(project_id: str, req: ChatReq, user: dict = Depends(require_auth)):
    """对话式AI追问：可以多轮对话，对AI建议不满意可以继续追问"""
    pdir = os.path.join(project_manager.projects_root, project_id)
    cf = os.path.join(pdir, '章节', f'卷{req.volume}', f'第{req.chapter:03d}章.md')
    if not os.path.exists(cf):
        raise HTTPException(404, 'Chapter not found')
    
    with open(cf, 'r', encoding='utf-8') as f:
        content = f.read()
    
    try:
        from src.core.model_manager import ModelManager
        mm = ModelManager(enable_router=False)
        
        # 构建prompt：先告诉AI这是哪一章，然后是对话历史
        system_prompt = f"""你是一位资深网文编辑，正在帮作者检查和优化章节内容。

当前章节内容：
{content[:1500]}

请根据作者的提问，给出专业、具体、可执行的建议。"""
        
        # 构建完整的messages
        messages = [{"role": "system", "content": system_prompt}]
        for msg in req.messages:
            messages.append({"role": msg["role"], "content": msg["content"]})
        
        # 调用AI
        result = await asyncio.wait_for(mm.call_model(
            mm.default_model,
            "\n".join([f"{m['role']}: {m['content']}" for m in messages]),
            max_tokens=500
        ), timeout=85)
        
        if result.get('success'):
            return {
                'reply': result['response'],
                'is_ai': True,
            }
        else:
            return {
                'reply': 'AI暂时不可用，请稍后再试',
                'is_ai': False,
                'error': result.get('error', '未知错误')
            }
    except Exception as e:
        return {
            'reply': 'AI暂时不可用，请稍后再试',
            'is_ai': False,
            # TimeoutError 的 str() 是空串，不兜底会变成一个空的 error 字段
            'error': str(e) or '模型 60 秒未返回（大概率触发限流），请稍后重试'
        }

# ============================================================
# 🚀 P2: 读者评论情感分析 API
# ============================================================
class CommentAnalysisReq(BaseModel):
    comments: list  # ["评论1", "评论2", ...]

@router.post('/projects/{project_id}/comment-analysis')
async def comment_analysis(project_id: str, req: CommentAnalysisReq, user: dict = Depends(require_auth)):
    """读者评论情感分析：自动分析好评率、喜欢什么、吐槽什么"""
    if not req.comments or len(req.comments) == 0:
        return {
            'total': 0,
            'positive_rate': 0,
            'summary': '暂无评论',
            'likes': [],
            'dislikes': [],
            'suggestions': [],
            'is_ai': False,
        }
    
    try:
        from src.core.model_manager import ModelManager
        mm = ModelManager(enable_router=False)
        
        comments_text = "\n".join([f"- {c}" for c in req.comments[:50]])  # 最多分析50条
        
        prompt = f"""你是一位资深网文编辑，请分析下面这些读者评论。

评论列表：
{comments_text}

请输出：
1. 好评率（百分比）
2. 读者最喜欢的3点（每点一句话）
3. 读者最吐槽的3点（每点一句话）
4. 读者最想看的3个后续方向（每点一句话）

直接输出JSON格式，不要其他文字。格式：
{{
  "positive_rate": 85,
  "likes": ["xxx", "xxx", "xxx"],
  "dislikes": ["xxx", "xxx", "xxx"],
  "suggestions": ["xxx", "xxx", "xxx"]
}}"""
        
        result = await asyncio.wait_for(mm.call_model(mm.default_model, prompt, max_tokens=400), timeout=75)
        
        if result.get('success'):
            try:
                # 尝试解析JSON
                import json
                reply = result['response'].strip()
                # 去掉可能的markdown代码块
                if reply.startswith('```'):
                    reply = reply.split('\n', 1)[1].rsplit('```', 1)[0].strip()
                data = json.loads(reply)
                return {
                    'total': len(req.comments),
                    'positive_rate': data.get('positive_rate', 0),
                    'likes': data.get('likes', []),
                    'dislikes': data.get('dislikes', []),
                    'suggestions': data.get('suggestions', []),
                    'summary': f'共分析 {len(req.comments)} 条评论，好评率 {data.get("positive_rate", 0)}%',
                    'is_ai': True,
                }
            except Exception as e:
                # JSON解析失败，用规则模板
                pass
        
        # 降级：简单规则统计
        # 注意：降级时必须在结果里带上原因。之前这里只返回「暂无法分析具体喜欢点」，
        # 界面不会显示任何提示，读者会以为工具本来就只能做关键词统计，
        # 实际是模型那次调用失败了（限流/超时）。
        ai_fail = '模型没有返回可解析的分析结果'
        if isinstance(result, dict) and not result.get('success'):
            ai_fail = result.get('error') or ai_fail
        positive_words = ['好看', '精彩', '不错', '喜欢', '牛', '强', '赞', '期待', '追更', '给力']
        positive_count = sum(1 for c in req.comments if any(w in c for w in positive_words))
        rate = round(positive_count / len(req.comments) * 100, 1)
        
        return {
            'total': len(req.comments),
            'positive_rate': rate,
            'likes': ['暂无法分析具体喜欢点'],
            'dislikes': ['暂无法分析具体吐槽点'],
            'suggestions': ['暂无法分析读者期待'],
            'summary': f'共 {len(req.comments)} 条评论，好评率约 {rate}%（规则统计）',
            'is_ai': False,
            'ai_error': ai_fail,
        }
    except asyncio.TimeoutError:
        # asyncio.TimeoutError 的 str() 是空串，直接把 error 传下去会被前端当成“无错误”，
        # 于是失败结果被渲染成「0% 好评率 + 分析失败」两张互相矛盾的卡。
        return {
            'total': len(req.comments),
            'positive_rate': None,
            'likes': [],
            'dislikes': [],
            'suggestions': [],
            'summary': '',
            'is_ai': False,
            'error': '模型 40 秒未返回（大概率触发限流），请稍后重试',
        }
    except Exception as e:
        return {
            'total': len(req.comments),
            'positive_rate': None,
            'likes': [],
            'dislikes': [],
            'suggestions': [],
            'summary': '',
            'is_ai': False,
            'error': f'评论分析失败：{e}' if str(e) else '评论分析失败，请稍后重试',
        }

# ============================================================
# 🚀 P3: 写作效率统计 API
# ============================================================
@router.get('/projects/{project_id}/writing-stats')
async def writing_stats(project_id: str, user: dict = Depends(require_auth)):
    """写作效率统计：统计每天写了多少字、写作时长、连续天数"""
    import os
    from datetime import datetime, timedelta
    
    pdir = os.path.join(project_manager.projects_root, project_id)
    chapters_dir = os.path.join(pdir, '章节')
    
    if not os.path.exists(chapters_dir):
        return {
            'today_words': 0,
            'week_words': 0,
            'total_words': 0,
            'streak_days': 0,
            'daily_stats': [],
            'best_hour': 0,
            'avg_daily': 0,
            'total_chapters': 0,
            'basis': {
                'word_count': 'chapter_body_effective_chars',
                'time_basis': 'file_mtime',
                'incremental_available': False,
                'avg_daily_basis': 'active_day_avg_stock_words',
                'note': 'daily/week/streak 基于章节文件修改时间归集整章存量字数；当日新增产出需增量写作记录，当前版本未统计。',
            },
        }
    
    # 收集所有章节文件（字数口径统一为"去标题行"，与 scan_chapter_words / 摘要同源）
    from src.utils.output_cleaner import count_effective_chars as _count_eff
    from src.utils.word_stats import strip_chapter_title_line as _strip_title
    chapter_files = []
    for root, dirs, files in os.walk(chapters_dir):
        for f in files:
            if f.endswith('.md'):
                fpath = os.path.join(root, f)
                mtime = os.path.getmtime(fpath)
                with open(fpath, 'r', encoding='utf-8') as fh:
                    content = fh.read()
                words = _count_eff(_strip_title(content))
                chapter_files.append({
                    'path': fpath,
                    'mtime': mtime,
                    'words': words,
                    'date': datetime.fromtimestamp(mtime).date(),
                    'hour': datetime.fromtimestamp(mtime).hour,
                })
    
    # 按天统计。注意：当前没有独立的增量写作记录，这里的 daily 字数是「当日有修改动作
    # 的章节存量正文字数之和」，不是当日新增字数；连续天数按当日是否有章节落盘/修改计算。
    daily_words: Dict[str, int] = {}
    daily_revised: Dict[str, int] = {}
    for cf in chapter_files:
        day = str(cf['date'])
        daily_words[day] = daily_words.get(day, 0) + cf['words']
        daily_revised[day] = daily_revised.get(day, 0) + 1

    # 计算各项指标
    today = datetime.now().date()
    today_str = str(today)
    week_ago = today - timedelta(days=7)

    today_words = daily_words.get(today_str, 0)
    week_words = sum(v for k, v in daily_words.items() if datetime.strptime(k, '%Y-%m-%d').date() >= week_ago)
    total_words = sum(daily_words.values())

    # 连续写作天数：连续有章节落盘/修改的天数
    streak = 0
    check_date = today
    while str(check_date) in daily_words:
        streak += 1
        check_date -= timedelta(days=1)

    # 最佳写作时段（按小时统计，口径同为存量字数归集到修改时间）
    hour_stats = {}
    for cf in chapter_files:
        h = cf['hour']
        if h not in hour_stats:
            hour_stats[h] = 0
        hour_stats[h] += cf['words']
    best_hour = max(hour_stats, key=hour_stats.get) if hour_stats else 0

    # 活跃章节日均存量字数（不是日均新增；增量产出记录尚未落库）
    days_count = len(daily_words)
    avg_daily = round(total_words / days_count, 0) if days_count > 0 else 0

    # 最近7天统计列表
    recent_days = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        day_str = str(d)
        recent_days.append({
            'date': day_str,
            'words': daily_words.get(day_str, 0),
            'revised_chapters': daily_revised.get(day_str, 0),
        })

    return {
        'today_words': today_words,
        'week_words': week_words,
        'total_words': total_words,
        'streak_days': streak,
        'daily_stats': recent_days,
        'best_hour': best_hour,
        'avg_daily': avg_daily,
        'total_chapters': len(chapter_files),
        # 口径说明：前端看板需据此标注，避免把存量字数当成当日新增产出
        'basis': {
            'word_count': 'chapter_body_effective_chars',
            'time_basis': 'file_mtime',
            'incremental_available': False,
            'avg_daily_basis': 'active_day_avg_stock_words',
            'note': 'daily/week/streak 基于章节文件修改时间归集整章存量字数；当日新增产出需增量写作记录，当前版本未统计。dry_run 演练任务不落盘，不计入存稿与产出。',
        },
    }
