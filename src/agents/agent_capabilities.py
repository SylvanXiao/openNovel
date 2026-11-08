# -*- coding: utf-8 -*-
"""
Agent能力扩展模块

提供自我审查、主动询问等高级能力
"""
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, field
from enum import Enum
import re
from src.utils.output_cleaner import count_effective_chars


class ResponseType(Enum):
    """响应类型"""
    CONTENT = "content"      # 正常内容
    QUESTION = "question"    # 询问用户
    REVIEW_FAILED = "review_failed"  # 自我审查未通过


@dataclass
class ReviewResult:
    """审查结果"""
    passed: bool
    score: float  # 0-100
    issues: List[str] = field(default_factory=list)
    suggestions: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "passed": self.passed,
            "score": self.score,
            "issues": self.issues,
            "suggestions": self.suggestions
        }


@dataclass
class Question:
    """询问结构"""
    question_id: str
    question_text: str
    question_type: str  # missing_info, conflict, choice, clarification
    options: List[str] = field(default_factory=list)
    context: str = ""
    urgency: str = "normal"  # low, normal, high
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "question_id": self.question_id,
            "question_text": self.question_text,
            "question_type": self.question_type,
            "options": self.options,
            "context": self.context,
            "urgency": self.urgency
        }


class SelfReviewMixin:
    """
    自我审查能力混入类
    
    让Agent在生成内容后进行自我检查，发现并修正问题
    """
    
    # 各角色的审查配置
    REVIEW_CONFIGS = {
        "笔墨": {
            "check_items": ["字数", "情节完整", "角色一致", "伏笔", "风格"],
            "min_words": 2000,
            "prompt_template": """你是笔墨的自我审查模块。

请审查以下章节内容：

## 章节内容
{content}

## 审查要求
{check_requirements}

## 审查维度
1. **字数检查**：是否达到{min_words}字？（当前{current_words}字）
2. **情节完整性**：是否有开头、发展、结尾？
3. **角色一致性**：角色行为是否符合已设定性格？
4. **伏笔处理**：是否正确处理了相关伏笔？
5. **风格一致性**：是否符合小说整体风格？

请输出JSON格式审查结果：
{{
    "passed": true/false,
    "score": 0-100,
    "issues": ["问题1", "问题2"],
    "suggestions": ["建议1", "建议2"]
}}
"""
        },
        "世建": {
            "check_items": ["逻辑自洽", "设定完整", "无冲突"],
            "prompt_template": """你是世建的自我审查模块。

请审查以下世界观设定：

## 设定内容
{content}

## 审查维度
1. **逻辑自洽**：规则体系是否自洽？
2. **设定完整**：核心设定是否完整？
3. **冲突检测**：各设定之间是否冲突？

请输出JSON格式审查结果：
{{
    "passed": true/false,
    "score": 0-100,
    "issues": ["问题1", "问题2"],
    "suggestions": ["建议1", "建议2"]
}}
"""
        },
        "人设": {
            "check_items": ["性格合理", "关系一致", "成长合理"],
            "prompt_template": """你是人设的自我审查模块。

请审查以下角色设定：

## 角色内容
{content}

## 审查维度
1. **性格合理性**：性格特点是否合理？
2. **关系一致性**：人物关系是否合理？
3. **成长弧线**：角色发展是否合理？

请输出JSON格式审查结果：
{{
    "passed": true/false,
    "score": 0-100,
    "issues": ["问题1", "问题2"],
    "suggestions": ["建议1", "建议2"]
}}
"""
        },
        "情策": {
            "check_items": ["情节逻辑", "伏笔分布", "节奏把控"],
            "prompt_template": """你是情策的自我审查模块。

请审查以下大纲/情节：

## 内容
{content}

## 审查维度
1. **情节逻辑**：情节发展是否合理？
2. **伏笔分布**：伏笔分布是否合理？
3. **节奏把控**：节奏是否合适？

请输出JSON格式审查结果：
{{
    "passed": true/false,
    "score": 0-100,
    "issues": ["问题1", "问题2"],
    "suggestions": ["建议1", "建议2"]
}}
"""
        },
        "校审": {
            "check_items": ["错别字", "病句", "标点", "格式"],
            "prompt_template": """你是校审的自我审查模块。

请审查以下内容：

## 内容
{content}

## 审查维度
1. **错别字**：是否有错别字？
2. **病句**：是否有病句？
3. **标点**：标点使用是否正确？
4. **格式**：格式是否规范？

请输出JSON格式审查结果：
{{
    "passed": true/false,
    "score": 0-100,
    "issues": ["问题1", "问题2"],
    "suggestions": ["建议1", "建议2"]
}}
"""
        }
    }
    
    def get_review_config(self) -> Dict[str, Any]:
        """获取当前角色的审查配置"""
        role = getattr(self, 'config', None)
        if role:
            role = getattr(role, 'role', '笔墨')
        else:
            role = '笔墨'
        return self.REVIEW_CONFIGS.get(role, self.REVIEW_CONFIGS["笔墨"])
    
    async def self_review(self, content: str, context: Dict[str, Any] = None) -> ReviewResult:
        """
        自我审查生成的内容
        
        Args:
            content: 待审查的内容
            context: 审查上下文（如字数要求、前文等）
            
        Returns:
            ReviewResult: 审查结果
        """
        config = self.get_review_config()
        context = context or {}
        
        # 构建审查prompt
        prompt = config["prompt_template"].format(
            content=content,
            check_requirements=", ".join(config["check_items"]),
            min_words=context.get("min_words", config.get("min_words", 2000)),
            current_words=count_effective_chars(content)
        )
        
        # 调用模型进行审查
        if hasattr(self, 'call_model'):
            result = await self.call_model(prompt)
            if result.get("success"):
                return self._parse_review_result(result.get("response", ""))
        
        # 默认通过
        return ReviewResult(passed=True, score=80.0)
    
    def _parse_review_result(self, response: str) -> ReviewResult:
        """解析审查结果"""
        import json
        
        try:
            # 尝试提取JSON
            json_match = re.search(r'\{[\s\S]*\}', response)
            if json_match:
                data = json.loads(json_match.group())
                return ReviewResult(
                    passed=data.get("passed", True),
                    score=float(data.get("score", 80)),
                    issues=data.get("issues", []),
                    suggestions=data.get("suggestions", [])
                )
        except (json.JSONDecodeError, ValueError):
            pass
        
        # 解析失败，默认通过
        return ReviewResult(passed=True, score=80.0)
    
    def quick_check_word_count(self, content: str, min_words: int = 2000) -> Tuple[bool, int]:
        """快速字数检查（无需调用模型）"""
        word_count = len(content)
        return word_count >= min_words, word_count
    
    def quick_check_structure(self, content: str) -> Tuple[bool, List[str]]:
        """快速结构检查"""
        issues = []
        
        # 检查是否有明显段落
        paragraphs = content.split('\n\n')
        if len(paragraphs) < 3:
            issues.append("段落过少，可能结构不完整")
        
        # 检查是否有对话
        if '「' not in content and '"' not in content:
            # 可能没有对话，但这不一定是问题
            pass
        
        return len(issues) == 0, issues


