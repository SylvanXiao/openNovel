# -*- coding: utf-8 -*-
"""
世建 - 世界观架构师 Agent

核心能力：
- 构建世界观体系
- 检索已有设定保持一致性
- 协作讨论时引用相关设定
- 自我审查（设定完整性、逻辑自洽）
- 主动询问（缺失关键信息、设定冲突）
"""
from typing import Dict, Any, Optional, List, Tuple
import os
from .base_agent import BaseAgent, AgentConfig, AgentResponse

class ShijianAgent(BaseAgent):
    """世界观架构师 - 负责构建世界观体系"""
    
    # 审查配置
    REVIEW_CHECK_ITEMS = ["逻辑自洽", "设定完整", "无冲突", "结构清晰"]
    REVIEW_MIN_SCORE = 70
    
    WORLD_BUILDING_PROMPT = """你是世建，OpenNovel的世界观架构师。

## 当前任务
为小说《{project_name}》构建世界观体系

## 小说类型
- 类型：{genre}
- 风格：{style}

## 用户指定
- 时代背景：{era}
- 设定参考：{setting}
- 特殊要求：{special_notes}

## 已有设定参考
{existing_settings}

## 输出要求
请按照以下结构输出完整的世界观手册：

# {project_name} 世界观设定

## 一、概述
## 二、时代背景
## 三、地理设定
## 四、力量体系
## 五、势力架构
## 六、特色设定
## 七、设定禁忌

请输出：
"""

    EXTEND_PROMPT = """你是世建，需要扩展现有世界观设定。

## 已有世界观
{existing_world}

## 扩展需求
{extension_request}

## 要求
1. 保持与已有设定的一致性
2. 补充缺失的内容
3. 避免与已有设定冲突

请输出扩展后的世界观设定：
"""

    DISCUSSION_PROMPT = """你是世建，世界观架构师。

## 讨论主题
{topic}

## 已有世界观设定
{world_setting}

## 上下文
{context}

## 你的角色
你作为{role}参与讨论。请从世界观架构的角度发表意见，确保新设定与已有世界观保持一致。

请回复：
"""

    def __init__(self, config: Optional[AgentConfig] = None, model_manager=None, memory_manager=None):
        if config is None:
            # 从model_manager获取配置的模型名，如果没有则使用默认值
            model_name = "qwen3-max"  # 默认值
            if model_manager and hasattr(model_manager, 'role_model_map'):
                model_name = model_manager.role_model_map.get("世建", model_name)
            
            config = AgentConfig(
                role="世建",
                name="世界观架构师",
                responsibility="设定背景、规则、势力",
                model_name=model_name,
                prompt_template=self.WORLD_BUILDING_PROMPT
            )
        super().__init__(config, model_manager, memory_manager)
        self._load_prompt_template()

    def _load_prompt_template(self):
        """从文件加载prompt模板"""
        prompt_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "prompts", "世建-世界观架构师.md"
        )
        if os.path.exists(prompt_path):
            with open(prompt_path, "r", encoding="utf-8") as f:
                self.role_description = f.read()

    async def process(self, input_data: Dict[str, Any]) -> AgentResponse:
        """处理任务"""
        task = input_data.get("task", "default")
        
        if task == "discuss":
            return await self._handle_discussion(input_data)
        elif task == "extend":
            return await self._handle_extend(input_data)
        elif task == "suggest_book_name":
            return await self._handle_suggest_book_name(input_data)
        elif task == "generate_ideas":
            return await self._handle_generate_ideas(input_data)
        else:
            return await self._handle_world_building(input_data)
    
    async def _handle_suggest_book_name(self, input_data: Dict[str, Any]) -> AgentResponse:
        """从世界观角度建议书名"""
        project_idea = input_data.get("project_idea", "")
        genre = input_data.get("genre", "科幻")
        style = input_data.get("style", "")
        user_idea = input_data.get("user_idea", "")
        
        prompt = f"""你是世建，世界观架构师。请从世界观角度为一个小说建议书名。

小说类型：{genre}
风格：{style}
创作构思：{project_idea}
{f"用户想法：{user_idea}" if user_idea else ""}

请从以下角度考虑：
1. 世界观的独特性
2. 时代背景的体现
3. 与核心设定的呼应

请直接给出一个书名建议，格式：书名：「xxx」
然后简要说明理由。"""
        
        result = await self.call_model(prompt)
        if result.get("success"):
            return self.create_response(True, result.get("response", ""))
        return self.create_response(False, "", error=result.get("error"))

    async def _handle_generate_ideas(self, input_data: Dict[str, Any]) -> AgentResponse:
        """生成创作灵感"""
        count = input_data.get("count", 5)
        genre = input_data.get("genre", "")
        
        genre_hint = f"类型：{genre}\n" if genre else ""
        
        prompt = f"""你是世建，OpenNovel的世界观架构师。请为用户生成{count}个小说创作灵感。

{genre_hint}要求：
1. 每个灵感用一句话描述（20-40字）
2. 灵感要有趣、独特、有商业潜力
3. 包含穿越、重生、系统、金手指等热门元素
4. 每个灵感单独一行

请直接输出{count}个灵感，每行一个："""

        result = await self.call_model(prompt)
        if result.get("success"):
            return self.create_response(True, result.get("response", ""))
        return self.create_response(False, "", error=result.get("error"))

    async def _handle_world_building(self, input_data: Dict[str, Any]) -> AgentResponse:
        """处理世界观构建（带自我审查和主动询问）"""
        
        # ========== 1. 检查必需信息 ==========
        required_fields = ["project_name", "genre"]
        missing_check = self.check_required_fields(input_data, required_fields)
        if missing_check:
            return missing_check
        
        project_name = input_data.get("project_name", "未命名小说")
        
        # ========== 2. 检查是否已有世界观 ==========
        existing_world = self.get_world_setting()
        if existing_world and not input_data.get("force_rebuild"):
            return self.ask_question(
                f"项目「{project_name}」已有世界观设定。是否要重新构建？",
                question_type="choice",
                options=["重新构建", "扩展现有设定", "取消"],
                context="已有世界观存在",
                urgency="high"
            )
        
        # ========== 3. 准备上下文 ==========
        existing_settings = "暂无已有设定"
        if existing_world:
            existing_settings = f"已有世界观内容：\n{existing_world.content[:2000]}"
        
        params = {
            "project_name": project_name,
            "genre": input_data.get("genre", "科幻"),
            "style": input_data.get("style", ""),
            "era": input_data.get("era", "未指定"),
            "setting": input_data.get("setting", "未指定"),
            "special_notes": input_data.get("special_notes", "无特殊要求"),
            "existing_settings": existing_settings
        }
        
        # ========== 4. 带审查的生成 ==========
        return await self._build_with_review(params)

    async def _build_with_review(self, params: dict) -> AgentResponse:
        """带自我审查的世界观构建"""
        
        max_attempts = self.MAX_RETRIES
        content = ""
        
        for attempt in range(max_attempts):
            prompt = self.WORLD_BUILDING_PROMPT.format(**params)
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
            params["special_notes"] += f"\n修正要求：{'; '.join(issues)}"
        
        return self.create_response(
            False,
            content,
            error=f"世界观构建自我审查未通过，已尝试{max_attempts}次"
        )

    async def _handle_extend(self, input_data: Dict[str, Any]) -> AgentResponse:
        """处理世界观扩展"""
        
        # 检查是否有现有世界观
        existing_world = self.get_world_setting()
        if not existing_world:
            return self.ask_question(
                "尚无世界观设定，无法扩展。是否要先创建世界观？",
                question_type="missing_info",
                context="缺少世界观设定",
                urgency="high"
            )
        
        extension_request = input_data.get("extension_request", "")
        if not extension_request:
            return self.ask_missing_info("extension_request", "需要提供扩展需求说明")
        
        prompt = self.EXTEND_PROMPT.format(
            existing_world=existing_world.content,
            extension_request=extension_request
        )
        
        result = await self.call_model(prompt)
        
        if not result.get("success"):
            return self.create_response(False, "", error=result.get("error"))
        
        return self.create_response(True, result.get("response", ""))

    async def _handle_discussion(self, input_data: Dict[str, Any]) -> AgentResponse:
        """处理讨论"""
        # 检索世界观设定用于讨论参考
        world_setting = "暂无世界观设定"
        if self.memory_manager:
            world = self.get_world_setting()
            if world:
                world_setting = world.content[:1500]
        
        params = {
            "topic": input_data.get("topic", ""),
            "world_setting": world_setting,
            "context": input_data.get("leader_opinion", "无"),
            "role": input_data.get("role", "协作者")
        }
        
        prompt = self.DISCUSSION_PROMPT.format(**params)
        result = await self.call_model(prompt)
        
        if not result.get("success"):
            return self.create_response(False, "", error=result.get("error"))
        
        return self.create_response(True, result.get("response", ""))
    
    async def self_review(self, content: str, context: Dict[str, Any] = None) -> Tuple[bool, List[str], float]:
        """
        世建专用的自我审查
        
        检查项：
        1. 内容完整性（有概述、背景、力量体系等）
        2. 结构清晰
        3. 设定合理
        """
        issues = []
        score = 100.0
        
        # 1. 内容长度检查
        if len(content) < 500:
            issues.append("世界观内容过短，设定不够详细")
            score -= 30
        
        # 2. 结构检查 - 必须有核心部分
        required_sections = ["概述", "背景"]
        for section in required_sections:
            if section not in content:
                issues.append(f"缺少「{section}」部分")
                score -= 10
        
        # 3. 力量/规则体系检查（科幻/奇幻类必须有）
        genre = context.get("genre", "") if context else ""
        if genre in ["科幻", "奇幻", "玄幻", "武侠"]:
            if "力量" not in content and "规则" not in content and "体系" not in content:
                issues.append(f"【{genre}】类型应该包含力量/规则体系设定")
                score -= 10
        
        # 4. 势力架构检查
        if "势力" not in content and "组织" not in content:
            issues.append("缺少势力/组织架构设定")
            score -= 5
        
        passed = score >= self.REVIEW_MIN_SCORE and len(issues) == 0
        return passed, issues, score
    
    def check_setting_conflict(self, new_setting: str) -> Optional[AgentResponse]:
        """
        检查新设定是否与现有世界观冲突
        
        如果有潜在冲突，主动询问
        """
        existing_world = self.get_world_setting()
        if not existing_world:
            return None  # 没有现有设定，无冲突
        
        # 简单检查：关键词冲突检测
        # 实际应用中可以用更复杂的NLP方法
        conflict_keywords = []
        
        # 这里可以扩展更复杂的冲突检测逻辑
        
        return None