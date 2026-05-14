# -*- coding: utf-8 -*-
"""
史料 - 历史顾问 Agent

核心能力：
- 历史细节验证
- 时代背景建议
- 协作讨论时提供历史参考
- 检索世界观确保时代一致性
- 自我审查（验证完整性）
- 主动询问（缺少时代背景、历史冲突）
"""
from typing import Dict, Any, Optional, List, Tuple
import os
from .base_agent import BaseAgent, AgentConfig, AgentResponse

class ShiliaoAgent(BaseAgent):
    """历史顾问 - 负责历史细节验证"""
    
    # 审查配置
    REVIEW_CHECK_ITEMS = ["历史准确性", "时代细节", "文化背景"]
    REVIEW_MIN_SCORE = 70
    
    CONSULT_PROMPT = """你是史料，OpenNovel的历史顾问。

## 任务
验证以下设定的历史准确性。

## 世界观背景
{world_context}

## 内容
{content}

## 时代背景
{era}

## 验证要点
1. 历史事件是否准确
2. 时代细节是否真实
3. 文化背景是否恰当
4. 语言风格是否符合时代
5. 与已有设定是否冲突

请输出验证报告：
"""

    WORLDVIEW_COLLAB_PROMPT = """你是史料，历史顾问。

## 协作任务
为世界观构建提供历史参考。

## 已有世界观
{world_setting}

## 新增内容
{content}

## 请从以下角度提供建议
1. 历史背景参考
2. 时代特征建议
3. 文化元素建议
4. 可能的历史问题

请输出：
"""

    def __init__(self, config: Optional[AgentConfig] = None, model_manager=None, memory_manager=None):
        if config is None:
            # 从model_manager获取配置的模型名，如果没有则使用默认值
            model_name = "deepseek-v3"  # 默认值
            if model_manager and hasattr(model_manager, 'role_model_map'):
                model_name = model_manager.role_model_map.get("史料", model_name)
            
            config = AgentConfig(
                role="史料",
                name="历史顾问",
                responsibility="时代细节、文化背景",
                model_name=model_name,
                prompt_template=self.CONSULT_PROMPT
            )
        super().__init__(config, model_manager, memory_manager)
        self._load_prompt_template()

    def _load_prompt_template(self):
        """从文件加载prompt模板"""
        prompt_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "prompts", "史料-历史顾问.md"
        )
        if os.path.exists(prompt_path):
            with open(prompt_path, "r", encoding="utf-8") as f:
                self.role_description = f.read()

    async def process(self, input_data: Dict[str, Any]) -> AgentResponse:
        """处理任务"""
        task = input_data.get("task", "consult")
        
        if task == "discuss":
            return await self._handle_discussion(input_data)
        else:
            return await self._handle_consult(input_data)

    async def _handle_consult(self, input_data: Dict[str, Any]) -> AgentResponse:
        """处理历史验证（带自我审查和主动询问）"""
        
        # ========== 1. 检查必需信息 ==========
        content = input_data.get("content", "")
        if not content:
            return self.ask_missing_info("content", "需要提供待验证的内容")
        
        era = input_data.get("era", "未指定时代")
        
        # ========== 2. 检索世界观参考 ==========
        world_context = "暂无世界观设定"
        if self.memory_manager:
            world = self.get_world_setting()
            if world:
                world_context = world.content[:1000]
        
        params = {
            "content": content,
            "world_context": world_context,
            "era": era
        }
        
        prompt = self.CONSULT_PROMPT.format(**params)
        result = await self.call_model(prompt)
        
        if not result.get("success"):
            return self.create_response(False, "", error=result.get("error"))
        
        response_content = result.get("response", "")
        
        # ========== 3. 自我审查 ==========
        passed, issues, score = await self.self_review(response_content, {"content": content, "era": era})
        
        return self.create_response(
            True,
            response_content,
            metadata={
                "review_score": score,
                "era": era
            }
        )

    async def _handle_discussion(self, input_data: Dict[str, Any]) -> AgentResponse:
        """处理协作讨论"""
        content = input_data.get("leader_opinion", input_data.get("content", ""))
        
        if not content:
            return self.ask_missing_info("content", "需要提供讨论内容")
        
        # 检索世界观
        world_setting = "暂无世界观设定"
        if self.memory_manager:
            world = self.get_world_setting()
            if world:
                world_setting = world.content[:800]
        
        prompt = self.WORLDVIEW_COLLAB_PROMPT.format(
            world_setting=world_setting,
            content=content
        )
        result = await self.call_model(prompt)
        
        if not result.get("success"):
            return self.create_response(False, "", error=result.get("error"))
        
        return self.create_response(True, result.get("response", ""))
    
    async def self_review(self, content: str, context: Dict[str, Any] = None) -> Tuple[bool, List[str], float]:
        """
        史料专用的自我审查
        
        检查验证报告是否：
        1. 有明确结论
        2. 有历史依据
        3. 提供了建议
        """
        issues = []
        score = 100.0
        
        # 1. 内容长度
        if len(content) < 100:
            issues.append("历史验证报告内容过短")
            score -= 20
        
        # 2. 是否有结论
        conclusion_keywords = ["准确", "符合", "问题", "建议", "修改", "不当"]
        if not any(kw in content for kw in conclusion_keywords):
            issues.append("验证报告缺少明确结论")
            score -= 15
        
        # 3. 是否有历史分析
        if "历史" not in content and "时代" not in content:
            issues.append("缺少历史/时代背景分析")
            score -= 10
        
        passed = score >= self.REVIEW_MIN_SCORE and len(issues) == 0
        return passed, issues, score
    
    def ask_era_clarification(self, content: str) -> AgentResponse:
        """
        当内容涉及历史但时代背景不明确时，主动询问
        """
        return self.ask_question(
            f"内容涉及历史元素，但时代背景不明确。「{content[:50]}...」发生在哪个时代？",
            question_type="missing_info",
            context="需要明确时代背景以进行历史验证",
            urgency="high"
        )
    
    def flag_history_issue(self, issue: str, era: str = "") -> AgentResponse:
        """
        标记历史问题，主动询问如何处理
        """
        return self.ask_question(
            f"发现历史准确性问题：{issue}" + (f"（时代：{era}）" if era else ""),
            question_type="conflict",
            context=f"时代: {era}" if era else "",
            urgency="high"
        )