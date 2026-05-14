# -*- coding: utf-8 -*-
"""
上下文窗口管理

提供：
- Token计数
- 上下文截断
- 优先级排序
- 内容压缩
"""
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, field
from enum import Enum
import re


class ContextPriority(Enum):
    """上下文优先级"""
    CRITICAL = 1    # 关键信息（必须保留）
    HIGH = 2        # 高优先级
    NORMAL = 3      # 正常优先级
    LOW = 4         # 低优先级
    OPTIONAL = 5    # 可选信息


@dataclass
class ContextItem:
    """上下文项"""
    content: str
    source: str = ""
    priority: ContextPriority = ContextPriority.NORMAL
    tokens: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        if self.tokens == 0:
            self.tokens = estimate_tokens(self.content)


class TokenCounter:
    """
    Token计数器
    
    支持多种模型的不同tokenizer
    """
    
    # 常见模型的上下文窗口大小
    MODEL_CONTEXT_WINDOWS = {
        "glm-4": 128000,
        "glm-4.6": 128000,
        "glm-5": 128000,
        "gpt-4": 8192,
        "gpt-4-32k": 32768,
        "gpt-4-turbo": 128000,
        "gpt-3.5-turbo": 4096,
        "gpt-3.5-turbo-16k": 16384,
        "claude-2": 100000,
        "claude-3": 200000,
        "default": 4096,
    }
    
    # 中文token估算系数（中文字符通常占用更多token）
    CHINESE_TOKEN_RATIO = 1.5
    
    _tokenizer = None
    
    @classmethod
    def get_context_window(cls, model_name: str) -> int:
        """获取模型的上下文窗口大小"""
        # 尝试精确匹配
        if model_name in cls.MODEL_CONTEXT_WINDOWS:
            return cls.MODEL_CONTEXT_WINDOWS[model_name]
        
        # 尝试前缀匹配
        for key, value in cls.MODEL_CONTEXT_WINDOWS.items():
            if model_name.startswith(key):
                return value
        
        return cls.MODEL_CONTEXT_WINDOWS["default"]
    
    @classmethod
    def count_tokens(cls, text: str, model_name: str = None) -> int:
        """
        计算文本的token数量
        
        优先使用tiktoken，如果不可用则使用估算方法
        
        Args:
            text: 要计算的文本
            model_name: 模型名称（用于选择tokenizer）
            
        Returns:
            token数量
        """
        # 尝试使用tiktoken
        try:
            import tiktoken
            if cls._tokenizer is None:
                # 选择合适的编码
                if model_name and "gpt-4" in model_name:
                    cls._tokenizer = tiktoken.encoding_for_model("gpt-4")
                else:
                    cls._tokenizer = tiktoken.get_encoding("cl100k_base")
            
            return len(cls._tokenizer.encode(text))
        except ImportError:
            # tiktoken不可用，使用估算
            return estimate_tokens(text)
        except Exception:
            return estimate_tokens(text)
    
    @classmethod
    def count_messages_tokens(
        cls, 
        messages: List[Dict[str, str]], 
        model_name: str = None
    ) -> int:
        """
        计算消息列表的总token数
        
        Args:
            messages: 消息列表 [{"role": "user", "content": "..."}, ...]
            model_name: 模型名称
        """
        total = 0
        for msg in messages:
            # 每条消息有约4个token的格式开销
            total += 4
            total += cls.count_tokens(msg.get("content", ""), model_name)
            total += cls.count_tokens(msg.get("role", ""), model_name)
        
        # 消息列表本身的格式开销
        total += 3
        
        return total


def estimate_tokens(text: str) -> int:
    """
    估算文本的token数量
    
    使用简单的启发式方法：
    - 英文单词约1 token
    - 中文字符约1.5 tokens
    - 标点和特殊字符约0.5 token
    
    Args:
        text: 要估算的文本
        
    Returns:
        估算的token数量
    """
    if not text:
        return 0
    
    # 分离中文和非中文
    chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', text))
    non_chinese = len(text) - chinese_chars
    
    # 估算
    chinese_tokens = chinese_chars * TokenCounter.CHINESE_TOKEN_RATIO
    non_chinese_tokens = non_chinese / 4  # 英文平均4字符一个token
    
    # 空白和标点的开销
    whitespace = len(re.findall(r'\s+', text))
    punctuation = len(re.findall(r'[^\w\s\u4e00-\u9fff]', text))
    
    return int(chinese_tokens + non_chinese_tokens + whitespace * 0.1 + punctuation * 0.3)