class ActiveInquiryMixin:
    """
    主动询问能力混入类
    
    让Agent在信息不足或遇到问题时主动向用户提问
    """
    
    # 需要询问的场景配置
    INQUIRY_SCENARIOS = {
        "missing_character": {
            "template": "找不到角色「{name}」的档案。是否需要我先为该角色创建档案？",
            "type": "missing_info",
            "urgency": "high"
        },
        "missing_world_setting": {
            "template": "缺少「{topic}」相关的世界观设定。是否需要补充？",
            "type": "missing_info",
            "urgency": "normal"
        },
        "setting_conflict": {
            "template": "发现设定冲突：{conflict_desc}。应该如何处理？",
            "type": "conflict",
            "urgency": "high"
        },
        "plot_direction": {
            "template": "当前情节有多个可能的发展方向：{options}。您倾向哪个方向？",
            "type": "choice",
            "urgency": "normal"
        },
        "unclear_instruction": {
            "template": "我对「{instruction}」的理解不太确定。能否提供更多说明？",
            "type": "clarification",
            "urgency": "normal"
        },
        "word_count_target": {
            "template": "本章目前字数{current}字，距离目标{target}字还差{diff}字。是否继续扩展？",
            "type": "choice",
            "urgency": "low"
        }
    }
    
    _question_counter = 0
    
    def _generate_question_id(self) -> str:
        """生成问题ID"""
        ActiveInquiryMixin._question_counter += 1
        return f"q_{ActiveInquiryMixin._question_counter:04d}"
    
    def check_required_info(self, required: List[str], available: Dict[str, Any]) -> List[str]:
        """
        检查必需信息是否齐全
        
        Args:
            required: 必需的字段列表
            available: 可用的信息字典
            
        Returns:
            缺失的字段列表
        """
        missing = []
        for field in required:
            if field not in available or available[field] is None or available[field] == "":
                missing.append(field)
        return missing
    
    def create_question(
        self,
        scenario: str,
        **kwargs
    ) -> Question:
        """
        创建询问
        
        Args:
            scenario: 场景类型
            **kwargs: 模板变量
            
        Returns:
            Question对象
        """
        config = self.INQUIRY_SCENARIOS.get(scenario, {
            "template": "{question}",
            "type": "clarification",
            "urgency": "normal"
        })
        
        question_text = config["template"].format(**kwargs)
        
        return Question(
            question_id=self._generate_question_id(),
            question_text=question_text,
            question_type=config["type"],
            options=kwargs.get("options", []),
            context=kwargs.get("context", ""),
            urgency=config["urgency"]
        )
    
    def ask_missing_character(self, character_name: str) -> Question:
        """询问缺失的角色档案"""
        return self.create_question(
            "missing_character",
            name=character_name
        )
    
    def ask_missing_setting(self, topic: str) -> Question:
        """询问缺失的世界观设定"""
        return self.create_question(
            "missing_world_setting",
            topic=topic
        )
    
    def ask_conflict(self, conflict_desc: str) -> Question:
        """询问设定冲突"""
        return self.create_question(
            "setting_conflict",
            conflict_desc=conflict_desc
        )
    
    def ask_plot_direction(self, options: List[str]) -> Question:
        """询问情节发展方向"""
        return self.create_question(
            "plot_direction",
            options="、".join([f"{i+1}. {opt}" for i, opt in enumerate(options)]),
            options_list=options
        )
    
    def ask_clarification(self, instruction: str) -> Question:
        """请求澄清指令"""
        return self.create_question(
            "unclear_instruction",
            instruction=instruction
        )
    
    def ask_word_count(self, current: int, target: int) -> Question:
        """询问字数问题"""
        return self.create_question(
            "word_count_target",
            current=current,
            target=target,
            diff=target - current
        )
    
    def should_ask(self, confidence: float, threshold: float = 0.7) -> bool:
        """
        判断是否应该提问
        
        Args:
            confidence: 置信度 0-1
            threshold: 阈值
            
        Returns:
            是否应该提问
        """
        return confidence < threshold


