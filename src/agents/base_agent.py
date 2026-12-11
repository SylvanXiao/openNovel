# -*- coding: utf-8 -*-
"""
Agent基类 - 所有创作Agent的基础

提供：
- 模型调用能力
- 记忆检索能力
- 工具调用能力
- Agent协作能力
- 工作记忆管理
- 对话历史管理
- 自我审查能力
- 主动询问能力
- 状态持久化
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List, Tuple, TYPE_CHECKING
from dataclasses import dataclass
from datetime import datetime
from contextvars import ContextVar
import uuid
import asyncio

_request_memory_ctx: ContextVar[Optional["MemoryManager"]] = ContextVar(
    "opennovel_request_memory_manager", default=None
)


def set_request_memory_manager(memory_manager: "MemoryManager | None"):
    """为当前请求绑定 Agent 记忆管理器，返回可用于 reset 的 token。"""
    return _request_memory_ctx.set(memory_manager)


def reset_request_memory_manager(token) -> None:
    """请求边界清理：把记忆上下文恢复到绑定前，避免跨请求残留。"""
    _request_memory_ctx.reset(token)


if TYPE_CHECKING:
    from ..core.memory_manager import MemoryManager, MemoryItem, WorkingMemory
    from ..tools.tool_base import ToolRegistry, ToolResult
    from .agent_registry import AgentRegistry, AgentMessage, DelegationResult

# 工具上下文键名
TOOL_CONTEXT_MEMORY = "memory_manager"
TOOL_CONTEXT_PROJECT = "project_dir"
TOOL_CONTEXT_TRACKING = "tracking_manager"

@dataclass
class AgentConfig:
    """Agent配置"""
    role: str
    name: str
    responsibility: str
    model_name: str = "glm-5"
    prompt_template: str = ""
    enabled_tools: Optional[List[str]] = None  # 启用的工具列表，None表示使用默认工具
    
    def __post_init__(self):
        if self.enabled_tools is None:
            self.enabled_tools = []

@dataclass
class AgentResponse:
    """Agent响应"""
    success: bool
    content: str
    error: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    needs_input: bool = False  # 是否需要用户输入
    question: Any = None  # Question对象（如果需要询问）
    review_result: Any = None  # ReviewResult对象（如果进行了审查）
    tool_calls: Optional[List[Dict[str, Any]]] = None  # 工具调用记录
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}
        if self.tool_calls is None:
            self.tool_calls = []

class BaseAgent(ABC):
    """
    Agent基类
    
    所有创作Agent的父类，提供统一的能力接口。
    
    能力：
    - 模型调用：call_model()
    - 记忆检索：recall(), get_character(), get_world_setting(), etc.
    - 工具调用：call_tool(), get_available_tools()
    - 工作记忆：start_task(), add_context(), end_task()
    - 对话历史：add_to_history(), get_history()
    - 自我审查：self_review(), execute_with_review()
    - 主动询问：ask_question(), ask_missing_info()
    """
    
    # 各Agent可覆盖的审查配置
    REVIEW_CHECK_ITEMS = ["内容质量"]
    REVIEW_MIN_SCORE = 70
    MAX_RETRIES = 3
    
    def __init__(
        self, 
        config: AgentConfig, 
        model_manager=None,
        memory_manager: "MemoryManager" = None,
        tool_registry: "ToolRegistry" = None
    ):
        self.config = config
        self.model_manager = model_manager
        self._memory_manager = memory_manager
        self.tool_registry = tool_registry
        self.conversation_history: List[Dict[str, str]] = []
        self._current_task_id: Optional[str] = None
        self._tool_call_log: List[Dict[str, Any]] = []  # 工具调用日志
        self.role_description: str = ""  # 从 Markdown prompt 文件加载的角色描述
        
        # 初始化工具注册中心（如果未提供）
        if self.tool_registry is None:
            self._init_default_tools()
    
    @property
    def memory_manager(self) -> Optional["MemoryManager"]:
        """优先返回当前请求绑定的项目记忆，避免多用户并发串扰。"""
        request_value = _request_memory_ctx.get()
        return request_value if request_value is not None else self._memory_manager

    @memory_manager.setter
    def memory_manager(self, value: Optional["MemoryManager"]) -> None:
        self._memory_manager = value

    # ========== 抽象方法 ==========

    @abstractmethod
    async def process(self, input_data: Dict[str, Any]) -> AgentResponse:
        """处理任务（子类必须实现）"""
        pass
    
    # ========== 模型调用 ==========
    
    def build_prompt(self, template: str, **kwargs) -> str:
        """构建prompt"""
        return template.format(**kwargs)
    
    def _build_full_prompt(self, task_prompt: str) -> str:
        """
        构建完整prompt，将角色描述与任务prompt合并
        
        解决：prompts/ 下的 Markdown 文件加载后从未注入 LLM 调用的问题。
        将 role_description（从 Markdown 文件加载）作为系统上下文前置到任务 prompt。
        """
        if hasattr(self, 'role_description') and self.role_description:
            return f"""## 角色设定（你的身份和行为准则）
{self.role_description}