class ContextManager:
    """
    上下文管理器
    
    管理上下文窗口的使用，包括：
    - Token计数
    - 内容截断
    - 优先级排序
    - 内容压缩
    """
    
    def __init__(
        self,
        model_name: str = "glm-5",
        max_tokens: int = None,
        reserve_tokens: int = 2000  # 为响应预留的token
    ):
        """
        初始化上下文管理器
        
        Args:
            model_name: 模型名称
            max_tokens: 最大token数（None则使用模型默认值）
            reserve_tokens: 为响应预留的token数
        """
        self.model_name = model_name
        self.max_tokens = max_tokens or TokenCounter.get_context_window(model_name)
        self.reserve_tokens = reserve_tokens
        self.available_tokens = self.max_tokens - reserve_tokens
        
        self._items: List[ContextItem] = []
        self._system_prompt_tokens = 0
    
    def set_system_prompt(self, prompt: str) -> int:
        """
        设置系统提示词
        
        Args:
            prompt: 系统提示词
            
        Returns:
            系统提示词的token数
        """
        self._system_prompt_tokens = TokenCounter.count_tokens(prompt, self.model_name)
        return self._system_prompt_tokens
    
    def add_item(
        self,
        content: str,
        source: str = "",
        priority: ContextPriority = ContextPriority.NORMAL,
        metadata: Dict[str, Any] = None
    ) -> ContextItem:
        """
        添加上下文项
        
        Args:
            content: 内容
            source: 来源
            priority: 优先级
            metadata: 元数据
            
        Returns:
            添加的ContextItem
        """
        item = ContextItem(
            content=content,
            source=source,
            priority=priority,
            metadata=metadata or {}
        )
        self._items.append(item)
        return item
    
    def add_items(self, items: List[Tuple[str, ContextPriority]]) -> None:
        """
        批量添加上下文项
        
        Args:
            items: [(content, priority), ...]
        """
        for content, priority in items:
            self.add_item(content, priority=priority)
    
    def get_total_tokens(self) -> int:
        """获取当前总token数"""
        return self._system_prompt_tokens + sum(item.tokens for item in self._items)
    
    def get_remaining_tokens(self) -> int:
        """获取剩余可用token数"""
        return self.available_tokens - self.get_total_tokens()
    
    def is_over_limit(self) -> bool:
        """检查是否超过限制"""
        return self.get_total_tokens() > self.available_tokens
    
    def truncate(
        self,
        strategy: str = "priority"
    ) -> List[ContextItem]:
        """
        截断上下文以适应限制
        
        Args:
            strategy: 截断策略
                - "priority": 按优先级保留，低优先级先删
                - "recent": 保留最近的，删除最早的
                - "compress": 尝试压缩内容
                - "smart": 智能组合策略
                
        Returns:
            截断后的上下文项列表
        """
        if not self.is_over_limit():
            return self._items.copy()
        
        if strategy == "priority":
            return self._truncate_by_priority()
        elif strategy == "recent":
            return self._truncate_by_recency()
        elif strategy == "compress":
            return self._truncate_by_compression()
        else:
            return self._truncate_smart()
    
    def _truncate_by_priority(self) -> List[ContextItem]:
        """按优先级截断"""
        # 按优先级排序
        sorted_items = sorted(self._items, key=lambda x: x.priority.value)
        
        result = []
        current_tokens = self._system_prompt_tokens
        
        for item in sorted_items:
            if current_tokens + item.tokens <= self.available_tokens:
                result.append(item)
                current_tokens += item.tokens
        
        # 恢复原始顺序
        original_order = {id(item): i for i, item in enumerate(self._items)}
        result.sort(key=lambda x: original_order.get(id(x), 0))
        
        return result
    
    def _truncate_by_recency(self) -> List[ContextItem]:
        """按时间顺序截断（保留最近的）"""
        result = []
        current_tokens = self._system_prompt_tokens
        
        # 从后向前遍历
        for item in reversed(self._items):
            if current_tokens + item.tokens <= self.available_tokens:
                result.insert(0, item)
                current_tokens += item.tokens
        
        return result
    
    def _truncate_by_compression(self) -> List[ContextItem]:
        """通过压缩内容截断"""
        result = []
        current_tokens = self._system_prompt_tokens
        
        for item in self._items:
            item_tokens = item.tokens
            remaining = self.available_tokens - current_tokens
            
            if item_tokens <= remaining:
                result.append(item)
                current_tokens += item_tokens
            else:
                # 尝试压缩
                compressed_content = compress_content(
                    item.content, 
                    target_tokens=int(remaining * 0.9)
                )
                if compressed_content:
                    compressed_item = ContextItem(
                        content=compressed_content,
                        source=item.source + " (压缩)",
                        priority=item.priority,
                        metadata={**item.metadata, "compressed": True}
                    )
                    result.append(compressed_item)
                    break
        
        return result
    
    def _truncate_smart(self) -> List[ContextItem]:
        """智能截断（组合策略）"""
        # 首先确保关键内容保留
        result = []
        current_tokens = self._system_prompt_tokens
        
        # 第一轮：添加所有关键和高优先级内容
        for item in self._items:
            if item.priority in [ContextPriority.CRITICAL, ContextPriority.HIGH]:
                if current_tokens + item.tokens <= self.available_tokens:
                    result.append(item)
                    current_tokens += item.tokens
        
        # 第二轮：添加正常优先级内容（可能压缩）
        for item in self._items:
            if item.priority == ContextPriority.NORMAL:
                remaining = self.available_tokens - current_tokens
                
                if item.tokens <= remaining:
                    result.append(item)
                    current_tokens += item.tokens
                elif remaining > 100:
                    # 压缩
                    compressed = compress_content(item.content, remaining - 50)
                    if compressed:
                        result.append(ContextItem(
                            content=compressed,
                            source=item.source + " (压缩)",
                            priority=item.priority
                        ))
                        current_tokens += estimate_tokens(compressed)
        
        # 第三轮：低优先级和可选内容
        for item in self._items:
            if item.priority in [ContextPriority.LOW, ContextPriority.OPTIONAL]:
                remaining = self.available_tokens - current_tokens
                if item.tokens <= remaining:
                    result.append(item)
                    current_tokens += item.tokens
        
        # 恢复原始顺序
        original_order = {id(item): i for i, item in enumerate(self._items)}
        result.sort(key=lambda x: original_order.get(id(x), 0))
        
        return result
    
    def build_context_string(self, separator: str = "\n\n---\n\n") -> str:
        """
        构建最终的上下文字符串
        
        Args:
            separator: 分隔符
            
        Returns:
            格式化的上下文字符串
        """
        items = self.truncate()
        
        parts = []
        for item in items:
            if item.source:
                parts.append(f"【{item.source}】\n{item.content}")
            else:
                parts.append(item.content)
        
        return separator.join(parts)
    
    def clear(self) -> None:
        """清空上下文"""
        self._items.clear()
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            "model_name": self.model_name,
            "max_tokens": self.max_tokens,
            "available_tokens": self.available_tokens,
            "system_prompt_tokens": self._system_prompt_tokens,
            "content_tokens": sum(item.tokens for item in self._items),
            "total_tokens": self.get_total_tokens(),
            "remaining_tokens": self.get_remaining_tokens(),
            "items_count": len(self._items),
            "is_over_limit": self.is_over_limit()
        }


