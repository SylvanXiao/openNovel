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
import os
from .base_agent import BaseAgent, AgentConfig, AgentResponse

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

## 本章大纲
{outline}

## 相关上下文（来自记忆检索）
{context}

## 撰写要求
1. 字数要求：不少于2000字
2. 风格要求：{style}
3. 每章要有吸引读者的钩子
4. 注意伏笔埋设和回收
5. 角色行为要符合人设
6. 场景描写要生动
7. 与前文保持连贯

## 输出格式
请严格按照以下JSON格式输出，不要添加任何其他内容：

```json
{{
  "title": "章节标题（4-10字，不要包含"第X章"前缀）",
  "content": "正文内容（纯文本，至少2000字，不要包含标题行）",
  "metadata": {{
    "word_count": 实际字数,
    "foreshadows_planted": ["埋设的伏笔"],
    "foreshadows_resolved": ["回收的伏笔"],
    "next_chapter_hook": "下章钩子"
  }}
}}
```

请输出JSON：
"""

    RETRY_PROMPT = """你是笔墨，需要对上一稿进行修正。

## 上稿内容
{previous_content}

## 审查发现的问题
{issues}

## 修正建议
{suggestions}

请根据以上反馈，重新撰写本章（保持原有优点，修正问题）：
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
        protagonist_name = input_data.get("protagonist_name", "萧远行")
        heroine_name = input_data.get("heroine_name", "苏晚晴")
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
                    protagonist_name=input_data.get("protagonist_name", "萧远行"),
                    heroine_name=input_data.get("heroine_name", "苏晚晴")
                )
            else:
                # 重试时使用修正prompt
                prompt = self.RETRY_PROMPT.format(
                    previous_content=content,
                    issues="\n".join(previous_issues),
                    suggestions="请根据问题重新撰写，确保内容质量"
                )
            
            self.add_to_history("user", prompt)
            
            # 调用模型
            result = await self.call_model(prompt, max_tokens=8192)
            
            if not result.get("success"):
                return self.create_response(False, "", error=result.get("error"))
            
            raw_response = result.get("response", "")
            self.add_to_history("assistant", raw_response)
            
            # ========== 解析JSON输出 ==========
            try:
                # 尝试提取JSON
                json_match = re.search(r'\{[\s\S]*\}', raw_response)
                if json_match:
                    parsed = json.loads(json_match.group())
                    title = parsed.get("title", "")
                    content = parsed.get("content", "")
                else:
                    # 如果不是JSON格式，回退到原始内容
                    content = raw_response
                    title = ""
            except json.JSONDecodeError:
                # JSON解析失败，使用原始内容
                content = raw_response
                title = ""
            
            # ========== 自我审查 ==========
            passed, issues, score = await self.self_review(content, {
                "min_words": self.MIN_WORDS,
                "volume": input_data.get("volume"),
                "chapter": input_data.get("chapter")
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
        score = 100.0
        
        # 1. 字数检查
        word_count = len(content)
        min_words = context.get("min_words", self.MIN_WORDS) if context else self.MIN_WORDS
        if word_count < min_words:
            issues.append(f"字数不足：当前{word_count}字，要求至少{min_words}字")
            score -= 20
        
        # 2. 结构检查
        paragraphs = [p.strip() for p in content.split('\n\n') if p.strip()]
        if len(paragraphs) < 5:
            issues.append(f"段落过少（{len(paragraphs)}段），可能结构不完整")
            score -= 10
        
        # 3. 角色出现检查（如果提供了主角名）
        if context:
            protagonist = context.get("protagonist_name", "萧远行")
            if protagonist not in content:
                issues.append(f"主角「{protagonist}」未在本章出现")
                score -= 5
        
        # 4. 基本完整性检查
        if len(content) < 100:
            issues.append("内容过短，可能生成不完整")
            score -= 30
        
        # 计算最终结果
        passed = score >= self.REVIEW_MIN_SCORE and len(issues) == 0
        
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
"""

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
        
        result = await self.call_model(prompt, max_tokens=1024)
        
        if not result.get("success"):
            # 返回基础摘要
            return {
                "chapter": chapter,
                "volume": volume,
                "title": f"第{chapter}章",
                "characters_appeared": [],
                "key_events": [],
                "state_changes": [],
                "hooks_planted": [],
                "hooks_resolved": [],
                "word_count": word_count
            }
        
        # 解析JSON
        response = result.get("response", "")
        try:
            # 提取JSON
            json_match = re.search(r'\{[\s\S]*\}', response)
            if json_match:
                summary_data = json.loads(json_match.group())
            else:
                summary_data = {}
            
            # 构建完整摘要
            summary = {
                "chapter": chapter,
                "volume": volume,
                "title": summary_data.get("title", f"第{chapter}章"),
                "characters_appeared": summary_data.get("characters_appeared", []),
                "key_events": summary_data.get("key_events", []),
                "state_changes": summary_data.get("state_changes", []),
                "hooks_planted": summary_data.get("hooks_planted", []),
                "hooks_resolved": summary_data.get("hooks_resolved", []),
                "word_count": word_count
            }
            
            return summary
            
        except json.JSONDecodeError:
            # 解析失败返回基础摘要
            return {
                "chapter": chapter,
                "volume": volume,
                "title": f"第{chapter}章",
                "characters_appeared": [],
                "key_events": [],
                "state_changes": [],
                "hooks_planted": [],
                "hooks_resolved": [],
                "word_count": word_count
            }