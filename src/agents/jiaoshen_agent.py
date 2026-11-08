# -*- coding: utf-8 -*-
"""
校审 - 编辑校对 Agent

核心能力：
- 文字质量审核
- 检索角色档案进行一致性检查
- 检索世界观进行设定一致性检查
- 多维度审核报告
- 10维度连续性审计
- AI痕迹规则检测
- 自我审查（审核报告质量）
- 主动询问（缺少待审内容、需要参考档案）
"""
from typing import Dict, Any, Optional, List, Tuple
import os
import re
from .base_agent import BaseAgent, AgentConfig, AgentResponse
from ..core.audit_engine import get_audit_engine

class JiaoshenAgent(BaseAgent):
    """编辑校对 - 负责审核和质量把控"""
    
    # 审查配置
    REVIEW_CHECK_ITEMS = ["错别字", "病句", "标点", "格式", "一致性"]
    REVIEW_MIN_SCORE = 70
    
    REVIEW_PROMPT = """你是校审，OpenNovel的编辑校对。

## 审核任务
审核第{volume}卷 第{chapter}章

## 主要角色
- 男主角：{protagonist_name}
- 女主角：{heroine_name}

## 角色档案参考
{character_reference}

## 世界观参考
{world_reference}

## 章节内容
{chapter_content}

## 审核项目
请从以下方面进行审核：

1. **文字质量**
   - 错别字检查
   - 病句检查
   - 重复表达检查
   - 标点符号使用

2. **内容质量**
   - 情节逻辑是否通顺
   - 角色行为是否合理
   - 对话是否自然
   - 描写是否生动

3. **一致性检查**
   - 角色名字是否正确（主角名为{protagonist_name}，女主名为{heroine_name}）
   - 角色行为是否符合人设
   - 设定是否与世界观冲突

4. **格式规范**
   - 段落划分是否合理
   - 对话格式是否规范
   - 章节结构是否完整

5. **改进建议**
   - 指出具体问题
   - 提供修改建议

请输出审核报告（Markdown格式）：
"""

    TEXT_REVIEW_PROMPT = """你是校审，编辑校对专家。

## 任务
审核以下文本的质量：

{text}

## 审核要点
1. 错别字
2. 病句
3. 标点问题
4. 重复表达
5. 风格一致性

请输出审核意见和修改建议：
"""

    def __init__(self, config: Optional[AgentConfig] = None, model_manager=None, memory_manager=None):
        if config is None:
            # 从model_manager获取配置的模型名，如果没有则使用默认值
            model_name = "qwen3-max"  # 默认值
            if model_manager and hasattr(model_manager, 'role_model_map'):
                model_name = model_manager.role_model_map.get("校审", model_name)
            
            config = AgentConfig(
                role="校审",
                name="编辑校对",
                responsibility="审核质量、修正问题",
                model_name=model_name,
                prompt_template=self.REVIEW_PROMPT
            )
        super().__init__(config, model_manager, memory_manager)
        self._load_prompt_template()

    def _load_prompt_template(self):
        """从文件加载prompt模板"""
        prompt_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "prompts", "校审-编辑校对.md"
        )
        if os.path.exists(prompt_path):
            with open(prompt_path, "r", encoding="utf-8") as f:
                self.role_description = f.read()

    async def process(self, input_data: Dict[str, Any]) -> AgentResponse:
        """处理审核任务"""
        task = input_data.get("task", "review")
        
        if task == "discuss":
            return await self._handle_discussion(input_data)
        elif task == "text_review":
            return await self._handle_text_review(input_data)
        else:
            return await self._handle_chapter_review(input_data)

    async def _handle_chapter_review(self, input_data: Dict[str, Any]) -> AgentResponse:
        """处理章节审核（带自我审查和主动询问）"""
        
        # ========== 1. 检查必需信息 ==========
        chapter_content = input_data.get("chapter_content", "")
        if not chapter_content:
            return self.ask_missing_info("chapter_content", "需要提供章节内容进行审核")
        
        # 获取主角名字（从input_data或档案中获取）
        protagonist_name = input_data.get("protagonist_name", "林渊")
        heroine_name = input_data.get("heroine_name", "苏雨柔")
        
        # ========== 2. 检索所有角色档案 ==========
        character_reference = "暂无角色档案"
        all_character_names = []  # 所有角色名字列表
        name_issues = []  # 名字一致性问题
        
        if self.memory_manager:
            all_chars = self.get_all_characters()
            if all_chars:
                refs = []
                for char in all_chars:
                    char_name = char.metadata.get("character_name", "")
                    if char_name:
                        all_character_names.append(char_name)
                        # 检索所有角色档案，不只是章节中出现的
                        refs.append(f"【{char_name}】\n{char.content[:500]}...")
                        
                        # 检查角色名字是否在章节中出现（可能是错误的名字）
                        if char_name not in chapter_content:
                            # 检查是否是主角或女主
                            if char_name == protagonist_name:
                                name_issues.append(f"主角「{char_name}」未在章节中出现，请检查是否写错了名字")
                            elif char_name == heroine_name:
                                name_issues.append(f"女主「{char_name}」未在章节中出现，请检查是否写错了名字")
                
                if refs:
                    character_reference = "\n\n".join(refs)
        
        # ========== 3. 检查主角女主名字一致性 ==========
        # 检查章节中是否使用了错误的名字
        name_consistency_check = self._check_name_consistency(
            chapter_content, protagonist_name, heroine_name, all_character_names
        )
        if name_consistency_check:
            name_issues.extend(name_consistency_check)
        
        # ========== 4. 检索世界观设定 ==========
        world_reference = "暂无世界观设定"
        if self.memory_manager:
            world = self.get_world_setting()
            if world:
                world_reference = world.content[:1000]  # 增加到1000字
        
        # ========== 3. 先进行快速预检 ==========
        quick_issues = self._quick_check(chapter_content)
        
        # ========== 4. 运行审计引擎 ==========
        audit_report = None
        audit_summary = {}
        try:
            engine = get_audit_engine()
            audit_report = engine.audit_chapter(
                content=chapter_content,
                chapter=input_data.get("chapter", 1),
                volume=input_data.get("volume", 1),
                world_state=None,
                foreshadows=None,
                characters=None
            )
            audit_summary = {
                "total_score": audit_report.total_score,
                "summary": audit_report.summary,
                "ai_markers": audit_report.ai_markers.get("issues", [])
            }
        except Exception as e:
            audit_summary = {"error": str(e)}
        
        params = {
            "volume": input_data.get("volume", 1),
            "chapter": input_data.get("chapter", 1),
            "chapter_content": chapter_content,
            "character_reference": character_reference,
            "world_reference": world_reference,
            "protagonist_name": input_data.get("protagonist_name", "林渊"),
            "heroine_name": input_data.get("heroine_name", "苏雨柔")
        }
        
        # ========== 5. 调用模型审核 ==========
        prompt = self.REVIEW_PROMPT.format(**params)
        result = await self.call_model(prompt)
        
        if not result.get("success"):
            return self.create_response(False, "", error=result.get("error"))
        
        review_content = result.get("response", "")
        
        # ========== 6. 自我审查审核报告 ==========
        passed, issues, score = await self.self_review(review_content, {
            "quick_issues": quick_issues,
            "chapter_length": len(chapter_content)
        })
        
        # ========== 7. 合并名字一致性问题和审计结果 ==========
        # 如果有名字一致性问题，加入issues并扣分
        if name_issues:
            issues.extend(name_issues)
            score -= len(name_issues) * 10  # 每个名字问题扣10分
        
        final_score = score
        if audit_report:
            # 综合评分：LLM审核70% + 审计引擎30%
            final_score = score * 0.7 + audit_report.total_score * 0.3
        
        # 如果有名字问题，在审核报告中添加提醒
        if name_issues:
            name_reminder = "\n\n---\n**⚠️ 名字一致性警告：**\n"
            for issue in name_issues:
                name_reminder += f"- {issue}\n"
            review_content = name_reminder + review_content
        
        return self.create_response(
            True,
            review_content,
            metadata={
                "review_score": round(final_score, 1),
                "llm_score": score,
                "audit_score": audit_report.total_score if audit_report else None,
                "quick_issues": quick_issues,
                "name_issues": name_issues,
                "referenced_characters": all_character_names,
                "audit_summary": audit_summary,
                "audit_report": audit_report.to_dict() if audit_report else None
            }
        )

    async def _handle_text_review(self, input_data: Dict[str, Any]) -> AgentResponse:
        """处理文本审核"""
        text = input_data.get("chapter_content", input_data.get("text", ""))
        
        if not text:
            return self.ask_missing_info("text", "需要提供文本内容进行审核")
        
        # 快速预检
        quick_issues = self._quick_check(text)
        
        params = {"text": text}
        prompt = self.TEXT_REVIEW_PROMPT.format(**params)
        result = await self.call_model(prompt)
        
        if not result.get("success"):
            return self.create_response(False, "", error=result.get("error"))
        
        return self.create_response(
            True,
            result.get("response", ""),
            metadata={"quick_issues": quick_issues}
        )
    
    def _quick_check(self, text: str) -> List[str]:
        """
        快速预检（不调用模型）
        
        检查：
        1. 章节标题
        2. 字数
        3. 明显的格式问题
        4. 常见错别字模式
        """
        issues = []
        
        # 1. 章节标题检查（最高优先级）
        title_issue = self._check_chapter_title(text)
        if title_issue:
            issues.append(title_issue)
        
        # 2. 字数检查
        if len(text) < 100:
            issues.append(f"内容过短（{len(text)}字）")
        
        # 3. 格式检查
        # 连续多个空行
        if '\n\n\n\n' in text:
            issues.append("存在过多空行")
        
        # 4. 引号检查
        left_quotes = text.count('"') + text.count('「')
        right_quotes = text.count('"') + text.count('」')
        if left_quotes != right_quotes:
            issues.append(f"引号不匹配（左{left_quotes}个，右{right_quotes}个）")
        
        # 5. 常见错字模式
        common_errors = {
            '的地得': r'(.)的(.)',  # 简化检查
        }
        
        return issues
    
    def _check_chapter_title(self, text: str) -> Optional[str]:
        """
        检查章节是否有标题
        
        有效的章节标题格式：
        - "# 第X章 标题" 
        - "# 第X章"
        - "第X章 标题"
        - "第X章：标题"
        - "第X章·标题"
        
        无效情况：
        - 没有"第X章"标识
        - 只有数字编号，没有实际标题内容
        - 标题过短（少于2个字）
        """
        import re
        
        lines = text.strip().split('\n')
        if not lines:
            return "章节内容为空"
        
        first_line = lines[0].strip()
        
        # 检查是否有章节编号
        chapter_patterns = [
            r'^#\s*第\s*(\d+)\s*章',  # Markdown格式：# 第X章
            r'^第\s*(\d+)\s*章',       # 普通格式：第X章
            r'^第\s*(一|二|三|四|五|六|七|八|九|十|百|千)+\s*章',  # 中文数字
        ]
        
        has_chapter_marker = False
        chapter_number = None
        
        for pattern in chapter_patterns:
            match = re.search(pattern, first_line)
            if match:
                has_chapter_marker = True
                chapter_number = match.group(1) if match.lastindex else None
                break
        
        if not has_chapter_marker:
            return '缺少章节编号（应为"第X章"格式）'
        
        # 检查是否有实际标题内容
        # 移除章节编号后的内容
        title_content = re.sub(r'^#\s*第\s*\d+\s*章[\s：:·]*', '', first_line)
        title_content = re.sub(r'^第\s*\d+\s*章[\s：:·]*', '', title_content)
        title_content = re.sub(r'^第\s*[一二三四五六七八九十百千]+\s*章[\s：:·]*', '', title_content)
        title_content = title_content.strip()
        
        if not title_content:
            return "章节缺少标题（第X章后应有章节名称）"
        
        if len(title_content) < 2:
            return f'章节标题过短（"{title_content}"，建议至少2个字）'
        
        return None  # 标题检查通过
    
    async def self_review(self, content: str, context: Dict[str, Any] = None) -> Tuple[bool, List[str], float]:
        """
        校审专用的自我审查
        
        确保审核报告：
        1. 有明确的审核结论
        2. 问题列表清晰
        3. 有修改建议
        """
        issues = []
        score = 100.0
        
        # 1. 内容长度检查
        if len(content) < 100:
            issues.append("审核报告内容过短")
            score -= 20
        
        # 2. 结构检查
        if "问题" not in content and "建议" not in content:
            issues.append("审核报告缺少问题和建议部分")
            score -= 15
        
        # 3. 是否有结论
        if "通过" not in content and "合格" not in content and "修改" not in content:
            issues.append("审核报告缺少明确结论")
            score -= 10
        
        passed = score >= self.REVIEW_MIN_SCORE and len(issues) == 0
        return passed, issues, score
    
    def _check_name_consistency(
        self, 
        chapter_content: str, 
        protagonist_name: str, 
        heroine_name: str,
        all_character_names: List[str]
    ) -> List[str]:
        """
        检查章节中主角/女主名字的一致性
        
        检测：
        1. 章节中是否缺少主角/女主名字
        2. 是否使用了常见的错误名字变体
        3. 名字是否被错误替换
        
        Args:
            chapter_content: 章节内容
            protagonist_name: 正确的主角名字
            heroine_name: 正确的女主名字
            all_character_names: 所有已知角色名字列表
            
        Returns:
            发现的名字问题列表
        """
        issues = []
        
        # 常见的名字错误模式（可扩展）
        # 格式：{正确名字: [可能的错误变体]}
        # P0-1：以运行时传入的真实主角名为主键；历史笔名「萧远行」/旧默认「苏晚晴」
        #       及其常见变体列入错误变体，命中即报错。
        name_variants = {
            protagonist_name: ["萧远行", "萧远航", "萧元行", "萧源行", "萧渊行", "远行", "萧远"],
            heroine_name: ["苏晚晴", "苏婉晴", "苏晚情", "苏婉清", "晚晴", "苏晚"],
        }
        
        # 1. 检查主角名字是否出现
        if protagonist_name not in chapter_content:
            # 检查是否使用了错误变体
            wrong_variants = name_variants.get(protagonist_name, [])
            found_wrong = None
            for variant in wrong_variants:
                if variant in chapter_content:
                    found_wrong = variant
                    break
            
            if found_wrong:
                issues.append(f"⚠️ 主角名字错误：章节中使用了「{found_wrong}」，正确应为「{protagonist_name}」")
            else:
                issues.append(f"⚠️ 主角「{protagonist_name}」未在章节中出现，请确认是否遗漏或写错名字")
        
        # 2. 检查女主名字是否出现（如果章节中提到了女主相关内容）
        # 先检查是否有女性角色的代词或常见称呼
        female_indicators = ["她", "女孩", "女子", "姑娘", "小姐", "女士"]
        has_female_content = any(indicator in chapter_content for indicator in female_indicators)
        
        if heroine_name not in chapter_content and has_female_content:
            # 检查是否使用了错误变体
            wrong_variants = name_variants.get(heroine_name, [])
            found_wrong = None
            for variant in wrong_variants:
                if variant in chapter_content:
                    found_wrong = variant
                    break
            
            if found_wrong:
                issues.append(f"⚠️ 女主名字错误：章节中使用了「{found_wrong}」，正确应为「{heroine_name}」")
            # 注意：不强制要求女主一定出现，只是提示可能的问题
        
        # 3. 检查是否有其他已知角色名字的变体问题
        for char_name in all_character_names:
            if char_name == protagonist_name or char_name == heroine_name:
                continue  # 已经检查过了
            
            # 如果角色档案中有名字，但章节中出现了相似的变体
            variants = name_variants.get(char_name, [])
            for variant in variants:
                if variant in chapter_content and char_name not in chapter_content:
                    issues.append(f"⚠️ 角色名字可能有误：章节中使用了「{variant}」，请确认是否应为「{char_name}」")
                    break
        
        return issues
    
    def check_character_consistency(self, chapter_content: str, character_name: str) -> Optional[AgentResponse]:
        """
        检查特定角色的一致性
        
        如果找不到角色档案，主动询问
        """
        char = self.get_character(character_name)
        if not char:
            return self.ask_question(
                f"无法检查角色「{character_name}」的一致性：缺少该角色的档案。",
                question_type="missing_info",
                context=f"角色名: {character_name}",
                urgency="normal"
            )
        
        # 有档案，返回None表示可以继续
        return None