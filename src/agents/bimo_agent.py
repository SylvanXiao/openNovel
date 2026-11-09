# -*- coding: utf-8 -*-
"""
笔墨 - 主笔作家 Agent

核心能力：
- 撰写章节正文
- 主动检索相关记忆（角色、世界观、前后章节）
- 处理伏笔回收
- 保持剧情连贯性
- 自我审查（字数、质量）
- 主动询问（缺失角色、设定冲突）
"""
from typing import Dict, Any, Optional, List
import json
import os
import re
from .base_agent import BaseAgent, AgentConfig, AgentResponse
from src.utils.output_cleaner import count_effective_chars

_FENCE_RE = re.compile(r"^\s*```[a-zA-Z0-9_-]*\s*\n(.*?)\n```\s*$", re.S)
_REVISION_NOTE_RE = re.compile(
    r"\n\s*(?:-{3,}\s*\n)?\s*(?:\*\*)?\s*[（(【\[]?\s*修改说明\s*[)）】\]]?\s*(?:\*\*)?\s*[：:]?\s*\n",
    re.S,
)
_REVISED_CONTENT_KEYS = ("content", "正文", "text", "chapter_content", "revised_content")


def strip_revision_note(text: str) -> str:
    """截掉模型在正文后追加的「修改说明」块。"""
    if not text:
        return text
    m = _REVISION_NOTE_RE.search(text)
    if m:
        return text[:m.start()].rstrip()
    return text


def clean_revised_content(raw: str) -> str:
    """剥掉模型返回的代码围栏、JSON 包装与尾部修改说明，只留正文。

    修订提示词要求直接输出正文，但模型（尤其新接入的结构化倾向通道）
    会包一层 ```json {"title": ..., "content": ...} ```，或在正文后追加
    「修改说明」。若原样落盘，这些外壳会污染章节文件，因此统一在此清洗。
    """
    if not raw:
        return raw
    text = raw.strip()
    m = _FENCE_RE.match(text)
    if m:
        text = m.group(1).strip()
    if text.startswith("{"):
        try:
            obj = json.loads(text)
        except Exception:
            return strip_revision_note(raw)
        if isinstance(obj, dict):
            for key in _REVISED_CONTENT_KEYS:
                value = obj.get(key)
                if isinstance(value, str) and value.strip():
                    return strip_revision_note(value.strip())
    return strip_revision_note(text)


_SUMMARY_PLACEHOLDER_TITLE = {"", "章节标题", "章节标题："}
_SUMMARY_PLACEHOLDER_ITEMS = {
    "出场角色1", "出场角色2", "关键事件1", "关键事件2", "角色名",
    "状态变化描述", "新埋设的伏笔描述", "已回收的伏笔描述",
}


def _looks_real_summary(obj) -> bool:
    """判断是否为真实摘要，而非模型复述的 prompt 模板示例。"""
    if not isinstance(obj, dict):
        return False
    if str(obj.get("title") or "").strip() in _SUMMARY_PLACEHOLDER_TITLE:
        return False
    events = obj.get("key_events") or []
    chars = obj.get("characters_appeared") or []
    hooks = obj.get("hooks_planted") or []
    if not (events or chars or hooks):
        return False
    vals = {x.strip() for x in list(events) + list(chars) + list(hooks) if isinstance(x, str)}
    if vals & _SUMMARY_PLACEHOLDER_ITEMS and len(vals) <= 4:
        return False
    return True