---

## 当前任务
{task_prompt}"""
        return task_prompt
    
    async def call_model(self, prompt: str, **kwargs) -> Dict[str, Any]:
        """调用模型（自动注入角色描述）"""
        full_prompt = self._build_full_prompt(prompt)
        if self.model_manager:
            return await self.model_manager.call_model(
                self.config.model_name, 
                full_prompt,
                **kwargs
            )
        return {"success": False, "error": "No model manager configured"}

    async def call_model_stream(self, prompt: str, **kwargs):
        """
        流式调用模型（自动注入角色描述）

        异步生成器，产出事件字典：
        - {"type": "delta", "content": 文本增量}
        - {"type": "done", ...} / {"type": "error", ...}
        """
        full_prompt = self._build_full_prompt(prompt)
        if self.model_manager:
            async for event in self.model_manager.call_model_stream(
                self.config.model_name,
                full_prompt,
                **kwargs
            ):
                yield event
            return
        yield {"type": "error", "error": "No model manager configured"}
    
    def create_response(
        self, 
        success: bool, 
        content: str, 
        error: str = None,
        metadata: Dict[str, Any] = None
    ) -> AgentResponse:
        """创建响应"""
        return AgentResponse(
            success=success, 
            content=content, 
            error=error,
            metadata=metadata
        )
    
    # ========== 对话处理 ==========
    
    async def _handle_discussion(self, input_data: Dict[str, Any]) -> AgentResponse:
        """
        默认的对话处理方法
        
        所有 Agent 都可以通过此方法响应用户对话
        子类可以覆盖此方法以提供更专业的对话处理
        """
        # 获取话题
        topic = input_data.get("topic", "")
        project_name = input_data.get("project_name", "未命名小说")
        genre = input_data.get("genre", "科幻")
        style = input_data.get("style", "")
        
        # 检索相关记忆
        context_parts = []
        
        # 获取世界观设定
        if self.memory_manager:
            world = self.get_world_setting()
            if world:
                context_parts.append(f"【世界观参考】\n{world.content[:1000]}")
            
            # 获取相关角色
            all_chars = self.get_all_characters()
            if all_chars:
                char_names = [c.source for c in all_chars[:3]]
                context_parts.append(f"【已有角色】{', '.join(char_names)}")
        
        context = "\n\n".join(context_parts) if context_parts else "暂无相关设定"
        
        # 构建对话历史（最近10轮）
        history_text = ""
        if self.conversation_history:
            recent_history = self.conversation_history[-10:]
            history_lines = []
            for h in recent_history:
                role_label = "用户" if h["role"] == "user" else "你"
                history_lines.append(f"{role_label}：{h['content']}")
            history_text = f"\n## 对话历史\n" + "\n".join(history_lines)
        
        # 构建对话提示
        prompt = f"""你是{self.config.role}，{self.config.name}。

## 你的职责
{self.config.responsibility}

## 当前项目
小说：《{project_name}》
类型：{genre}
风格：{style}

## 相关设定参考
{context}
{history_text}

## 用户消息
{topic}

