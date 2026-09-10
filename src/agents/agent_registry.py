# -*- coding: utf-8 -*-
"""
Agent注册中心和协作系统

提供：
- Agent注册和管理
- Agent间消息传递
- 任务委托和转发
- 协作工作流
"""
from typing import Dict, Any, Optional, List, Callable, TYPE_CHECKING
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
import asyncio
import uuid

if TYPE_CHECKING:
    from .base_agent import BaseAgent, AgentResponse


class MessageType(Enum):
    """消息类型"""
    TASK = "task"              # 任务请求
    RESPONSE = "response"      # 任务响应
    QUERY = "query"            # 查询请求
    QUERY_RESPONSE = "query_response"  # 查询响应
    NOTIFICATION = "notification"  # 通知
    BROADCAST = "broadcast"    # 广播
    DELEGATION = "delegation"  # 委托


class MessagePriority(Enum):
    """消息优先级"""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    URGENT = 4


@dataclass
class AgentMessage:
    """
    Agent间消息结构
    
    用于Agent之间的通信和协作
    """
    message_id: str
    from_agent: str  # 发送者角色
    to_agent: str    # 接收者角色（"*" 表示广播）
    message_type: MessageType
    content: Any
    priority: MessagePriority = MessagePriority.NORMAL
    timestamp: datetime = field(default_factory=datetime.now)
    correlation_id: Optional[str] = None  # 关联消息ID（用于请求-响应配对）
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "message_id": self.message_id,
            "from_agent": self.from_agent,
            "to_agent": self.to_agent,
            "message_type": self.message_type.value,
            "content": self.content,
            "priority": self.priority.value,
            "timestamp": self.timestamp.isoformat(),
            "correlation_id": self.correlation_id,
            "metadata": self.metadata
        }
    
    @classmethod
    def create_response(cls, original: "AgentMessage", content: Any) -> "AgentMessage":
        """创建响应消息"""
        return cls(
            message_id=f"msg_{uuid.uuid4().hex[:8]}",
            from_agent=original.to_agent,
            to_agent=original.from_agent,
            message_type=MessageType.RESPONSE,
            content=content,
            correlation_id=original.message_id,
            metadata=original.metadata
        )


@dataclass
class DelegationResult:
    """委托结果"""
    success: bool
    response: Optional["AgentResponse"] = None
    error: Optional[str] = None
    delegated_to: str = ""
    execution_time: float = 0.0