def compress_content(content: str, target_tokens: int) -> Optional[str]:
    """
    压缩内容以减少token数量
    
    简单实现：
    - 截断到目标长度
    - 保留开头和结尾
    
    Args:
        content: 原始内容
        target_tokens: 目标token数
        
    Returns:
        压缩后的内容
    """
    current_tokens = estimate_tokens(content)
    
    if current_tokens <= target_tokens:
        return content
    
    # 计算需要保留的字符比例
    ratio = target_tokens / current_tokens
    target_chars = int(len(content) * ratio * 0.9)  # 留一些余量
    
    if target_chars < 100:
        return None  # 太短了无法压缩
    
    # 保留开头和结尾
    head_chars = target_chars // 2
    tail_chars = target_chars - head_chars - 20  # 省略号占位
    
    compressed = (
        content[:head_chars] + 
        "\n\n...[内容已压缩]...\n\n" + 
        content[-tail_chars:]
    )
    
    return compressed


def truncate_text(
    text: str, 
    max_tokens: int, 
    suffix: str = "..."
) -> str:
    """
    简单截断文本
    
    Args:
        text: 原始文本
        max_tokens: 最大token数
        suffix: 截断后缀
        
    Returns:
        截断后的文本
    """
    current_tokens = estimate_tokens(text)
    
    if current_tokens <= max_tokens:
        return text
    
    # 估算需要保留的字符数
    ratio = max_tokens / current_tokens
    target_chars = int(len(text) * ratio * 0.95)
    
    return text[:target_chars] + suffix


def prioritize_and_truncate(
    items: List[Dict[str, Any]],
    max_tokens: int,
    content_key: str = "content",
    priority_key: str = "priority"
) -> List[Dict[str, Any]]:
    """
    按优先级截断项目列表
    
    Args:
        items: 项目列表
        max_tokens: 最大token数
        content_key: 内容字段名
        priority_key: 优先级字段名
        
    Returns:
        截断后的项目列表
    """
    # 转换为ContextItem
    context_items = []
    for item in items:
        priority = ContextPriority(item.get(priority_key, 3))
        context_items.append(ContextItem(
            content=item.get(content_key, ""),
            priority=priority,
            metadata=item
        ))
    
    # 创建临时管理器
    manager = ContextManager(max_tokens=max_tokens, reserve_tokens=0)
    manager._items = context_items
    
    # 截断
    truncated = manager.truncate()
    
    # 转换回原始格式
    return [item.metadata for item in truncated]
