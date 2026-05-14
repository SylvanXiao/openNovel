# -*- coding: utf-8 -*-
"""
科渊 - 科学顾问 Agent

核心能力：
- 科学设定验证
- 技术可行性分析
- 协作讨论时提供科学建议
- 检索世界观确保设定一致性
- 自我审查（验证完整性）
- 主动询问（缺少设定、发现科学问题）
"""
from typing import Dict, Any, Optional, List, Tuple
import os
from .base_agent import BaseAgent, AgentConfig, AgentResponse

class KeyuanAgent(BaseAgent):
    """科学顾问 - 负责硬核设定验证"""
    
    # 审查配置
    REVIEW_CHECK_ITEMS = ["科学原理", "逻辑自洽", "技术可行性"]
    REVIEW_MIN_SCORE = 70
    
    CONSULT_PROMPT = """你是科渊，OpenNovel的科学顾问。

## 任务
验证以下设定的科学合理性。

## 世界观背景
{world_context}

## 设定内容
{content}

## 验证要点
1. 科学原理是否正确
2. 技术逻辑是否自洽
3. 是否存在硬伤
4. 是否与已有设定冲突
5. 修改建议

请输出验证报告：
"""

    WORLDVIEW_COLLAB_PROMPT = """你是科渊，科学顾问。

## 协作任务
为世界观构建提供科学建议。

## 已有世界观
{world_setting}

## 新增内容
{content}

## 请从以下角度提供建议
1. 科技体系合理性
2. 物理法则一致性
3. 可能的科学问题
4. 改进建议

请输出：
"""

    def __init__(self, config: Optional[AgentConfig] = None, model_manager=None, memory_manager=None):
        if config is None:
            # 从model_manager获取配置的模型名，如果没有则使用默认值
            model_name = "deepseek-r1"  # 默认值
            if model_manager and hasattr(model_manager, 'role_model_map'):
                model_name = model_manager.role_model_map.get("科渊", model_name)
            
            config = AgentConfig(
                role="科渊",
                name="科学顾问",
                responsibility="硬核设定、技术可行性",
                model_name=model_name,
                prompt_template=self.CONSULT_PROMPT
            )
        super().__init__(config, model_manager, memory_manager)
        self._load_prompt_template()

    def _load_prompt_template(self):
        """从文件加载prompt模板"""
        prompt_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "prompts", "科渊-科学顾问.md"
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
        """处理科学验证（带自我审查和主动询问）"""
        
        # ========== 1. 检查必需信息 ==========
        content = input_data.get("content", "")
        if not content:
            return self.ask_missing_info("content", "需要提供待验证的设定内容")
        
        # ========== 2. 检索世界观参考 ==========
        world_context = "暂无世界观设定"
        if self.memory_manager:
            world = self.get_world_setting()
            if world:
                world_context = world.content[:1000]
        
        params = {
            "content": content,
            "world_context": world_context
        }
        
        prompt = self.CONSULT_PROMPT.format(**params)
        result = await self.call_model(prompt)
        
        if not result.get("success"):
            return self.create_response(False, "", error=result.get("error"))
        
        response_content = result.get("response", "")
        
        # ========== 3. 自我审查 ==========
        passed, issues, score = await self.self_review(response_content, {"content": content})
        
        return self.create_response(
            True,
            response_content,
            metadata={
                "review_score": score,
                "issues_found": issues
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
        科渊专用的自我审查
        
        检查验证报告是否：
        1. 有明确结论
        2. 指出了具体问题
        3. 提供了建议
        """
        issues = []
        score = 100.0
        
        # 1. 内容长度
        if len(content) < 100:
            issues.append("验证报告内容过短")
            score -= 20
        
        # 2. 是否有结论
        conclusion_keywords = ["合理", "可行", "正确", "问题", "建议", "修改"]
        if not any(kw in content for kw in conclusion_keywords):
            issues.append("验证报告缺少明确结论")
            score -= 15
        
        # 3. 是否有具体分析
        if "原理" not in content and "逻辑" not in content:
            issues.append("缺少科学原理/逻辑分析")
            score -= 10
        
        passed = score >= self.REVIEW_MIN_SCORE and len(issues) == 0
        return passed, issues, score
    
    def flag_science_issue(self, issue: str, severity: str = "warning") -> AgentResponse:
        """
        标记科学问题，主动询问如何处理
        
        Args:
            issue: 问题描述
            severity: 严重程度 (warning, error, critical)
        """
        urgency_map = {
            "warning": "normal",
            "error": "high",
            "critical": "high"
        }
        
        return self.ask_question(
            f"发现科学性问题：{issue}",
            question_type="conflict",
            context=f"严重程度: {severity}",
            urgency=urgency_map.get(severity, "normal")
        )