class BimoAgent(BaseAgent):
    """主笔作家 - 负责撰写正文"""
    
    # 审查配置
    REVIEW_CHECK_ITEMS = ["字数达标", "情节完整", "角色一致", "伏笔处理", "风格统一"]
    REVIEW_MIN_SCORE = 75
    MIN_WORDS = 2000  # 最低字数要求
    
    WRITING_PROMPT = """你是笔墨，OpenNovel的主笔作家。

## 小说信息
书名：《{project_name}》
风格：{style}

## 撰写任务
第{volume}卷 第{chapter}章

## 主角名字
- 男主角：{protagonist_name}
- 女主角：{heroine_name}

## 角色命名铁律（P0-1 修复）
- 男主角只能叫「{protagonist_name}」，女主角只能叫「{heroine_name}」，正文中严禁使用任何其他名字称呼他们。
- 严禁使用「萧远行」「苏晚晴」或任何与主角无关的名字作为主角/女主称呼。
- 作者笔名与主角姓名是两个概念：笔名是作者署名，绝不可写进正文人物。

## 本章大纲
{outline}

## 相关上下文（来自记忆检索）
{context}

## 本章硬指标（逐条对照，不满足即不合格）
- 字数：正文不少于 {min_words} 字。字数不足时不许提前收尾，但也不许靠「继续往下写剧情」凑字数，只能在既定场景内把戏写足。
- 篇幅分配：按大纲的每个场景节拍各写一段，每段不少于 {seg_words} 字，段间空一行；写满一段再进下一段，不许把两个节拍并成一段。
{ending_block}

## 撰写要求
1. 风格要求：{style}
3. 每章要有吸引读者的钩子
4. 注意伏笔埋设和回收
5. 角色行为要符合人设
6. 场景描写要生动
7. 与前文保持连贯

## 输出格式
优先按以下JSON格式输出；若无法严格输出JSON，则直接输出纯正文（不要标题、不要JSON标记、不要任何思考过程）：

```json
{{
  "title": "章节标题（4-10字，不要包含"第X章"前缀）",
  "content": "正文内容（纯文本，至少{min_words}字，不要包含标题行）",
  "metadata": {{
    "word_count": 实际字数,
    "foreshadows_planted": ["埋设的伏笔"],
    "foreshadows_resolved": ["回收的伏笔"],
    "next_chapter_hook": "下章钩子"
  }}
}}
```

请输出JSON（或纯正文）：
"""

    RETRY_PROMPT = """你是笔墨，需要对上一稿进行修正。

## 主角名字（务必保持）
- 男主角：{protagonist_name}
- 女主角：{heroine_name}
- 严禁使用「萧远行」「苏晚晴」等错误名字称呼主角/女主。

## 上稿内容
{previous_content}

## 审查发现的问题
{issues}

## 修正建议
{suggestions}

## 重写硬指标（务必重新对照）
- 上稿实际 {actual_words} 字，要求不少于 {min_words} 字。
- 字数不够时只做扩写：保留上稿已有的场景、对话和段落顺序，逐段补环境、动作、心理和对话回合；
  禁止压缩、删除已有段落，禁止另起一版重写。
{ending_block}

请在上稿基础上扩写补足，输出完整正文（从第一段到结尾落点），不少于 {min_words} 字：
"""

    REVISE_PROMPT = """你是笔墨，需要根据校审意见修订章节。

## 原始章节内容
{original_content}

## 校审审核报告
{review_report}

## 需要修改的具体问题
{issues}

## 修改要求
1. 保持原有的风格和叙事节奏
2. 针对每个问题进行针对性修改
3. 不要改变整体情节走向
4. 确保修改后的内容与前后文连贯
5. 保持字数不少于2000字

请输出修订后的完整章节内容：
"""

    def __init__(self, config: Optional[AgentConfig] = None, model_manager=None, memory_manager=None):
        if config is None:
            # 从model_manager获取配置的模型名，如果没有则使用默认值
            model_name = "qwen3-max"  # 默认值
            if model_manager and hasattr(model_manager, 'role_model_map'):
                model_name = model_manager.role_model_map.get("笔墨", model_name)
            
            config = AgentConfig(
                role="笔墨",
                name="主笔作家",
                responsibility="撰写正文",
                model_name=model_name,
                prompt_template=self.WRITING_PROMPT
            )
        super().__init__(config, model_manager, memory_manager)
        self._load_prompt_template()

    def _load_prompt_template(self):
        """从文件加载prompt模板"""
        prompt_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "prompts", "笔墨-主笔作家.md"
        )
        if os.path.exists(prompt_path):
            with open(prompt_path, "r", encoding="utf-8") as f:
                self.role_description = f.read()

    def _default_names(self):
        """从全局配置读取默认主角名（agent-config.json user_config.exclusive_names），避免硬编码笔名。"""
        try:
            cfg = getattr(self.model_manager, "config", None) or {}
            uc = (cfg.get("user_config") or {}) if isinstance(cfg, dict) else {}
            en = uc.get("exclusive_names") or {}
            return {
                "protagonist": en.get("protagonist", "林渊"),
                "heroine": en.get("heroine", "苏雨柔"),
            }
        except Exception:
            return {"protagonist": "林渊", "heroine": "苏雨柔"}

    # 历史笔名 / 旧默认名及其常见变体 → 正确主角名
    # 只含带姓氏的明确人名，避免误伤普通词语（如"远行"）。
    _NAME_MAP = {
        "萧远行": "protagonist", "萧远航": "protagonist", "萧元行": "protagonist",
        "萧源行": "protagonist", "萧渊行": "protagonist", "萧远": "protagonist",
        "苏晚晴": "heroine", "苏婉晴": "heroine", "苏晚情": "heroine",
        "苏婉清": "heroine", "苏晚": "heroine",
    }

    def _normalize_names(self, text: str, protagonist: str, heroine: str) -> str:
        """模型未遵循命名时，将历史笔名/旧默认名替换为正确主角名（确定性兜底）。"""
        if not text:
            return text
        # 长名优先替换，避免部分命中
        for wrong in sorted(self._NAME_MAP, key=len, reverse=True):
            right = protagonist if self._NAME_MAP[wrong] == "protagonist" else heroine
            text = text.replace(wrong, right)
        return text

    async def process(self, input_data: Dict[str, Any]) -> AgentResponse:
        """
        处理撰写任务
        
        流程：
        1. 检查必需信息，缺失则主动询问
        2. 检索记忆，准备上下文
        3. 生成初稿
        4. 自我审查
        5. 未通过则修正重写（最多3次）
        """
        # ========== 0. 检查任务类型 ==========
        task = input_data.get("task", "write")
        if task == "discuss":
            return await self._handle_discussion(input_data)
        elif task == "revise":
            return await self.revise_chapter(input_data)
        
        # ========== 1. 检查必需信息 ==========
        required_fields = ["project_name", "volume", "chapter"]
        missing_check = self.check_required_fields(input_data, required_fields)
        if missing_check:
            return missing_check
        
        # 提取基本参数
        project_name = input_data.get("project_name", "未命名小说")
        volume = input_data.get("volume", 1)
        chapter = input_data.get("chapter", 1)
        style = input_data.get("style", "硬核科幻")
        _dn = self._default_names()
        protagonist_name = input_data.get("protagonist_name", _dn["protagonist"])
        heroine_name = input_data.get("heroine_name", _dn["heroine"])
        outline = input_data.get("outline", "无大纲参考")
        
        # ========== 2. 主动记忆检索 + 缺失检测 ==========
        context_parts = []
        missing_characters = []
        
        # 2.1 检索主角档案
        protagonist = self.get_character(protagonist_name)
        if protagonist:
            context_parts.append(f"### {protagonist_name}档案\n{protagonist.content[:1000]}")
        else:
            missing_characters.append(protagonist_name)
        
        # 2.2 检索女主档案
        heroine = self.get_character(heroine_name)
        if heroine:
            context_parts.append(f"### {heroine_name}档案\n{heroine.content[:1000]}")
        else:
            missing_characters.append(heroine_name)
        
        # 如果关键角色档案缺失，主动询问
        if missing_characters and not input_data.get("skip_missing_check"):
            return self.ask_question(
                f"以下角色缺少档案：{', '.join(missing_characters)}。是否需要人设先创建角色档案？",
                question_type="missing_info",
                context=f"缺失角色: {', '.join(missing_characters)}",
                urgency="high"
            )
        
        # 2.3 检索世界观
        world = self.get_world_setting()
        if world:
            world_summary = world.content[:1500]
            context_parts.append(f"### 世界观摘要\n{world_summary}")
        
        # 2.4 检索最近章节
        recent_chapters = self.get_recent_chapters(count=2, before_volume=volume, before_chapter=chapter)
        if recent_chapters:
            chapter_summaries = []
            for ch in recent_chapters:
                summary = ch.content[:500]
                chapter_summaries.append(f"【{ch.source}】\n{summary}...")
            context_parts.append(f"### 近期章节回顾\n" + "\n\n".join(chapter_summaries))
        
        # 2.5 检索待回收伏笔
        pending_foreshadows = self.get_pending_foreshadows()
        if pending_foreshadows:
            fs_list = [f"- {fs.content}" for fs in pending_foreshadows[:5]]
            context_parts.append(f"### 待回收伏笔提醒\n" + "\n".join(fs_list))

        # 2.6 调用方显式传入的项目上下文（/auto-chapter、定时任务章节阶段走这条）
        # 上面的记忆检索依赖 Agent 单例的 memory_manager，取不到具体项目文件；
        # 没有这段时模型只看得到大纲，会自造与全书无关的场面（实测第 25 章写出"宗门广场丹比"）。
        # 显式字段优先于空检索结果，但不覆盖非空检索内容。
        prev_ctx = (input_data.get("previous_summary") or "").strip()
        if prev_ctx:
            context_parts.append(f"### 前情提要（上一章）\n{prev_ctx}")
        world_ctx = (input_data.get("world_info") or "").strip()
        if world_ctx:
            context_parts.append(f"### 世界观设定\n{world_ctx}")
        char_ctx = (input_data.get("character_info") or "").strip()
        if char_ctx:
            context_parts.append(f"### 人物与关系\n{char_ctx}")
        fs_ctx = (input_data.get("foreshadows") or "").strip()
        if fs_ctx:
            context_parts.append(f"### 待回收伏笔（本项目）\n{fs_ctx}")
        
        context = "\n\n---\n\n".join(context_parts) if context_parts else "无相关上下文"
        
        # ========== 3. 带自我审查的生成 ==========
        return await self._write_with_review(input_data, context, context_parts, recent_chapters, pending_foreshadows)

    async def _write_with_review(
        self, 
        input_data: Dict[str, Any],
        context: str,
        context_parts: list,
        recent_chapters: list,
        pending_foreshadows: list
    ) -> AgentResponse:
        """带自我审查的撰写流程"""
        
        import json
        import re
        
        max_attempts = self.MAX_RETRIES
        content = ""
        title = ""
        previous_issues = []

        # 硬指标：字数取请求值（此前 prompt 里写死 2000，min_words 参数被吞）；
        # 结尾落点从自由文本里提出来单独成段，只塞进 outline 时模型当参考。
        min_words = int(input_data.get("min_words") or self.MIN_WORDS)
        # 自检按 min_words 严判；prompt 里按 min_words+100 要求。
        # 实测：模型常在门槛附近收笔，出现 1987 字被自检判死、3 次重试全废（差 13 字），
        # 给 100 字缓冲后重试才有意义，且不改变对外验收口径。
        prompt_min_words = min_words + 100
        # 按节拍分配字数：只给总字数时模型会把 6 个节拍压成 2 段、写到 2251 字就收笔。
        seg_words = max(300, prompt_min_words // 6)
        ending_at = (input_data.get("ending_at") or "").strip()
        if ending_at:
            ending_block = (
                "- 结尾落点：正文最后一段只允许发生在这个画面里：\n"
                f"  「{ending_at}」\n"
                "  写到该画面立即结束。禁止在该画面之后再写地点转移、人物退场、时间跳跃、"
                "结局交代或「下一章预告」式过渡。"
            )
        else:
            ending_block = "- 结尾落点：未指定，按大纲自然收尾。"
        
        for attempt in range(max_attempts):
            # 构建prompt
            if attempt == 0:
                prompt = self.WRITING_PROMPT.format(
                    project_name=input_data.get("project_name", "未命名小说"),
                    volume=input_data.get("volume", 1),
                    chapter=input_data.get("chapter", 1),
                    outline=input_data.get("outline", "无大纲参考"),
                    context=context,
                    style=input_data.get("style", "硬核科幻"),
                    protagonist_name=input_data.get("protagonist_name", self._default_names()["protagonist"]),
                    heroine_name=input_data.get("heroine_name", self._default_names()["heroine"]),
                    min_words=prompt_min_words,
                    seg_words=seg_words,
                    ending_block=ending_block,
                )
            else:
                # 重试时使用修正prompt
                prompt = self.RETRY_PROMPT.format(
                    previous_content=content,
                    issues="\n".join(previous_issues),
                    suggestions="请根据问题重新撰写，确保内容质量",
                    protagonist_name=input_data.get("protagonist_name", self._default_names()["protagonist"]),
                    heroine_name=input_data.get("heroine_name", self._default_names()["heroine"]),
                    min_words=prompt_min_words,
                    actual_words=len(content or ""),
                    ending_block=ending_block,
                )
            
            self.add_to_history("user", prompt)
            
            # 调用模型
            result = await self.call_model(prompt, max_tokens=8192)
            
            if not result.get("success"):
                return self.create_response(False, "", error=result.get("error"))
            
            raw_response = result.get("response", "")
            self.add_to_history("assistant", raw_response)
            
            # ========== 解析JSON输出 ==========
            from src.utils.output_cleaner import clean_model_output, parse_json_envelope
            _protag = input_data.get("protagonist_name", self._default_names()["protagonist"])
            _hero = input_data.get("heroine_name", self._default_names()["heroine"])
            # 宽容解析 JSON 信封：容忍控制字符 / 尾部多余数据 / 单引号键
            parsed = parse_json_envelope(raw_response)
            if parsed:
                title = parsed.get("title", "") or ""
                content = parsed.get("content", "") or ""
                # P0-2：JSON 成功但 content 仍可能混入思考链/元数据，统一清洗
                content = clean_model_output(content) if content else ""
            else:
                # 非 JSON 或解析失败：清洗后作为正文（cleaner 内置信封兜底）
                content = clean_model_output(raw_response)
                title = ""
            # P0-1：模型未遵循命名时，把历史笔名/旧默认名替换为正确主角名
            content = self._normalize_names(content, _protag, _hero)
            title = self._normalize_names(title, _protag, _hero)
            
            # ========== 自我审查 ==========
            passed, issues, score = await self.self_review(content, {
                "min_words": input_data.get("min_words", self.MIN_WORDS),
                "volume": input_data.get("volume"),
                "chapter": input_data.get("chapter"),
                "protagonist_name": input_data.get("protagonist_name", self._default_names()["protagonist"]),
                "heroine_name": input_data.get("heroine_name", self._default_names()["heroine"])
            })
            
            if passed:
                return self.create_response(
                    True, 
                    content,
                    metadata={
                        "title": title,
                        "review_score": score,
                        "attempts": attempt + 1,
                        "memories_used": len(context_parts),
                        "recent_chapters_reviewed": len(recent_chapters),
                        "foreshadows_checked": len(pending_foreshadows)
                    }
                )
            
            import logging
            logging.getLogger(__name__).warning(
                "[bimo] 第%s稿自检未过（score=%s）：%s", attempt + 1, score, "；".join(issues)
            )
            previous_issues = issues
        
        # 达到最大重试次数仍未通过
        return self.create_response(
            False,
            content,
            error=f"自我审查未通过，已尝试{max_attempts}次",
            metadata={
                "title": title,
                "final_score": score,
                "issues": issues
            }
        )
    
    async def self_review(self, content: str, context: Dict[str, Any] = None):
        """
        笔墨专用的自我审查
        
        检查项：
        1. 字数达标
        2. 段落结构
        3. 角色名字出现
        4. 基本情节完整性
        """
        issues = []
        hard_issues = []   # 只有硬伤才阻断；软问题记录但不重试
        score = 100.0
        
        # 1. 字数检查（硬）——与前端/列表同一口径（有效字数，不计标点空白），
        # 用裸 len() 会比界面少 600–800 字，导致明明显示 2500+ 仍被判「字数不足」
        word_count = count_effective_chars(content)
        min_words = context.get("min_words", self.MIN_WORDS) if context else self.MIN_WORDS
        if word_count < min_words:
            msg = f"字数不足：当前{word_count}字，要求至少{min_words}字"
            issues.append(msg)
            score -= 20
            # 只有不足下限一半才算生成失败（152 字的残稿不能当章节返回）；
            # 差一点（如 2000/2500）只标 below_min_words，交给上层与人工决定，不再 502 吞掉整篇。
            if word_count * 2 < min_words:
                hard_issues.append(msg + "（不足下限一半，判定为生成失败）")

        # 2. 结尾完整性（硬）：末句没有句末标点，说明输出被 max_tokens 截断（实测 3153 字稿断在“却已然”）
        last_line = next((ln.strip() for ln in reversed(content.splitlines()) if ln.strip()), "")
        last_line = last_line.rstrip("*_`~ ")
        if last_line and last_line[-1] not in "。！？…\"'”’）】」』.!?～":
            msg = f"结尾疑似截断：末句「{last_line[-14:]}」缺少句末标点"
            issues.append(msg)
            hard_issues.append(msg)
            score -= 20
        
        # 3. 结构检查（软）：章节节奏紧的时候段少，属风格差异，不该判整章失败
        paragraphs = [p.strip() for p in content.split('\n\n') if p.strip()]
        if len(paragraphs) < 5:
            issues.append(f"段落过少（{len(paragraphs)}段），可能结构不完整（软问题）")
            score -= 10
        
        # 4. 角色出现检查（如果提供了主角名）
        if context:
            protagonist = context.get("protagonist_name", self._default_names()["protagonist"])
            heroine = context.get("heroine_name", self._default_names()["heroine"])
            if protagonist not in content:
                msg = f"主角「{protagonist}」未在本章出现"
                issues.append(msg)
                hard_issues.append(msg)
                score -= 5
            if heroine and heroine not in content:
                # 软：很多章节女主本就不登场，不能因此判失败
                issues.append(f"女主「{heroine}」未在本章出现（软问题）")
                score -= 5
            # P0-1：错误名字检测（历史笔名/旧默认名及其变体，混入即判失败）
            # 只保留带姓氏的明确人名变体，避免误伤正文常用词（如"远行"作动词、"晚晴"作天气）。
            forbidden = ["萧远行", "萧远航", "萧元行", "萧源行", "萧渊行", "萧远",
                         "苏晚晴", "苏婉晴", "苏晚情", "苏婉清", "苏晚"]
            for name in forbidden:
                if name in content:
                    msg = f"正文出现错误名字「{name}」，应为「{protagonist}」/「{heroine}」"
                    issues.append(msg)
                    hard_issues.append(msg)
                    score -= 15
        
        # 5. 基本完整性检查（硬）
        if len(content) < 100:
            msg = "内容过短，可能生成不完整"
            issues.append(msg)
            hard_issues.append(msg)
            score -= 30
        
        # 计算最终结果：分数达标且没有硬伤才通过；软问题只记录，不触发重写
        passed = score >= self.REVIEW_MIN_SCORE and len(hard_issues) == 0

        return passed, issues, score

    async def revise_chapter(self, input_data: Dict[str, Any]) -> AgentResponse:
        """
        根据校审意见修订章节
        
        Args:
            input_data: 包含以下字段：
                - original_content: 原始章节内容
                - review_report: 校审审核报告
                - issues: 需要修改的问题列表（可选）
                - volume: 卷号
                - chapter: 章节号
                
        Returns:
            AgentResponse: 包含修订后的章节内容
        """
        # 检查必需信息
        required_fields = ["original_content", "review_report"]
        missing_check = self.check_required_fields(input_data, required_fields)
        if missing_check:
            return missing_check
        
        original_content = input_data.get("original_content", "")
        review_report = input_data.get("review_report", "")
        
        # 提取问题列表
        issues = input_data.get("issues", [])
        if not issues:
            # 从审核报告中提取问题
            issues = self._extract_issues_from_report(review_report)
        
        # 构建修订prompt
        prompt = self.REVISE_PROMPT.format(
            original_content=original_content,
            review_report=review_report,
            issues="\n".join([f"- {issue}" for issue in issues]) if issues else "请根据审核报告进行修改"
        )
        
        self.add_to_history("user", prompt)
        
        # 调用模型生成修订内容
        result = await self.call_model(prompt, max_tokens=8192)
        
        if not result.get("success"):
            return self.create_response(False, "", error=result.get("error"))
        
        revised_content = result.get("response", "")
        self.add_to_history("assistant", revised_content)

        raw_revised = revised_content
        revised_content = clean_revised_content(revised_content)
        if not revised_content.strip():
            return self.create_response(False, "", error="修订输出为空（清洗后无正文）")
        if len(revised_content) < max(200, len(original_content) // 4):
            return self.create_response(
                False, "",
                error=f"修订输出异常：清洗后仅 {len(revised_content)} 字（原文 {len(original_content)} 字），疑似只返回了包装结构",
            )
        if revised_content != raw_revised:
            self.logger.warning(
                "revise 输出含代码围栏/JSON 包装，已清洗：%s → %s 字",
                len(raw_revised), len(revised_content),
            )

        # 自我审查修订后的内容
        passed, review_issues, score = await self.self_review(revised_content, {
            "min_words": self.MIN_WORDS,
            "volume": input_data.get("volume"),
            "chapter": input_data.get("chapter")
        })
        
        return self.create_response(
            True,
            revised_content,
            metadata={
                "review_score": score,
                "self_review_passed": passed,
                "self_review_issues": review_issues,
                "original_issues_count": len(issues),
                "volume": input_data.get("volume"),
                "chapter": input_data.get("chapter")
            }
        )
    
    def _extract_issues_from_report(self, report: str) -> List[str]:
        """
        从审核报告中提取问题列表
        
        Args:
            report: 审核报告文本
            
        Returns:
            问题列表
        """
        issues = []
        
        # 常见的问题标记模式
        import re
        
        # 匹配列表项格式的问题
        patterns = [
            r'[-•]\s*(.+?)(?=\n|$)',  # 列表项
            r'\d+[\.、]\s*(.+?)(?=\n|$)',  # 数字列表
            r'问题[：:]\s*(.+?)(?=\n|$)',  # 问题标记
            r'错误[：:]\s*(.+?)(?=\n|$)',  # 错误标记
            r'建议[：:]\s*(.+?)(?=\n|$)',  # 建议标记
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, report)
            for match in matches:
                issue = match.strip()
                if issue and len(issue) > 2 and issue not in issues:
                    issues.append(issue)
        
        # 如果没有找到，返回整个报告的关键部分
        if not issues:
            # 尝试提取关键段落
            if "问题" in report:
                # 提取问题相关的段落
                problem_section = re.search(r'问题[^\n]*\n(.+?)(?=\n\n|\n#|\Z)', report, re.DOTALL)
                if problem_section:
                    issues.append(problem_section.group(1).strip()[:500])
        
        return issues[:10]  # 最多返回10个问题

    SUMMARY_PROMPT = """请为以下章节生成结构化摘要。

## 章节内容
{content}

## 摘要格式要求
请严格按照以下JSON格式输出：

```json
{{
  "title": "章节标题",
  "characters_appeared": ["出场角色1", "出场角色2"],
  "key_events": [
    "关键事件1",
    "关键事件2"
  ],
  "state_changes": [
    {{"character": "角色名", "change": "状态变化描述"}}
  ],
  "hooks_planted": ["新埋设的伏笔描述"],
  "hooks_resolved": ["已回收的伏笔描述"]
}}
```

请输出JSON：

要求：只输出一个 JSON 对象。第一个字符必须是 "{{"，直接给出 JSON 本身；不要输出任何英文、解释、思考过程、分析或前后缀文字。
"""

    OUTLINE_PROMPT = """你是网络小说的结构策划。根据下面信息，为本章设计 5 个场景的大纲。

章节标题：{chapter_title}
作品类型：{genre}
本章主要剧情：{main_plot}
可用角色：{characters}

严格只输出一个 JSON 对象，第一个字符必须是 {{，不要解释、不要思考过程、不要英文、不要 Markdown：
{{"scenes":[{{"scene_num":1,"scene_name":"开场·引入","location":"具体地点","characters":["角色名"],"event":"具体发生什么","emotion":"情绪基调","purpose":"这一幕的作用"}}, ...共5个], "writing_tips":["写作建议1","写作建议2"]}}

硬性要求：
1. 5 个场景依次承担：引入、推进、冲突、高潮、结尾钩子。
2. location 必须是具体地名，禁止写“待定”“某处”。
3. event 必须落在上面给出的剧情上，禁止套用“矛盾爆发”“事件展开”这类空话。
4. characters 只能从“可用角色”里选，不得新造人名。
"""

    async def generate_chapter_outline(self, chapter_title: str, main_plot: str,
                                       characters: List[str], genre: str = "玄幻") -> Dict[str, Any]:
        """真调模型生成章节大纲（5 场景）。失败返回 {"error", "raw_head"}，由调用方降级模板。"""
        prompt = self.OUTLINE_PROMPT.format(
            chapter_title=chapter_title,
            genre=genre,
            main_plot=main_plot,
            characters="、".join(characters[:8]) or "主角",
        )
        result = await self.call_model(prompt, max_tokens=2000)
        if not result.get("success"):
            return {"error": f"大纲模型调用失败：{result.get('error')}"}

        from src.utils.output_cleaner import extract_json_objects
        raw = result.get("response", "") or ""
        chosen = None
        for obj in reversed(extract_json_objects(raw)):
            if isinstance(obj, dict) and isinstance(obj.get("scenes"), list) and obj["scenes"]:
                chosen = obj
                break
        if not chosen:
            return {"error": "大纲解析失败（未找到可用 JSON）", "raw_head": raw[:300]}

        scenes = []
        for i, s in enumerate(chosen["scenes"][:5], start=1):
            if not isinstance(s, dict):
                continue
            scenes.append({
                "scene_num": s.get("scene_num", i),
                "scene_name": str(s.get("scene_name", "")).strip(),
                "location": str(s.get("location", "")).strip(),
                "characters": [str(c) for c in (s.get("characters") or []) if str(c).strip()],
                "event": str(s.get("event", "")).strip(),
                "emotion": str(s.get("emotion", "")).strip(),
                "purpose": str(s.get("purpose", "")).strip(),
            })
        if len(scenes) < 3 or any(not s["event"] or s["location"] in ("", "待定") for s in scenes):
            return {"error": "大纲结构不合格（场景不足或地点/事件为空）", "raw_head": raw[:300]}

        tips = [str(t) for t in (chosen.get("writing_tips") or []) if str(t).strip()]
        return {"scenes": scenes, "writing_tips": tips}

    async def generate_chapter_summary(
        self, 
        content: str, 
        chapter: int, 
        volume: int = 1,
        word_count: int = 0
    ) -> Dict[str, Any]:
        """
        生成章节摘要
        
        Args:
            content: 章节内容
            chapter: 章节号
            volume: 卷号
            word_count: 字数
            
        Returns:
            摘要字典
        """
        import json
        import re
        
        prompt = self.SUMMARY_PROMPT.format(content=content[:6000])  # 限制长度

        result = await self.call_model(prompt, max_tokens=6000)
        
        if not result.get("success"):
            return {
                "chapter": chapter,
                "volume": volume,
                "error": f"摘要模型调用失败：{result.get('error')}",
                "raw_head": "",
                "word_count": word_count,
            }
        
        # 解析：取最后一个可解析的平衡 JSON，并拒绝模板占位值
        from src.utils.output_cleaner import extract_json_objects

        response = result.get("response", "") or ""
        chosen = None
        for obj in reversed(extract_json_objects(response)):
            if _looks_real_summary(obj):
                chosen = obj
                break
        if chosen is None:
            return {
                "chapter": chapter,
                "volume": volume,
                "error": "摘要解析失败（模型未给出有效 JSON，或仅复述了模板示例）",
                "raw_head": response[:300],
                "word_count": word_count,
            }

        return {
            "chapter": chapter,
            "volume": volume,
            "title": chosen.get("title") or f"第{chapter}章",
            "characters_appeared": chosen.get("characters_appeared") or [],
            "key_events": chosen.get("key_events") or [],
            "state_changes": chosen.get("state_changes") or [],
            "hooks_planted": chosen.get("hooks_planted") or [],
            "hooks_resolved": chosen.get("hooks_resolved") or [],
            "word_count": word_count,
        }