class AgentRegistry:
    """
    Agent注册中心
    
    管理所有Agent实例，提供：
    - Agent注册和查找
    - 任务委托
    - 消息路由
    - 协作支持
    
    使用方式：
    ```python
    registry = AgentRegistry()
    registry.register("笔墨", bimo_agent)
    registry.register("世建", shijian_agent)
    
    # 委托任务
    result = await registry.delegate("笔墨", {"task": "write_chapter", ...})
    
    # 发送消息
    await registry.send_message(AgentMessage(...))
    ```
    """
    
    def __init__(self):
        self._agents: Dict[str, "BaseAgent"] = {}
        self._message_handlers: Dict[str, List[Callable]] = {}
        self._pending_responses: Dict[str, asyncio.Future] = {}
        self._message_history: List[AgentMessage] = []
        self._max_history = 1000
    
    # ========== Agent注册 ==========
    
    def register(self, role: str, agent: "BaseAgent") -> None:
        """
        注册Agent
        
        Args:
            role: Agent角色名（如"笔墨"、"世建"）
            agent: Agent实例
        """
        self._agents[role] = agent
        self._message_handlers[role] = []
    
    def unregister(self, role: str) -> bool:
        """注销Agent"""
        if role in self._agents:
            del self._agents[role]
            del self._message_handlers[role]
            return True
        return False
    
    def get(self, role: str) -> Optional["BaseAgent"]:
        """获取Agent"""
        return self._agents.get(role)
    
    def get_all_roles(self) -> List[str]:
        """获取所有注册的角色"""
        return list(self._agents.keys())
    
    def has_agent(self, role: str) -> bool:
        """检查Agent是否已注册"""
        return role in self._agents
    
    # ========== 任务委托 ==========
    
    async def delegate(
        self, 
        target_role: str, 
        task: Dict[str, Any],
        timeout: float = 300.0
    ) -> DelegationResult:
        """
        委托任务给指定Agent
        
        Args:
            target_role: 目标Agent角色
            task: 任务数据
            timeout: 超时时间（秒）
            
        Returns:
            DelegationResult: 委托结果
        """
        import time
        start_time = time.time()
        
        agent = self._agents.get(target_role)
        if not agent:
            return DelegationResult(
                success=False,
                error=f"Agent '{target_role}' 未注册",
                delegated_to=target_role
            )
        
        try:
            # 执行任务
            response = await asyncio.wait_for(
                agent.process(task),
                timeout=timeout
            )
            
            return DelegationResult(
                success=response.success,
                response=response,
                error=response.error,
                delegated_to=target_role,
                execution_time=time.time() - start_time
            )
        
        except asyncio.TimeoutError:
            return DelegationResult(
                success=False,
                error=f"任务超时（{timeout}秒）",
                delegated_to=target_role,
                execution_time=time.time() - start_time
            )
        
        except Exception as e:
            return DelegationResult(
                success=False,
                error=str(e),
                delegated_to=target_role,
                execution_time=time.time() - start_time
            )
    
    async def delegate_parallel(
        self,
        targets: List[str],
        task: Dict[str, Any]
    ) -> Dict[str, DelegationResult]:
        """
        并行委托任务给多个Agent

        所有目标Agent真正并发执行（asyncio.gather），整体耗时取决于最慢的那个，
        而非各Agent耗时之和。单个Agent失败不影响其他Agent的结果。

        Args:
            targets: 目标Agent列表
            task: 任务数据

        Returns:
            各Agent的结果
        """
        valid_targets = [role for role in targets if role in self._agents]
        if not valid_targets:
            return {}

        # 使用 asyncio.gather 真正并发执行；return_exceptions=True 保证单个失败不影响其他
        results = await asyncio.gather(
            *(self.delegate(role, task) for role in valid_targets),
            return_exceptions=True
        )

        out: Dict[str, DelegationResult] = {}
        for role, result in zip(valid_targets, results):
            if isinstance(result, Exception):
                out[role] = DelegationResult(
                    success=False,
                    error=str(result),
                    delegated_to=role,
                )
            else:
                out[role] = result
        return out
    
    # ========== 消息传递 ==========
    
    async def send_message(
        self, 
        message: AgentMessage,
        wait_for_response: bool = False,
        timeout: float = 60.0
    ) -> Optional[AgentMessage]:
        """
        发送消息
        
        Args:
            message: 消息对象
            wait_for_response: 是否等待响应
            timeout: 等待超时
            
        Returns:
            如果wait_for_response=True，返回响应消息
        """
        # 记录消息
        self._add_to_history(message)
        
        # 处理广播
        if message.to_agent == "*":
            return await self._handle_broadcast(message)
        
        # 获取目标Agent
        target = self._agents.get(message.to_agent)
        if not target:
            return None
        
        # 如果需要等待响应
        if wait_for_response:
            future = asyncio.Future()
            self._pending_responses[message.message_id] = future
            
            # 触发消息处理
            await self._deliver_message(message)
            
            try:
                return await asyncio.wait_for(future, timeout)
            except asyncio.TimeoutError:
                return None
            finally:
                self._pending_responses.pop(message.message_id, None)
        
        # 不需要等待响应
        await self._deliver_message(message)
        return None
    
    async def _deliver_message(self, message: AgentMessage) -> None:
        """投递消息到目标Agent"""
        target = self._agents.get(message.to_agent)
        if target and hasattr(target, 'receive_message'):
            await target.receive_message(message)
    
    async def _handle_broadcast(self, message: AgentMessage) -> None:
        """处理广播消息"""
        tasks = []
        for role, agent in self._agents.items():
            if role != message.from_agent and hasattr(agent, 'receive_message'):
                tasks.append(agent.receive_message(message))
        
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
    
    def _add_to_history(self, message: AgentMessage) -> None:
        """添加到消息历史"""
        self._message_history.append(message)
        if len(self._message_history) > self._max_history:
            self._message_history.pop(0)
    
    def complete_response(self, response: AgentMessage) -> None:
        """完成响应（用于等待响应的场景）"""
        if response.correlation_id in self._pending_responses:
            future = self._pending_responses[response.correlation_id]
            if not future.done():
                future.set_result(response)
    
    # ========== 查询和状态 ==========
    
    def get_agent_status(self, role: str) -> Dict[str, Any]:
        """获取Agent状态"""
        agent = self._agents.get(role)
        if not agent:
            return {"exists": False}
        
        return {
            "exists": True,
            "role": role,
            "name": agent.config.name,
            "model": agent.config.model_name,
            "has_task": agent._current_task_id is not None,
            "history_length": len(agent.conversation_history)
        }
    
    def get_all_status(self) -> Dict[str, Dict[str, Any]]:
        """获取所有Agent状态"""
        return {role: self.get_agent_status(role) for role in self._agents}
    
    def get_message_history(
        self, 
        role: str = None, 
        limit: int = 50
    ) -> List[AgentMessage]:
        """
        获取消息历史
        
        Args:
            role: 可选，筛选与特定角色相关的消息
            limit: 返回数量限制
        """
        if role:
            messages = [
                m for m in self._message_history
                if m.from_agent == role or m.to_agent == role
            ]
        else:
            messages = self._message_history.copy()
        
        return messages[-limit:]


