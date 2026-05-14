# -*- coding: utf-8 -*-
"""
情策 - 剧情策划师 Agent

核心能力：
- 规划剧情大纲
- 检索已有章节和伏笔
- 确保情节连贯性
- 伏笔埋设与回收规划
- 自我审查（情节逻辑、伏笔分布）
- 主动询问（缺失必要设定、方向选择）
"""
from typing import Dict, Any, Optional
import os
from .base_agent import BaseAgent, AgentConfig, AgentResponse

class QingceAgent(BaseAgent):
    """剧情策划师 - 负责规划剧情走向"""
    
    # 审查配置
    REVIEW_CHECK_ITEMS = ["情节逻辑", "伏笔分布", "节奏把控", "高潮设置"]
    REVIEW_MIN_SCORE = 70
    
    OUTLINE_PROMPT = """你是情策，OpenNovel的剧情策划师。

## 任务：创建小说大纲
小说：《{project_name}》
类型：{genre}
风格：{style}
目标字数：{target_words}字
每章字数：{chapter_words}字

## 卷数规划
共{volume_count}卷
卷主题：{volume_theme}

## 已有内容参考
{existing_content}

## 伏笔规划提醒
{foreshadow_hints}

{exclusion_hint}

## 输出格式要求（严格遵守）

请按以下Markdown格式输出完整大纲：

```markdown
# 《{project_name}》总大纲

## 核心设定
[一句话概括故事核心]

## 故事背景
[时代背景、世界设定简介]

## 主线剧情
[故事的主要发展脉络，100-200字]

---

## 卷册规划

### 第一卷：[卷名]（第1–XX章，约XX万字）

#### 卷概述
- 主题：[本卷核心主题]
- 字数目标：约XX万字
- 章节数：XX章

#### 卷主线
- 开端：[起始状态]
- 发展：[主要冲突]
- 高潮：[关键转折]
- 结局：[收尾状态]

#### 章节规划
第1–5章：[章节主题名]
第6–10章：[章节主题名]
...（列出本卷所有章节的规划）

### 第二卷：[卷名]（第XX–XX章，约XX万字）
...（同上格式）

---

## 伏笔规划
| 伏笔描述 | 埋设章节 | 回收章节 | 重要程度 |
|---------|---------|---------|---------|
| [伏笔1] | 第X章 | 第X章 | 高/中/低 |
| ... | ... | ... | ... |

## 关键节点
- 开篇钩子：[吸引读者的开篇设计]
- 第一个高潮：[约第X章]
- 中期转折：[约第X章]
- 最终高潮：[约第X章]
- 结局：[收尾方式]
```

**重要**：
1. 章节规划必须列出每一章的范围（如"第1–5章：xxx"格式）
2. 每卷的章节数要根据字数目标合理分配
3. 确保"第X–Y章"的范围连续且无遗漏
4. 总章节数应约等于：目标字数÷每章字数

请输出完整的大纲：
"""

    REVIEW_PROMPT = """你是情策，剧情策划师。

## 审核任务
审核第{volume}卷 第{chapter}章的情节相关内容。

## 大纲参考
{outline_context}

## 伏笔状态
{foreshadow_context}

## 章节内容
{chapter_content}

请检查：
1. 情节逻辑是否连贯
2. 情节发展是否符合大纲
3. 伏笔处理是否恰当
4. 节奏把控是否合理

请输出审核意见：
"""

    def __init__(self, config: Optional[AgentConfig] = None, model_manager=None, memory_manager=None):
        if config is None:
            # 从model_manager获取配置的模型名，如果没有则使用默认值
            model_name = "qwen3-max"  # 默认值
            if model_manager and hasattr(model_manager, 'role_model_map'):
                model_name = model_manager.role_model_map.get("情策", model_name)
            
            config = AgentConfig(
                role="情策",
                name="剧情策划师",
                responsibility="规划情节走向、伏笔、高潮",
                model_name=model_name,
                prompt_template=self.OUTLINE_PROMPT
            )
        super().__init__(config, model_manager, memory_manager)
        self._load_prompt_template()

    def _load_prompt_template(self):
        """从文件加载prompt模板"""
        prompt_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "prompts", "情策-剧情策划师.md"
        )
        if os.path.exists(prompt_path):
            with open(prompt_path, "r", encoding="utf-8") as f:
                self.role_description = f.read()

    async def process(self, input_data: Dict[str, Any]) -> AgentResponse:
        """处理任务"""
        task = input_data.get("task", "outline")
        
        if task == "discuss":
            return await self._handle_discussion(input_data)
        elif task == "review":
            return await self._handle_review(input_data)
        elif task == "suggest_book_name":
            return await self._handle_suggest_book_name(input_data)
        elif task == "finalize_book_names":
            return await self._handle_finalize_book_names(input_data)
        else:
            return await self._handle_outline(input_data)
    
    async def _handle_suggest_book_name(self, input_data: Dict[str, Any]) -> AgentResponse:
        """从剧情角度建议书名"""
        project_idea = input_data.get("project_idea", "")
        genre = input_data.get("genre", "科幻")
        style = input_data.get("style", "")
        user_idea = input_data.get("user_idea", "")
        
        prompt = f"""你是情策，剧情策划师。请从剧情角度为一个小说建议书名。

小说类型：{genre}
风格：{style}
创作构思：{project_idea}
{f"用户想法：{user_idea}" if user_idea else ""}

请从以下角度考虑：
1. 故事的核心冲突
2. 主角的目标和成长
3. 能吸引读者的悬念感

请直接给出一个书名建议，格式：书名：「xxx」
然后简要说明理由。"""
        
        result = await self.call_model(prompt)
        if result.get("success"):
            return self.create_response(True, result.get("response", ""))
        return self.create_response(False, "", error=result.get("error"))
    
    async def _handle_finalize_book_names(self, input_data: Dict[str, Any]) -> AgentResponse:
        """汇总各Agent建议，给出最终书名推荐"""
        suggestions = input_data.get("suggestions", [])
        genre = input_data.get("genre", "科幻")
        style = input_data.get("style", "")
        project_idea = input_data.get("project_idea", "")
        
        suggestions_text = "\n".join([
            f"- {s.get('agent', '未知')}：{s.get('name', '无')}（{s.get('reason', '')[:50]}）"
            for s in suggestions
        ])
        
        prompt = f"""你是情策，剧情策划师。请汇总各Agent的书名建议，给出最终推荐。

小说类型：{genre}
风格：{style}
创作构思：{project_idea}

各Agent建议：
{suggestions_text}

请综合各角度，给出3个最终推荐书名，格式：
1. 书名：「xxx」- 理由
2. 书名：「xxx」- 理由
3. 书名：「xxx」- 理由"""
        
        result = await self.call_model(prompt)
        if result.get("success"):
            return self.create_response(True, result.get("response", ""))
        return self.create_response(False, "", error=result.get("error"))

    async def _handle_outline(self, input_data: Dict[str, Any]) -> AgentResponse:
        """处理大纲规划（带自我审查和主动询问）"""
        
        # ========== 1. 检查必需信息 ==========
        required_fields = ["project_name", "target_words"]
        missing_check = self.check_required_fields(input_data, required_fields)
        if missing_check:
            return missing_check
        
        # ========== 2. 检查世界观和角色是否存在 ==========
        world = self.get_world_setting()
        if not world and not input_data.get("skip_world_check"):
            return self.ask_question(
                "尚未构建世界观设定。是否需要世建先创建世界观？",
                question_type="missing_info",
                context="缺少世界观设定",
                urgency="high"
            )
        
        all_chars = self.get_all_characters()
        if len(all_chars) == 0 and not input_data.get("skip_char_check"):
            return self.ask_question(
                "尚未设计任何角色。是否需要人设先创建主角档案？",
                question_type="missing_info",
                context="缺少角色档案",
                urgency="high"
            )
        
        # ========== 3. 准备上下文 ==========
        existing_content = "暂无已有内容"
        if self.memory_manager:
            parts = []
            
            if world:
                parts.append(f"【世界观摘要】\n{world.content[:800]}")
            
            project_summary = self.get_project_summary()
            if project_summary.get("chapter_count", 0) > 0:
                parts.append(f"【已有章节】共{project_summary['chapter_count']}章")
            
            if parts:
                existing_content = "\n\n".join(parts)
        
        foreshadow_hints = "暂无伏笔记录"
        if self.memory_manager:
            pending = self.get_pending_foreshadows()
            if pending:
                hints = [f"- {f.content}" for f in pending[:5]]
                foreshadow_hints = f"待回收伏笔：\n" + "\n".join(hints)
        
        # ========== 4. 处理排除已有内容的提示 ==========
        exclusion_hint = ""
        if input_data.get("exclude_existing") and input_data.get("excluded_content"):
            exclusion_hint = f"""## ⚠️ 重要：避免与已有作品重复

以下是你之前已经创作过的小说内容，请务必确保新大纲与这些内容**不重复**：

{input_data.get("excluded_content")}

**要求**：
- 故事背景和设定必须不同
- 核心情节和转折必须原创
- 角色发展路径要有新意
- 主题表达要有独特角度

"""
        
        params = {
            "project_name": input_data.get("project_name", "未命名小说"),
            "genre": input_data.get("genre", "科幻"),
            "style": input_data.get("style", ""),
            "target_words": input_data.get("target_words", 500000),
            "chapter_words": input_data.get("chapter_words", 3000),
            "volume_count": input_data.get("volume_count", 5),
            "volume_theme": input_data.get("volume_theme", "待定"),
            "existing_content": existing_content,
            "foreshadow_hints": foreshadow_hints,
            "exclusion_hint": exclusion_hint
        }
        
        # ========== 5. 带审查的生成 ==========
        return await self._outline_with_review(params)

    async def _outline_with_review(self, params: dict) -> AgentResponse:
        """带自我审查的大纲生成"""
        
        max_attempts = self.MAX_RETRIES
        content = ""
        
        for attempt in range(max_attempts):
            prompt = self.OUTLINE_PROMPT.format(**params)
            self.add_to_history("user", prompt)
            
            result = await self.call_model(prompt)
            
            if not result.get("success"):
                return self.create_response(False, "", error=result.get("error"))
            
            content = result.get("response", "")
            self.add_to_history("assistant", content)
            
            # ========== 自我审查 ==========
            passed, issues, score = await self.self_review(content, params)
            
            if passed:
                return self.create_response(
                    True,
                    content,
                    metadata={
                        "review_score": score,
                        "attempts": attempt + 1
                    }
                )
            
            # 重试：将问题加入上下文
            if "review_feedback" not in params:
                params["review_feedback"] = ""
            params["review_feedback"] += f"\n修正要求：{'; '.join(issues)}"
        
        return self.create_response(
            False,
            content,
            error=f"大纲规划自我审查未通过，已尝试{max_attempts}次"
        )

    async def _handle_review(self, input_data: Dict[str, Any]) -> AgentResponse:
        """处理情节审核"""
        chapter_content = input_data.get("chapter_content", "")
        
        if not chapter_content:
            return self.ask_missing_info("chapter_content", "需要提供章节内容进行情节审核")
        
        # 检索大纲
        outline_context = "暂无大纲"
        if self.memory_manager:
            outline = self.get_outline()
            if outline:
                outline_context = outline.content[:1000]
        
        # 检索伏笔状态
        foreshadow_context = "暂无伏笔记录"
        if self.memory_manager:
            pending = self.get_pending_foreshadows()
            if pending:
                foreshadow_context = "\n".join([f.content for f in pending])
        
        params = {
            "volume": input_data.get("volume", 1),
            "chapter": input_data.get("chapter", 1),
            "chapter_content": chapter_content,
            "outline_context": outline_context,
            "foreshadow_context": foreshadow_context
        }
        
        prompt = self.REVIEW_PROMPT.format(**params)
        result = await self.call_model(prompt)
        
        if not result.get("success"):
            return self.create_response(False, "", error=result.get("error"))
        
        return self.create_response(True, result.get("response", ""))
    
    async def self_review(self, content: str, context: Dict[str, Any] = None):
        """
        情策专用的自我审查
        
        检查项：
        1. 内容完整性
        2. 卷结构清晰
        3. 有明确的章节规划
        """
        issues = []
        score = 100.0
        
        # 1. 内容长度检查
        if len(content) < 500:
            issues.append("大纲内容过短，可能不够详细")
            score -= 30
        
        # 2. 卷结构检查
        volume_count = context.get("volume_count", 5) if context else 5
        if f"卷" not in content and f"第" not in content:
            issues.append("缺少明确的卷/章节结构")
            score -= 20
        
        # 3. 关键元素检查
        keywords = ["主角", "高潮", "结局", "伏笔"]
        missing_keywords = [k for k in keywords if k not in content]
        if len(missing_keywords) > 2:
            issues.append(f"缺少关键规划元素：{', '.join(missing_keywords)}")
            score -= 10
        
        passed = score >= self.REVIEW_MIN_SCORE and len(issues) == 0
        return passed, issues, score