# -*- coding: utf-8 -*-
"""
人设 - 角色设计师 Agent

核心能力：
- 设计角色档案
- 检索已有角色保持一致性
- 设计角色关系网络
- 角色审核时检查一致性
- 自我审查（角色合理性、与已有角色不冲突）
- 主动询问（缺失必要信息、角色设定冲突）
"""
from typing import Dict, Any, Optional
import os
from .base_agent import BaseAgent, AgentConfig, AgentResponse

class RensheAgent(BaseAgent):
    """角色设计师 - 负责塑造所有角色"""
    
    # 审查配置
    REVIEW_CHECK_ITEMS = ["性格合理", "关系一致", "能力合理", "成长弧线", "与已有角色不冲突"]
    REVIEW_MIN_SCORE = 70
    
    CHARACTER_DESIGN_PROMPT = """你是人设，OpenNovel的角色设计师。

## 任务：设计角色
小说：《{project_name}》
类型：{genre}
风格：{style}

## 角色类型
{character_type}

## 角色名字
{name}

## 基础信息
{basic_info_str}

## 已有角色参考
{existing_characters}

## 世界观参考
{world_context}

请设计完整的角色档案，包括：
1. 基本信息（姓名、年龄、身份等）
2. 外貌特征
3. 性格特点（优点与缺点）
4. 背景故事
5. 能力设定
6. 核心动机
7. 人物关系
8. 成长弧线
9. 台词风格
10. 行为准则

请输出完整的角色档案（Markdown格式）：
"""

    REVIEW_PROMPT = """你是人设，角色设计师。

## 审核任务
审核第{volume}卷 第{chapter}章的角色相关内容。

## 审核类型
角色一致性检查

## 相关角色档案
{character_profiles}

## 章节内容
{chapter_content}

请检查：
1. 角色行为是否符合已设定性格
2. 角色对话是否符合其台词风格
3. 角色发展是否合理
4. 角色关系是否连贯

请输出审核意见：
"""

    def __init__(self, config: Optional[AgentConfig] = None, model_manager=None, memory_manager=None):
        if config is None:
            # 从model_manager获取配置的模型名，如果没有则使用默认值
            model_name = "qwen3-max"  # 默认值
            if model_manager and hasattr(model_manager, 'role_model_map'):
                model_name = model_manager.role_model_map.get("人设", model_name)
            
            config = AgentConfig(
                role="人设",
                name="角色设计师",
                responsibility="塑造人物、关系、成长弧线",
                model_name=model_name,
                prompt_template=self.CHARACTER_DESIGN_PROMPT
            )
        super().__init__(config, model_manager, memory_manager)
        self._load_prompt_template()

    def _load_prompt_template(self):
        """从文件加载prompt模板"""
        prompt_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "prompts", "人设-角色设计师.md"
        )
        if os.path.exists(prompt_path):
            with open(prompt_path, "r", encoding="utf-8") as f:
                self.role_description = f.read()

    async def process(self, input_data: Dict[str, Any]) -> AgentResponse:
        """处理任务"""
        task = input_data.get("task", "design")
        
        if task == "discuss":
            return await self._handle_discussion(input_data)
        elif task == "review":
            return await self._handle_review(input_data)
        elif task == "suggest_book_name":
            return await self._handle_suggest_book_name(input_data)
        else:
            return await self._handle_character_design(input_data)
    
    async def _handle_suggest_book_name(self, input_data: Dict[str, Any]) -> AgentResponse:
        """从角色角度建议书名"""
        project_idea = input_data.get("project_idea", "")
        genre = input_data.get("genre", "科幻")
        style = input_data.get("style", "")
        user_idea = input_data.get("user_idea", "")
        
        prompt = f"""你是人设，角色设计师。请从角色角度为一个小说建议书名。

小说类型：{genre}
风格：{style}
创作构思：{project_idea}
{f"用户想法：{user_idea}" if user_idea else ""}

请从以下角度考虑：
1. 主角的身份和特点
2. 角色的成长和蜕变
3. 让读者记住主角名字

请直接给出一个书名建议，格式：书名：「xxx」
然后简要说明理由。"""
        
        result = await self.call_model(prompt)
        if result.get("success"):
            return self.create_response(True, result.get("response", ""))
        return self.create_response(False, "", error=result.get("error"))

    async def _handle_character_design(self, input_data: Dict[str, Any]) -> AgentResponse:
        """处理角色设计（带自我审查和主动询问）"""
        
        # ========== 1. 检查必需信息 ==========
        required_fields = ["project_name", "name"]
        missing_check = self.check_required_fields(input_data, required_fields)
        if missing_check:
            return missing_check
        
        char_type_map = {
            "protagonist": "主角",
            "heroine": "女主角",
            "supporting": "配角",
            "antagonist": "反派"
        }
        
        name = input_data.get("name", "待定")
        character_type = input_data.get("character_type", "supporting")
        
        # ========== 2. 检查是否已存在同名角色 ==========
        existing_char = self.get_character(name)
        if existing_char:
            return self.ask_question(
                f"已存在名为「{name}」的角色档案。是否要更新现有档案？",
                question_type="conflict",
                options=["更新现有档案", "创建新档案", "取消"],
                context=f"角色名: {name}",
                urgency="high"
            )
        
        # ========== 3. 准备上下文 ==========
        basic_info = input_data.get("basic_info", {})
        basic_info_str = "\n".join([f"- {k}: {v}" for k, v in basic_info.items()]) if basic_info else "未提供"
        
        # 检索已有角色档案
        existing_characters = "暂无已有角色"
        all_chars = []
        if self.memory_manager:
            all_chars = self.get_all_characters()
            if all_chars:
                char_summaries = []
                for char in all_chars[:5]:
                    char_summaries.append(f"- {char.content[:200]}...")
                existing_characters = "已有角色档案：\n" + "\n".join(char_summaries)
        
        # 检索世界观
        world_context = "暂无世界观设定"
        if self.memory_manager:
            world = self.get_world_setting()
            if world:
                world_context = world.content[:1000]
        
        params = {
            "project_name": input_data.get("project_name", "未命名小说"),
            "genre": input_data.get("genre", "科幻"),
            "style": input_data.get("style", ""),
            "character_type": char_type_map.get(character_type, "角色"),
            "name": name,
            "basic_info_str": basic_info_str,
            "existing_characters": existing_characters,
            "world_context": world_context
        }
        
        # ========== 4. 带审查的生成 ==========
        return await self._design_with_review(params, all_chars, name)

    async def _design_with_review(self, params: dict, existing_chars: list, name: str) -> AgentResponse:
        """带自我审查的角色设计"""
        
        max_attempts = self.MAX_RETRIES
        content = ""
        
        for attempt in range(max_attempts):
            prompt = self.CHARACTER_DESIGN_PROMPT.format(**params)
            self.add_to_history("user", prompt)
            
            result = await self.call_model(prompt)
            
            if not result.get("success"):
                return self.create_response(False, "", error=result.get("error"))
            
            content = result.get("response", "")
            self.add_to_history("assistant", content)
            
            # ========== 自我审查 ==========
            passed, issues, score = await self.self_review(content, {
                "character_name": name,
                "existing_chars": existing_chars
            })
            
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
            params["basic_info_str"] += f"\n\n修正要求：\n" + "\n".join(issues)
        
        return self.create_response(
            False,
            content,
            error=f"角色设计自我审查未通过，已尝试{max_attempts}次"
        )

    async def _handle_review(self, input_data: Dict[str, Any]) -> AgentResponse:
        """处理角色审核"""
        chapter_content = input_data.get("chapter_content", "")
        
        # 检查是否有章节内容
        if not chapter_content:
            return self.ask_missing_info("chapter_content", "需要提供章节内容进行角色一致性审核")
        
        # 检索相关角色档案
        character_profiles = "暂无角色档案"
        if self.memory_manager:
            all_chars = self.get_all_characters()
            if all_chars:
                profiles = []
                for char in all_chars:
                    char_name = char.metadata.get("character_name", "")
                    if char_name and char_name in chapter_content:
                        profiles.append(f"【{char_name}】\n{char.content[:500]}")
                if profiles:
                    character_profiles = "\n\n".join(profiles)
        
        params = {
            "volume": input_data.get("volume", 1),
            "chapter": input_data.get("chapter", 1),
            "chapter_content": chapter_content,
            "character_profiles": character_profiles
        }
        
        prompt = self.REVIEW_PROMPT.format(**params)
        result = await self.call_model(prompt)
        
        if not result.get("success"):
            return self.create_response(False, "", error=result.get("error"))
        
        return self.create_response(True, result.get("response", ""))
    
    async def self_review(self, content: str, context: Dict[str, Any] = None):
        """
        人设专用的自我审查
        
        检查项：
        1. 内容完整性
        2. 角色名是否出现在档案中
        3. 基本结构是否完整
        """
        issues = []
        score = 100.0
        
        # 1. 内容长度检查
        if len(content) < 200:
            issues.append("角色档案内容过短，可能不完整")
            score -= 30
        
        # 2. 角色名检查
        char_name = context.get("character_name", "") if context else ""
        if char_name and char_name not in content:
            issues.append(f"角色名「{char_name}」未在档案中出现")
            score -= 10
        
        # 3. 基本结构检查
        required_sections = ["性格", "背景", "外貌"]
        for section in required_sections:
            if section not in content:
                issues.append(f"缺少「{section}」相关描述")
                score -= 5
        
        passed = score >= self.REVIEW_MIN_SCORE and len(issues) == 0
        return passed, issues, score