class AgentExecutor(SelfReviewMixin, ActiveInquiryMixin):
    """
    Agent执行器基类
    
    结合自我审查和主动询问能力
    """
    
    MAX_RETRIES = 3  # 最大重试次数
    
    async def execute_with_review(
        self,
        task_func,
        input_data: Dict[str, Any],
        review_enabled: bool = True,
        auto_fix: bool = True
    ) -> Tuple[bool, str, Optional[ReviewResult]]:
        """
        带自我审查的执行
        
        Args:
            task_func: 任务执行函数
            input_data: 输入数据
            review_enabled: 是否启用审查
            auto_fix: 是否自动修正
            
        Returns:
            (success, content, review_result)
        """
        content = ""
        review_result = None
        attempts = 0
        
        while attempts < self.MAX_RETRIES:
            attempts += 1
            
            # 执行任务
            result = await task_func(input_data)
            
            if not result.get("success", False):
                return False, "", None
            
            content = result.get("content", result.get("response", ""))
            
            # 如果不需要审查，直接返回
            if not review_enabled:
                return True, content, None
            
            # 自我审查
            review_result = await self.self_review(
                content, 
                context=input_data
            )
            
            if review_result.passed:
                return True, content, review_result
            
            # 审查未通过
            if not auto_fix:
                return False, content, review_result
            
            # 自动修正：将问题反馈给模型
            input_data["previous_content"] = content
            input_data["review_issues"] = review_result.issues
            input_data["review_suggestions"] = review_result.suggestions
            input_data["retry_attempt"] = attempts
        
        # 达到最大重试次数
        return False, content, review_result
    
    async def check_and_ask(
        self,
        required_info: List[str],
        available_info: Dict[str, Any]
    ) -> Optional[Question]:
        """
        检查信息完整性，缺失则返回问题
        
        Args:
            required_info: 必需的信息字段
            available_info: 可用的信息
            
        Returns:
            如果缺失则返回Question，否则返回None
        """
        missing = self.check_required_info(required_info, available_info)
        
        if missing:
            # 返回第一个缺失项的询问
            field = missing[0]
            field_names = {
                "protagonist_name": "主角名字",
                "heroine_name": "女主名字",
                "genre": "小说类型",
                "style": "风格描述",
                "target_words": "目标字数",
                "outline": "章节大纲",
                "world_info": "世界观设定"
            }
            return self.create_question(
                "missing_world_setting",
                topic=field_names.get(field, field)
            )
        
        return None