请根据你的职责和专业领域，以{self.config.role}的身份回复用户。回复要专业、有帮助，体现你的角色特点。记住之前的对话内容，保持连贯性。"""

        result = await self.call_model(prompt)
        
        if result.get("success"):
            # 保存到对话历史
            self.add_to_history("user", topic)
            self.add_to_history("assistant", result.get("response", ""))
            return self.create_response(True, result.get("response", ""))
        return self.create_response(False, "", error=result.get("error"))
    
    # ========== 对话历史 ==========
    
    def add_to_history(self, role: str, content: str) -> None:
        """添加对话历史"""
        self.conversation_history.append({"role": role, "content": content})
    
    def get_history(self, last_n: int = None) -> List[Dict[str, str]]:
        """获取对话历史"""
        if last_n:
            return self.conversation_history[-last_n:]
        return self.conversation_history
    
    def clear_history(self) -> None:
        """清除对话历史"""
        self.conversation_history = []
    
    # ========== 记忆检索 ==========
    
    def recall(self, query: str, context: Dict[str, Any] = None) -> List["MemoryItem"]:
        """
        智能召回 - 根据查询自动检索相关记忆
        
        这是最常用的记忆检索方法，Agent应该优先使用此方法。
        
        Args:
            query: 查询描述
            context: 额外上下文（如当前卷号、章节号）
            
        Returns:
            相关记忆项列表
            
        Example:
            memories = self.recall("主角的性格特点和成长经历")
            for m in memories:
                print(f"[{m.source}]: {m.content[:100]}")
        """
        if not self.memory_manager:
            return []
        return self.memory_manager.recall(query, context)
    
    def get_character(self, name: str) -> Optional["MemoryItem"]:
        """获取角色档案"""
        if not self.memory_manager:
            return None
        return self.memory_manager.get_character(name)
    
    def get_all_characters(self) -> List["MemoryItem"]:
        """获取所有角色档案"""
        if not self.memory_manager:
            return []
        return self.memory_manager.get_all_characters()
    
    def get_world_setting(self, topic: str = None) -> Optional["MemoryItem"]:
        """获取世界观设定"""
        if not self.memory_manager:
            return None
        return self.memory_manager.get_world_setting(topic)
    
    def get_outline(self, volume: int = None) -> Optional["MemoryItem"]:
        """获取大纲"""
        if not self.memory_manager:
            return None
        return self.memory_manager.get_outline(volume)
    
    def get_chapter(self, volume: int, chapter: int) -> Optional["MemoryItem"]:
        """获取特定章节"""
        if not self.memory_manager:
            return None
        return self.memory_manager.get_chapter(volume, chapter)
    
    def get_recent_chapters(self, count: int = 3, before_volume: int = None, before_chapter: int = None) -> List["MemoryItem"]:
        """获取最近的章节"""
        if not self.memory_manager:
            return []
        return self.memory_manager.get_recent_chapters(count, before_volume, before_chapter)
    
    def get_pending_foreshadows(self) -> List["MemoryItem"]:
        """获取待回收的伏笔"""
        if not self.memory_manager:
            return []
        return self.memory_manager.get_pending_foreshadows()
    
    def search(self, query: str, max_results: int = 5) -> List["MemoryItem"]:
        """关键词搜索"""
        if not self.memory_manager:
            return []
        return self.memory_manager.search(query, max_results)
    
    # ========== 工具调用能力 ==========
    
    def _init_default_tools(self) -> None:
        """
        初始化默认工具集
        
        如果没有外部提供tool_registry，创建一个默认的实例
        """
        from ..tools.tool_base import ToolRegistry
        
        self.tool_registry = ToolRegistry()
        
        # 构建工具上下文
        context = {
            TOOL_CONTEXT_MEMORY: self.memory_manager,
            TOOL_CONTEXT_PROJECT: getattr(self.memory_manager, 'project_dir', None) if self.memory_manager else None,
            TOOL_CONTEXT_TRACKING: getattr(self.memory_manager, 'tracking_manager', None) if self.memory_manager else None,
        }
        
        # 注册默认工具
        self.tool_registry.register_defaults(context)
    
    def set_tool_registry(self, tool_registry: "ToolRegistry") -> None:
        """设置工具注册中心"""
        self.tool_registry = tool_registry
    
    def get_available_tools(self) -> List[Dict[str, Any]]:
        """
        获取可用工具列表
        
        Returns:
            工具schema列表
        """
        if not self.tool_registry:
            return []
        return self.tool_registry.list_tools()
    
    def get_tool_schema(self, tool_name: str) -> Optional[Dict[str, Any]]:
        """
        获取特定工具的schema
        
        Args:
            tool_name: 工具名称
            
        Returns:
            工具schema或None
        """
        if not self.tool_registry:
            return None
        tool = self.tool_registry.get(tool_name)
        return tool.get_schema() if tool else None
    
    async def call_tool(self, tool_name: str, **kwargs) -> "ToolResult":
        """
        调用工具
        
        Args:
            tool_name: 工具名称
            **kwargs: 工具参数
            
        Returns:
            ToolResult: 工具执行结果
            
        Example:
            result = await self.call_tool("get_character", name="主角")
            if result.success:
                print(result.data)
        """
        if not self.tool_registry:
            from ..tools.tool_base import ToolResult
            return ToolResult(
                success=False,
                error="工具注册中心未初始化"
            )
        
        # 记录调用
        call_record = {
            "tool": tool_name,
            "params": kwargs,
            "timestamp": uuid.uuid4().hex[:8]
        }
        
        result = await self.tool_registry.call(tool_name, **kwargs)
        
        # 记录结果
        call_record["success"] = result.success
        call_record["error"] = result.error
        self._tool_call_log.append(call_record)
        
        return result
    
    async def call_tools_batch(self, calls: List[Dict[str, Any]]) -> List["ToolResult"]:
        """
        批量调用工具
        
        Args:
            calls: 调用列表 [{"tool": "tool_name", "params": {...}}, ...]
            
        Returns:
            结果列表
        """
        import asyncio
        tasks = []
        for call in calls:
            tool_name = call.get("tool")
            params = call.get("params", {})
            tasks.append(self.call_tool(tool_name, **params))
        
        return await asyncio.gather(*tasks)
    
    def get_tool_call_log(self) -> List[Dict[str, Any]]:
        """获取工具调用日志"""
        return self._tool_call_log.copy()
    
    def clear_tool_call_log(self) -> None:
        """清除工具调用日志"""
        self._tool_call_log.clear()
    
    # ========== 工具快捷方法 ==========
    # 这些方法提供了更便捷的工具调用接口
    
    async def tool_recall(self, query: str, max_results: int = 5) -> List[Dict[str, Any]]:
        """
        使用工具进行智能检索
        
        Args:
            query: 检索查询
            max_results: 最大结果数
            
        Returns:
            检索结果列表
        """
        result = await self.call_tool("recall", query=query, max_results=max_results)
        return result.data if result.success else []
    
    async def tool_get_character(self, name: str) -> Optional[Dict[str, Any]]:
        """使用工具获取角色档案"""
        result = await self.call_tool("get_character", name=name)
        return result.data if result.success else None
    
    async def tool_get_recent_chapters(self, count: int = 3) -> List[Dict[str, Any]]:
        """使用工具获取最近章节"""
        result = await self.call_tool("get_recent_chapters", count=count)
        return result.data if result.success else []
    
    async def tool_check_book_name(self, book_name: str) -> Dict[str, Any]:
        """使用工具检查书名唯一性"""
        result = await self.call_tool("check_book_name", book_name=book_name)
        return result.data if result.success else {"is_unique": None, "error": result.error}
    
    async def tool_save_chapter(
        self, 
        volume: int, 
        chapter: int, 
        content: str,
        title: str = None
    ) -> Dict[str, Any]:
        """使用工具保存章节"""
        result = await self.call_tool(
            "save_chapter", 
            volume=volume, 
            chapter=chapter, 
            content=content,
            title=title
        )
        return result.data if result.success else {"error": result.error}
    
    async def tool_update_foreshadow(
        self,
        action: str,
        foreshadow_id: str = None,
        description: str = None,
        chapter: int = None
    ) -> Dict[str, Any]:
        """使用工具管理伏笔"""
        params = {"action": action}
        if foreshadow_id:
            params["foreshadow_id"] = foreshadow_id
        if description:
            params["description"] = description
        if chapter:
            params["chapter"] = chapter
        
        result = await self.call_tool("update_foreshadow", **params)
        return result.data if result.success else {"error": result.error}
    
    async def tool_get_pending_foreshadows(self) -> List[Dict[str, Any]]:
        """使用工具获取待回收伏笔"""
        result = await self.call_tool("get_foreshadows", status="pending")
        return result.data if result.success else []
    
    # ========== 工作记忆 ==========
    
    def start_task(self, task_type: str, context: Dict[str, Any] = None) -> str:
        """
        开始新任务，创建工作记忆
        
        Args:
            task_type: 任务类型 (write_chapter, design_character, etc.)
            context: 初始上下文
            
        Returns:
            任务ID
        """
        if not self.memory_manager:
            return ""
        
        self._current_task_id = f"{self.config.role}_{uuid.uuid4().hex[:8]}"
        self.memory_manager.create_working_memory(
            task_id=self._current_task_id,
            task_type=task_type,
            context=context
        )
        return self._current_task_id
    
    def add_context(self, source: str, content: str, relevance: float = 0.8) -> None:
        """
        向当前工作记忆添加上下文
        
        Args:
            source: 来源描述
            content: 内容
            relevance: 相关度
        """
        if not self.memory_manager or not self._current_task_id:
            return
        
        from ..core.memory_manager import MemoryItem
        item = MemoryItem(
            source=source,
            content=content,
            relevance=relevance
        )
        self.memory_manager.add_to_working_memory(self._current_task_id, item)
    
    def auto_recall_for_task(self, task_context: Dict[str, Any]) -> str:
        """
        根据任务上下文自动检索相关信息，添加到工作记忆
        
        Args:
            task_context: 任务上下文，包含如：
                - character_names: 涉及的角色名列表
                - volume, chapter: 当前章节
                - topic: 主题关键词
                
        Returns:
            组合后的上下文摘要
        """
        if not self.memory_manager:
            return ""
        
        # 检索角色档案
        for name in task_context.get("character_names", []):
            char = self.get_character(name)
            if char:
                self.add_context(char.source, char.content, char.relevance)
        
        # 检索世界观
        if task_context.get("topic"):
            world = self.get_world_setting(task_context["topic"])
            if world:
                self.add_context(world.source, world.content, world.relevance)
        
        # 检索大纲
        volume = task_context.get("volume")
        if volume:
            outline = self.get_outline(volume)
            if outline:
                self.add_context(outline.source, outline.content, outline.relevance)
        
        # 检索最近章节
        recent = self.get_recent_chapters(
            count=2,
            before_volume=volume,
            before_chapter=task_context.get("chapter")
        )
        for chapter in recent:
            self.add_context(chapter.source, chapter.content, chapter.relevance)
        
        # 检索待回收伏笔
        for f in self.get_pending_foreshadows():
            self.add_context(f.source, f.content, f.relevance)
        
        # 返回组合上下文
        working_memory = self.memory_manager.get_working_memory(self._current_task_id)
        if working_memory:
            return working_memory.get_context_summary()
        return ""
    
    def end_task(self) -> Optional["WorkingMemory"]:
        """
        结束当前任务，返回工作记忆
        
        Returns:
            工作记忆对象
        """
        if not self.memory_manager or not self._current_task_id:
            return None
        
        memory = self.memory_manager.get_working_memory(self._current_task_id)
        self._current_task_id = None
        return memory
    
    # ========== 工具方法 ==========
    
    def set_memory_manager(self, memory_manager: "MemoryManager") -> None:
        """设置记忆管理器，并更新工具上下文"""
        self.memory_manager = memory_manager
        
        # 更新工具注册中心的上下文
        if self.tool_registry:
            self._update_tool_context()
    
    def _update_tool_context(self) -> None:
        """更新工具的上下文"""
        if not self.tool_registry:
            return
        
        # 构建新的上下文
        context = {
            TOOL_CONTEXT_MEMORY: self.memory_manager,
            TOOL_CONTEXT_PROJECT: getattr(self.memory_manager, 'project_dir', None) if self.memory_manager else None,
            TOOL_CONTEXT_TRACKING: getattr(self.memory_manager, 'tracking_manager', None) if self.memory_manager else None,
        }
        
        # 更新每个工具的上下文
        for tool in self.tool_registry._tools.values():
            tool.context.update(context)
    
    def get_project_summary(self) -> Dict[str, Any]:
        """获取项目摘要"""
        if not self.memory_manager:
            return {}
        return self.memory_manager.get_project_summary()
    
    # ========== 自我审查能力 ==========
    
    async def self_review(self, content: str, context: Dict[str, Any] = None) -> Tuple[bool, List[str], float]:
        """
        自我审查生成的内容
        
        Args:
            content: 待审查的内容
            context: 审查上下文
            
        Returns:
            (passed, issues, score)
        """
        from .agent_capabilities import ReviewResult
        
        # 默认实现：简单的规则检查
        issues = []
        score = 100.0
        
        # 1. 字数检查
        min_words = context.get("min_words", 2000) if context else 2000
        word_count = len(content)
        if word_count < min_words:
            issues.append(f"字数不足：当前{word_count}字，要求{min_words}字")
            score -= 20
        
        # 2. 结构检查
        paragraphs = content.split('\n\n')
        if len(paragraphs) < 3:
            issues.append("段落过少，可能结构不完整")
            score -= 10
        
        # 3. 空内容检查
        if not content.strip():
            issues.append("内容为空")
            return False, issues, 0
        
        passed = score >= self.REVIEW_MIN_SCORE and len(issues) == 0
        return passed, issues, score
    
    async def deep_review(self, content: str, context: Dict[str, Any] = None) -> "ReviewResult":
        """
        深度审查（调用模型）
        
        需要消耗额外的模型调用，适用于重要内容。
        """
        from .agent_capabilities import SelfReviewMixin
        
        # 创建临时审查器
        reviewer = SelfReviewMixin()
        reviewer.config = self.config
        reviewer.call_model = self.call_model
        
        return await reviewer.self_review(content, context)
    
    # ========== 主动询问能力 ==========
    
    _question_counter = 0
    
    def _gen_question_id(self) -> str:
        """生成问题ID"""
        BaseAgent._question_counter += 1
        return f"q_{BaseAgent._question_counter:04d}"
    
    def ask_question(
        self, 
        question_text: str, 
        question_type: str = "clarification",
        options: List[str] = None,
        context: str = "",
        urgency: str = "normal"
    ) -> AgentResponse:
        """
        主动询问用户
        
        Args:
            question_text: 问题文本
            question_type: 问题类型 (missing_info, conflict, choice, clarification)
            options: 可选项列表（如果是选择题）
            context: 问题上下文
            urgency: 紧急程度 (low, normal, high)
            
        Returns:
            AgentResponse (needs_input=True)
        """
        from .agent_capabilities import Question
        
        question = Question(
            question_id=self._gen_question_id(),
            question_text=question_text,
            question_type=question_type,
            options=options or [],
            context=context,
            urgency=urgency
        )
        
        return AgentResponse(
            success=True,
            content="",
            needs_input=True,
            question=question,
            metadata={"question_id": question.question_id}
        )
    
    def ask_missing_info(self, field_name: str, description: str = None) -> AgentResponse:
        """询问缺失信息"""
        desc = description or f"缺少{field_name}"
        return self.ask_question(
            f"缺少必要信息：{field_name}。{desc if description else ''}请提供相关信息。",
            question_type="missing_info",
            urgency="high"
        )
    
    def ask_character_missing(self, character_name: str) -> AgentResponse:
        """询问缺失的角色档案"""
        return self.ask_question(
            f"找不到角色「{character_name}」的档案。是否需要我先为该角色创建档案？",
            question_type="missing_info",
            context=f"角色名: {character_name}",
            urgency="high"
        )
    
    def ask_conflict(self, conflict_desc: str, option_a: str = None, option_b: str = None) -> AgentResponse:
        """询问设定冲突"""
        options = []
        if option_a:
            options.append(option_a)
        if option_b:
            options.append(option_b)
        
        return self.ask_question(
            f"发现设定冲突：{conflict_desc}。应该如何处理？",
            question_type="conflict",
            options=options,
            urgency="high"
        )
    
    def ask_choice(self, question: str, options: List[str]) -> AgentResponse:
        """询问选择"""
        options_text = "、".join([f"{i+1}. {opt}" for i, opt in enumerate(options)])
        return self.ask_question(
            f"{question}\n选项：{options_text}",
            question_type="choice",
            options=options,
            urgency="normal"
        )
    
    def check_required_fields(self, data: Dict[str, Any], required: List[str]) -> Optional[AgentResponse]:
        """
        检查必需字段，缺失则返回询问响应
        
        Args:
            data: 数据字典
            required: 必需字段列表
            
        Returns:
            如果缺失返回询问响应，否则返回None
        """
        for field in required:
            if field not in data or data[field] is None or data[field] == "":
                return self.ask_missing_info(field)
        return None
    
    # ========== 带审查的执行 ==========
    
    async def execute_with_review(
        self,
        task_func,
        input_data: Dict[str, Any],
        auto_fix: bool = True
    ) -> AgentResponse:
        """
        带自我审查的执行
        
        Args:
            task_func: 任务执行函数（异步）
            input_data: 输入数据
            auto_fix: 是否自动修正
            
        Returns:
            AgentResponse
        """
        content = ""
        attempts = 0
        
        while attempts < self.MAX_RETRIES:
            attempts += 1
            
            # 执行任务
            result = await task_func(input_data)
            
            # 如果返回了询问，直接返回
            if isinstance(result, AgentResponse) and result.needs_input:
                return result
            
            # 提取内容
            if isinstance(result, AgentResponse):
                if not result.success:
                    return result
                content = result.content
            elif isinstance(result, dict):
                if not result.get("success"):
                    return AgentResponse(
                        success=False,
                        content="",
                        error=result.get("error", "任务执行失败")
                    )
                content = result.get("content", result.get("response", ""))
            
            # 自我审查
            passed, issues, score = await self.self_review(content, input_data)
            
            if passed:
                return AgentResponse(
                    success=True,
                    content=content,
                    metadata={"review_score": score, "attempts": attempts}
                )
            
            # 审查未通过，尝试自动修正
            if not auto_fix or attempts >= self.MAX_RETRIES:
                return AgentResponse(
                    success=False,
                    content=content,
                    error=f"自我审查未通过（分数：{score}）",
                    metadata={"issues": issues, "review_score": score}
                )
            
            # 将问题反馈，准备重试
            input_data = input_data.copy()
            input_data["previous_content"] = content
            input_data["review_issues"] = issues
            input_data["retry_attempt"] = attempts
        
        return AgentResponse(
            success=False,
            content=content,
            error="达到最大重试次数"
        )
    
    # ========== Agent协作能力 ==========
    
    _agent_registry = None  # 类级别变量，存储注册中心引用
    
    @classmethod
    def set_registry(cls, registry: "AgentRegistry") -> None:
        """设置Agent注册中心（类级别）"""
        cls._agent_registry = registry
    
    def get_registry(self) -> Optional["AgentRegistry"]:
        """获取Agent注册中心"""
        return self._agent_registry
    
    async def delegate_to(
        self, 
        target_role: str, 
        task: Dict[str, Any],
        timeout: float = 300.0
    ) -> "DelegationResult":
        """
        委托任务给其他Agent
        
        Args:
            target_role: 目标Agent角色
            task: 任务数据
            timeout: 超时时间
            
        Returns:
            DelegationResult: 委托结果
            
        Example:
            # 笔墨委托世建获取世界观
            result = await self.delegate_to("世建", {"task": "get_world", "topic": "力量体系"})
            if result.success:
                world_setting = result.response.content
        """
        from .agent_registry import DelegationResult
        
        registry = self.get_registry()
        if not registry:
            return DelegationResult(
                success=False,
                error="Agent注册中心未设置",
                delegated_to=target_role
            )
        
        return await registry.delegate(target_role, task, timeout)
    
    async def delegate_parallel(
        self,
        targets: List[str],
        task: Dict[str, Any]
    ) -> Dict[str, "DelegationResult"]:
        """
        并行委托给多个Agent
        
        Args:
            targets: 目标Agent列表
            task: 任务数据
        """
        registry = self.get_registry()
        if not registry:
            from .agent_registry import DelegationResult
            return {role: DelegationResult(success=False, error="注册中心未设置") for role in targets}
        
        return await registry.delegate_parallel(targets, task)
    
    async def send_message(
        self,
        to_agent: str,
        content: Any,
        message_type: str = "notification",
        wait_for_response: bool = False,
        timeout: float = 60.0
    ) -> Optional["AgentMessage"]:
        """
        发送消息给其他Agent
        
        Args:
            to_agent: 目标Agent（"*" 表示广播）
            content: 消息内容
            message_type: 消息类型
            wait_for_response: 是否等待响应
            timeout: 等待超时
        """
        from .agent_registry import AgentMessage, MessageType
        
        message = AgentMessage(
            message_id=f"msg_{uuid.uuid4().hex[:8]}",
            from_agent=self.config.role,
            to_agent=to_agent,
            message_type=MessageType(message_type),
            content=content
        )
        
        registry = self.get_registry()
        if not registry:
            return None
        
        return await registry.send_message(message, wait_for_response, timeout)
    
    async def broadcast(self, content: Any) -> None:
        """
        广播消息给所有Agent
        
        Args:
            content: 消息内容
        """
        await self.send_message("*", content, message_type="broadcast")
    
    async def receive_message(self, message: "AgentMessage") -> None:
        """
        接收消息（由注册中心调用）
        
        子类可以覆盖此方法来处理特定消息类型
        
        Args:
            message: 接收到的消息
        """
        from .agent_registry import MessageType, AgentMessage
        
        if message.message_type == MessageType.QUERY:
            # 处理查询请求
            response_content = await self._handle_query(message.content)
            response = AgentMessage.create_response(message, response_content)
            
            registry = self.get_registry()
            if registry:
                registry.complete_response(response)
        
        elif message.message_type == MessageType.TASK:
            # 处理任务请求
            result = await self.process(message.content)
            response = AgentMessage.create_response(message, result)
            
            registry = self.get_registry()
            if registry:
                registry.complete_response(response)
    
    async def _handle_query(self, query: Any) -> Any:
        """
        处理查询（子类可覆盖）
        
        默认实现返回None
        """
        return None
    
    # ========== 状态持久化 ==========
    
    def save_state(self) -> Dict[str, Any]:
        """
        保存Agent状态
        
        用于长时间任务的中断恢复
        
        Returns:
            状态字典
        """
        return {
            "role": self.config.role,
            "name": self.config.name,
            "model_name": self.config.model_name,
            "current_task_id": self._current_task_id,
            "conversation_history": self.conversation_history[-20:],  # 最近20条
            "tool_call_log": self._tool_call_log[-20:],  # 最近20次调用
            "timestamp": datetime.now().isoformat() if 'datetime' in dir() else None
        }
    
    def restore_state(self, state: Dict[str, Any]) -> None:
        """
        恢复Agent状态
        
        Args:
            state: 之前保存的状态字典
        """
        self._current_task_id = state.get("current_task_id")
        
        # 恢复对话历史
        history = state.get("conversation_history", [])
        if history:
            self.conversation_history = history
        
        # 恢复工具调用日志
        log = state.get("tool_call_log", [])
        if log:
            self._tool_call_log = log
    
    def get_progress(self) -> float:
        """
        获取当前任务进度
        
        Returns:
            0.0 - 1.0 的进度值
        """
        if not self._current_task_id:
            return 0.0
        
        # 基于对话历史和工具调用估算进度
        history_factor = min(len(self.conversation_history) / 10, 0.5)
        tool_factor = min(len(self._tool_call_log) / 5, 0.5)
        
        return history_factor + tool_factor
    
    def reset_state(self) -> None:
        """重置Agent状态"""
        self._current_task_id = None
        self.conversation_history.clear()
        self._tool_call_log.clear()
    
    # ========== 能力声明 ==========
    
    def get_capabilities(self) -> List[str]:
        """
        获取Agent能力列表
        
        子类应覆盖此方法声明自己的能力
        """
        return ["model_call", "memory_recall", "tool_call", "self_review", "ask_question"]
    
    def can_handle(self, task_type: str) -> bool:
        """
        检查是否能处理特定任务类型
        
        Args:
            task_type: 任务类型
            
        Returns:
            是否能处理
        """
        # 默认实现：检查任务类型是否在能力列表中
        capabilities = self.get_capabilities()
        return task_type in capabilities or task_type in ["process", "default"]
    
    def get_dependencies(self) -> List[str]:
        """
        获取依赖的其他Agent
        
        子类可覆盖此方法声明依赖
        
        Returns:
            依赖的Agent角色列表
        """
        return []
    
    def get_info(self) -> Dict[str, Any]:
        """
        获取Agent完整信息
        """
        return {
            "role": self.config.role,
            "name": self.config.name,
            "responsibility": self.config.responsibility,
            "model_name": self.config.model_name,
            "capabilities": self.get_capabilities(),
            "dependencies": self.get_dependencies(),
            "has_task": self._current_task_id is not None,
            "progress": self.get_progress(),
            "history_length": len(self.conversation_history)
        }
    
    # ========== 事件回调 ==========
    
    async def on_progress(self, progress: float, message: str = "") -> None:
        """
        进度回调（子类可覆盖）
        
        Args:
            progress: 进度 0.0-1.0
            message: 进度消息
        """
        pass
    
    async def on_complete(self, result: AgentResponse) -> None:
        """
        完成回调（子类可覆盖）
        
        Args:
            result: 最终结果
        """
        pass
    
    async def on_error(self, error: Exception) -> None:
        """
        错误回调（子类可覆盖）
        
        Args:
            error: 异常对象
        """
        pass
    
    # ========== 便捷方法 ==========
    
    def report_progress(self, message: str, progress: float = None) -> None:
        """
        报告进度（同步方法，内部调用异步回调）
        """
        if progress is None:
            progress = self.get_progress()
        
        # 创建异步任务
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                asyncio.create_task(self.on_progress(progress, message))
        except RuntimeError:
            pass
    
    # ========== 上下文窗口管理 ==========
    
    _context_manager = None  # 缓存的上下文管理器
    
    def get_context_manager(self) -> "ContextManager":
        """
        获取上下文管理器
        
        Returns:
            ContextManager实例
        """
        if self._context_manager is None:
            from ..core.context_manager import ContextManager
            self._context_manager = ContextManager(
                model_name=self.config.model_name
            )
        return self._context_manager
    
    def count_tokens(self, text: str) -> int:
        """
        计算文本的token数量
        
        Args:
            text: 要计算的文本
            
        Returns:
            token数量
        """
        from ..core.context_manager import TokenCounter
        return TokenCounter.count_tokens(text, self.config.model_name)
    
    def get_context_window(self) -> int:
        """
        获取模型的上下文窗口大小
        
        Returns:
            上下文窗口大小（tokens）
        """
        from ..core.context_manager import TokenCounter
        return TokenCounter.get_context_window(self.config.model_name)
    
    def truncate_context(
        self, 
        items: List[str], 
        max_tokens: int,
        strategy: str = "smart"
    ) -> List[str]:
        """
        截断上下文列表
        
        Args:
            items: 内容列表
            max_tokens: 最大token数
            strategy: 截断策略（priority/recent/compress/smart）
            
        Returns:
            截断后的列表
        """
        from ..core.context_manager import ContextManager, ContextPriority
        
        manager = ContextManager(
            model_name=self.config.model_name,
            max_tokens=max_tokens,
            reserve_tokens=0
        )
        
        for i, item in enumerate(items):
            manager.add_item(
                content=item,
                source=f"item_{i}",
                priority=ContextPriority.NORMAL
            )
        
        manager.truncate(strategy)
        return [item.content for item in manager._items]
    
    def truncate_text(self, text: str, max_tokens: int) -> str:
        """
        截断单个文本
        
        Args:
            text: 原始文本
            max_tokens: 最大token数
            
        Returns:
            截断后的文本
        """
        from ..core.context_manager import truncate_text
        return truncate_text(text, max_tokens)
    
    def build_context_with_limit(
        self,
        items: List[Tuple[str, str, int]],  # (content, source, priority)
        system_prompt: str = "",
        max_tokens: int = None
    ) -> str:
        """
        构建受限于上下文窗口的提示
        
        Args:
            items: [(内容, 来源, 优先级), ...]
            system_prompt: 系统提示
            max_tokens: 最大token数（默认使用模型限制的80%）
            
        Returns:
            构建好的上下文字符串
        """
        from ..core.context_manager import ContextManager, ContextPriority
        
        if max_tokens is None:
            max_tokens = int(self.get_context_window() * 0.8)
        
        manager = ContextManager(
            model_name=self.config.model_name,
            max_tokens=max_tokens,
            reserve_tokens=1000  # 为响应预留
        )
        
        if system_prompt:
            manager.set_system_prompt(system_prompt)
        
        for content, source, priority in items:
            try:
                prio = ContextPriority(priority)
            except ValueError:
                prio = ContextPriority.NORMAL
            
            manager.add_item(content, source, prio)
        
        return manager.build_context_string()
    
    def get_context_stats(self) -> Dict[str, Any]:
        """
        获取当前上下文使用统计
        
        Returns:
            统计信息字典
        """
        manager = self.get_context_manager()
        return manager.get_stats()
    
    def optimize_prompt(
        self,
        prompt: str,
        context_items: List[str] = None,
        max_tokens: int = None
    ) -> str:
        """
        优化提示以适应上下文窗口
        
        自动处理：
        1. 计算当前token
        2. 如果超限，截断或压缩内容
        3. 返回优化后的prompt
        
        Args:
            prompt: 原始prompt
            context_items: 额外的上下文项
            max_tokens: 最大token数
            
        Returns:
            优化后的prompt
        """
        from ..core.context_manager import ContextManager, ContextPriority, estimate_tokens
        
        if max_tokens is None:
            max_tokens = int(self.get_context_window() * 0.85)
        
        current_tokens = self.count_tokens(prompt)
        
        if context_items:
            for item in context_items:
                current_tokens += estimate_tokens(item)
        
        if current_tokens <= max_tokens:
            # 不需要优化
            if context_items:
                return prompt + "\n\n" + "\n\n".join(context_items)
            return prompt
        
        # 需要优化
        manager = ContextManager(
            model_name=self.config.model_name,
            max_tokens=max_tokens,
            reserve_tokens=500
        )
        
        # 添加prompt作为高优先级
        manager.add_item(prompt, "prompt", ContextPriority.HIGH)
        
        # 添加上下文项
        if context_items:
            for i, item in enumerate(context_items):
                manager.add_item(item, f"context_{i}", ContextPriority.NORMAL)
        
        return manager.build_context_string()