class AgentCollaboration:
    """
    Agent协作工具类
    
    提供常用的协作模式
    """
    
    def __init__(self, registry: AgentRegistry):
        self.registry = registry
    
    async def sequential_workflow(
        self,
        agents: List[str],
        initial_input: Dict[str, Any],
        pass_output: bool = True
    ) -> List[DelegationResult]:
        """
        顺序工作流
        
        按顺序让多个Agent处理任务，前一个的输出作为后一个的输入
        
        Args:
            agents: Agent列表（按顺序）
            initial_input: 初始输入
            pass_output: 是否传递输出
        """
        results = []
        current_input = initial_input
        
        for role in agents:
            result = await self.registry.delegate(role, current_input)
            results.append(result)
            
            if pass_output and result.success and result.response:
                current_input = current_input.copy()
                current_input["previous_output"] = result.response.content
        
        return results
    
    async def parallel_consensus(
        self,
        agents: List[str],
        task: Dict[str, Any],
        consensus_threshold: float = 0.6
    ) -> Dict[str, Any]:
        """
        并行共识
        
        多个Agent并行处理同一任务，寻找共识
        
        Args:
            agents: Agent列表
            task: 任务
            consensus_threshold: 共识阈值（同意比例）
        """
        results = await self.registry.delegate_parallel(agents, task)
        
        # 分析结果
        successful = [r for r in results.values() if r.success]
        
        if not successful:
            return {
                "consensus": False,
                "results": results
            }
        
        # 简单的共识判断（可以扩展为更复杂的算法）
        success_rate = len(successful) / len(agents)
        
        return {
            "consensus": success_rate >= consensus_threshold,
            "success_rate": success_rate,
            "successful_count": len(successful),
            "total_count": len(agents),
            "results": results
        }
    
    async def expert_consultation(
        self,
        question: str,
        experts: List[str]
    ) -> Dict[str, Any]:
        """
        专家咨询
        
        向多个专家Agent咨询意见
        
        Args:
            question: 咨询问题
            experts: 专家Agent列表
        """
        task = {
            "task": "consult",
            "question": question
        }
        
        results = await self.registry.delegate_parallel(experts, task)
        
        opinions = {}
        for role, result in results.items():
            if result.success and result.response:
                opinions[role] = result.response.content
        
        return {
            "question": question,
            "opinions": opinions,
            "expert_count": len(experts),
            "response_count": len(opinions)
        }
    
    async def review_cycle(
        self,
        author_role: str,
        reviewer_role: str,
        task: Dict[str, Any],
        max_iterations: int = 3
    ) -> DelegationResult:
        """
        审查循环
        
        作者创作 -> 审查者审查 -> 反馈修正 -> 再审查
        
        Args:
            author_role: 作者Agent
            reviewer_role: 审查者Agent
            task: 创作任务
            max_iterations: 最大迭代次数
        """
        current_task = task.copy()
        
        for iteration in range(max_iterations):
            # 作者创作
            author_result = await self.registry.delegate(author_role, current_task)
            
            if not author_result.success:
                return author_result
            
            # 审查者审查
            review_task = {
                "task": "review",
                "content": author_result.response.content,
                "original_task": task
            }
            review_result = await self.registry.delegate(reviewer_role, review_task)
            
            if not review_result.success:
                # 审查失败，返回原结果
                return author_result
            
            # 检查审查结果
            review_data = review_result.response.metadata
            if review_data.get("passed", True):
                return author_result
            
            # 需要修正
            current_task["previous_content"] = author_result.response.content
            current_task["review_issues"] = review_data.get("issues", [])
            current_task["iteration"] = iteration + 1
        
        return author_result
