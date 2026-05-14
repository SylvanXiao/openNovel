# -*- coding: utf-8 -*-
"""
模型路由器 - 智能模型选择和故障转移

提供：
- 模型健康检查
- 自动故障转移
- 任务类型匹配
- 负载均衡
- 使用统计
"""
import asyncio
import aiohttp
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import json
import random


class ModelStatus(Enum):
    """模型状态"""
    HEALTHY = "healthy"
    DEGRADED = "degraded"  # 降级，响应慢但可用
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


class TaskComplexity(Enum):
    """任务复杂度"""
    SIMPLE = "simple"      # 简单任务：短回复、格式化
    MEDIUM = "medium"      # 中等任务：角色设计、大纲
    COMPLEX = "complex"    # 复杂任务：章节撰写、世界观
    REASONING = "reasoning"  # 推理任务：科学验证、逻辑分析


@dataclass
class ModelInfo:
    """模型信息"""
    name: str
    provider: str
    api_key: str
    base_url: str
    
    # 能力标签
    capabilities: List[str] = field(default_factory=list)
    # 适合的任务复杂度
    complexity_level: TaskComplexity = TaskComplexity.MEDIUM
    # 相对成本 (1-10, 1最便宜)
    cost_tier: int = 5
    # 上下文窗口
    context_window: int = 8192
    
    # 运行时状态
    status: ModelStatus = ModelStatus.UNKNOWN
    last_check: datetime = None
    consecutive_failures: int = 0
    avg_response_time: float = 0.0
    
    # 统计
    total_calls: int = 0
    success_calls: int = 0
    failed_calls: int = 0


@dataclass
class ModelCallResult:
    """模型调用结果"""
    success: bool
    content: str = ""
    model_used: str = ""
    response_time: float = 0.0
    fallback_used: bool = False
    original_model: str = ""
    error: str = ""


class ModelRouter:
    """
    模型路由器
    
    智能选择和切换AI模型，提供故障转移和负载均衡。
    
    使用方式：
    ```python
    router = ModelRouter(config_path="config/agent-config.json")
    
    # 自动选择模型
    result = await router.call(
        task_type="write_chapter",
        prompt="...",
        complexity=TaskComplexity.COMPLEX
    )
    
    # 指定首选模型（故障时自动转移）
    result = await router.call(
        preferred_model="qwen3-max",
        prompt="..."
    )
    ```
    """
    
    # 任务类型到复杂度的默认映射
    TASK_COMPLEXITY_MAP = {
        "write_chapter": TaskComplexity.COMPLEX,
        "world_building": TaskComplexity.COMPLEX,
        "character_design": TaskComplexity.MEDIUM,
        "outline": TaskComplexity.MEDIUM,
        "review": TaskComplexity.SIMPLE,
        "fact_check": TaskComplexity.REASONING,
        "simple_chat": TaskComplexity.SIMPLE,
        "translation": TaskComplexity.SIMPLE,
    }
    
    # 角色到能力标签的映射
    ROLE_CAPABILITY_MAP = {
        "世建": ["creative", "worldbuilding"],
        "情策": ["creative", "plotting"],
        "人设": ["creative", "character"],
        "笔墨": ["creative", "writing"],
        "校审": ["editing", "quality"],
        "科渊": ["reasoning", "science"],
        "史料": ["knowledge", "history"],
    }
    
    def __init__(self, config_path: str = "config/agent-config.json"):
        self.models: Dict[str, ModelInfo] = {}
        self.config_path = config_path
        self._load_config()
        
        # 路由策略
        self.enable_fallback = True
        self.max_fallback_attempts = 3
        self.health_check_interval = 300  # 5分钟
        
        # 统计
        self._call_history: List[Dict] = []
    
    def _load_config(self):
        """加载配置"""
        import os
        try:
            with open(self.config_path, "r", encoding="utf-8-sig") as f:
                config = json.load(f)
            
            credentials = config.get("model_credentials", [])
            
            for cred in credentials:
                if cred.get("status") != "active":
                    continue
                
                model_name = cred["model_name"]
                api_key = cred.get("api_key", "")
                
                # 支持环境变量
                if api_key.startswith("${") and api_key.endswith("}"):
                    env_var = api_key[2:-1]
                    api_key = os.environ.get(env_var, "")
                if not api_key:  # 跳过无效凭证
                    continue
                
                # 根据模型名称推断能力
                capabilities = self._infer_capabilities(model_name)
                complexity = self._infer_complexity(model_name)
                cost_tier = self._infer_cost_tier(model_name)
                context_window = self._infer_context_window(model_name)
                
                self.models[model_name] = ModelInfo(
                    name=model_name,
                    provider=cred.get("provider", "openai"),
                    api_key=api_key,
                    base_url=cred.get("base_url", "https://api.openai.com/v1"),
                    capabilities=capabilities,
                    complexity_level=complexity,
                    cost_tier=cost_tier,
                    context_window=context_window,
                )
        
        except Exception as e:
            print(f"加载模型配置失败: {e}")
    
    def _infer_capabilities(self, model_name: str) -> List[str]:
        """推断模型能力"""
        caps = ["general"]
        
        name_lower = model_name.lower()
        if "coder" in name_lower or "code" in name_lower:
            caps.append("coding")
        if "vl" in name_lower or "vision" in name_lower:
            caps.append("vision")
        if "r1" in name_lower or "reason" in name_lower:
            caps.append("reasoning")
        if "qwen" in name_lower:
            caps.extend(["creative", "writing"])
        if "deepseek" in name_lower:
            caps.extend(["reasoning", "analysis"])
        
        return caps
    
    def _infer_complexity(self, model_name: str) -> TaskComplexity:
        """推断模型适合的复杂度"""
        name_lower = model_name.lower()
        
        if "max" in name_lower or "235b" in name_lower:
            return TaskComplexity.COMPLEX
        elif "r1" in name_lower:
            return TaskComplexity.REASONING
        elif "turbo" in name_lower or "flash" in name_lower:
            return TaskComplexity.SIMPLE
        else:
            return TaskComplexity.MEDIUM
    
    def _infer_cost_tier(self, model_name: str) -> int:
        """推断成本等级 (1最便宜)"""
        name_lower = model_name.lower()
        
        if "max" in name_lower or "235b" in name_lower:
            return 8
        elif "r1" in name_lower:
            return 7
        elif "v3" in name_lower:
            return 5
        elif "turbo" in name_lower or "flash" in name_lower:
            return 2
        else:
            return 4
    
    def _infer_context_window(self, model_name: str) -> int:
        """推断上下文窗口"""
        name_lower = model_name.lower()
        
        if "long" in name_lower or "128k" in name_lower:
            return 128000
        elif "max" in name_lower or "32b" in name_lower:
            return 32000
        else:
            return 8192
    
    # ========== 模型选择策略 ==========
    
    def select_model(
        self,
        task_type: str = None,
        complexity: TaskComplexity = None,
        role: str = None,
        preferred_model: str = None,
        exclude_models: List[str] = None
    ) -> Optional[str]:
        """
        选择最佳模型
        
        Args:
            task_type: 任务类型
            complexity: 任务复杂度
            role: 角色名称
            preferred_model: 首选模型
            exclude_models: 排除的模型列表
            
        Returns:
            选中的模型名称
        """
        exclude_models = exclude_models or []
        
        # 1. 如果指定了首选模型且可用，直接返回
        if preferred_model and preferred_model in self.models:
            model = self.models[preferred_model]
            if model.status != ModelStatus.UNHEALTHY and preferred_model not in exclude_models:
                return preferred_model
        
        # 2. 推断任务复杂度
        if complexity is None and task_type:
            complexity = self.TASK_COMPLEXITY_MAP.get(task_type, TaskComplexity.MEDIUM)
        
        # 3. 获取候选模型列表
        candidates = []
        for name, model in self.models.items():
            if name in exclude_models:
                continue
            if model.status == ModelStatus.UNHEALTHY:
                continue
            
            score = self._calculate_model_score(model, complexity, role)
            candidates.append((name, score))
        
        # 4. 排序并返回最佳模型
        if candidates:
            candidates.sort(key=lambda x: x[1], reverse=True)
            return candidates[0][0]
        
        return None
    
    def _calculate_model_score(
        self,
        model: ModelInfo,
        complexity: TaskComplexity,
        role: str = None
    ) -> float:
        """计算模型适配分数"""
        score = 100.0
        
        # 复杂度匹配 (+/- 20分)
        if complexity:
            if model.complexity_level == complexity:
                score += 20
            elif model.complexity_level.value < complexity.value:
                score -= 10  # 能力不足
            else:
                score -= 5   # 过度配置
        
        # 能力匹配 (+15分)
        if role:
            required_caps = self.ROLE_CAPABILITY_MAP.get(role, [])
            matched = len(set(model.capabilities) & set(required_caps))
            score += matched * 5
        
        # 成本考虑 (-成本等级)
        score -= model.cost_tier
        
        # 健康状态
        if model.status == ModelStatus.DEGRADED:
            score -= 20
        elif model.status == ModelStatus.UNKNOWN:
            score -= 10
        
        # 响应时间
        if model.avg_response_time > 10:
            score -= 10
        elif model.avg_response_time > 5:
            score -= 5
        
        # 成功率
        if model.total_calls > 0:
            success_rate = model.success_calls / model.total_calls
            score += (success_rate - 0.9) * 50  # 成功率越高分越高
        
        return score
    
    # ========== 模型调用 ==========
    
    async def call(
        self,
        prompt: str,
        task_type: str = None,
        complexity: TaskComplexity = None,
        role: str = None,
        preferred_model: str = None,
        max_tokens: int = 4096,
        messages: List[Dict[str, str]] = None,
        **kwargs
    ) -> ModelCallResult:
        """
        调用模型（自动路由）
        
        Args:
            prompt: 提示词
            task_type: 任务类型
            complexity: 任务复杂度
            role: 角色名称
            preferred_model: 首选模型
            max_tokens: 最大token数
            
        Returns:
            ModelCallResult: 调用结果
        """
        exclude_models = []
        original_model = preferred_model
        attempts = 0
        
        while attempts < self.max_fallback_attempts:
            attempts += 1
            
            # 选择模型
            model_name = self.select_model(
                task_type=task_type,
                complexity=complexity,
                role=role,
                preferred_model=preferred_model,
                exclude_models=exclude_models
            )
            
            if not model_name:
                return ModelCallResult(
                    success=False,
                    error="没有可用的模型",
                    original_model=original_model or ""
                )
            
            # 调用模型
            start_time = datetime.now()
            result = await self._call_model(model_name, prompt, max_tokens, messages=messages, **kwargs)
            response_time = (datetime.now() - start_time).total_seconds()
            
            # 更新统计
            self._update_model_stats(model_name, result["success"], response_time)
            
            if result["success"]:
                return ModelCallResult(
                    success=True,
                    content=result["content"],
                    model_used=model_name,
                    response_time=response_time,
                    fallback_used=(model_name != original_model) if original_model else False,
                    original_model=original_model or ""
                )
            
            # 失败，准备故障转移
            exclude_models.append(model_name)
            preferred_model = None  # 清除首选，让路由选择下一个
            
            if not self.enable_fallback:
                break
        
        return ModelCallResult(
            success=False,
            error=f"所有模型尝试失败，已尝试: {exclude_models}",
            original_model=original_model or ""
        )
    
    async def _call_model(
        self,
        model_name: str,
        prompt: str,
        max_tokens: int,
        messages: List[Dict[str, str]] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """实际调用模型API"""
        model = self.models.get(model_name)
        if not model:
            return {"success": False, "error": f"模型 {model_name} 不存在"}
        
        url = f"{model.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {model.api_key}",
            "Content-Type": "application/json"
        }
        
        # 如果提供了 messages 数组，使用它；否则从 prompt 构建单条消息
        if messages:
            data = {
                "model": model_name,
                "messages": messages,
                "max_tokens": max_tokens
            }
        else:
            data = {
                "model": model_name,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": max_tokens
            }
        
        try:
            timeout = aiohttp.ClientTimeout(total=120)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(url, json=data, headers=headers) as resp:
                    result = await resp.json()
                    
                    if "choices" in result:
                        return {
                            "success": True,
                            "content": result["choices"][0]["message"]["content"]
                        }
                    elif "error" in result:
                        return {
                            "success": False,
                            "error": result["error"].get("message", str(result["error"]))
                        }
                    else:
                        return {
                            "success": False,
                            "error": f"未知响应格式: {str(result)[:200]}"
                        }
        
        except asyncio.TimeoutError:
            return {"success": False, "error": "请求超时"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _update_model_stats(self, model_name: str, success: bool, response_time: float):
        """更新模型统计"""
        model = self.models.get(model_name)
        if not model:
            return
        
        model.total_calls += 1
        if success:
            model.success_calls += 1
            model.consecutive_failures = 0
        else:
            model.failed_calls += 1
            model.consecutive_failures += 1
        
        # 更新平均响应时间
        if model.avg_response_time == 0:
            model.avg_response_time = response_time
        else:
            model.avg_response_time = (model.avg_response_time * 0.8 + response_time * 0.2)
        
        # 更新状态
        if model.consecutive_failures >= 3:
            model.status = ModelStatus.UNHEALTHY
        elif model.avg_response_time > 30:
            model.status = ModelStatus.DEGRADED
        else:
            model.status = ModelStatus.HEALTHY
    
    # ========== 健康检查 ==========
    
    async def health_check(self, model_name: str = None) -> Dict[str, ModelStatus]:
        """
        健康检查
        
        Args:
            model_name: 指定模型，None则检查所有
            
        Returns:
            模型状态字典
        """
        models_to_check = [model_name] if model_name else list(self.models.keys())
        results = {}
        
        for name in models_to_check:
            model = self.models.get(name)
            if not model:
                results[name] = ModelStatus.UNHEALTHY
                continue
            
            # 发送简单测试请求
            result = await self._call_model(name, "hi", 10)
            
            if result["success"]:
                model.status = ModelStatus.HEALTHY
                model.consecutive_failures = 0
            else:
                model.consecutive_failures += 1
                if model.consecutive_failures >= 3:
                    model.status = ModelStatus.UNHEALTHY
                else:
                    model.status = ModelStatus.DEGRADED
            
            model.last_check = datetime.now()
            results[name] = model.status
        
        return results
    
    # ========== 工具方法 ==========
    
    def get_available_models(self) -> List[str]:
        """获取可用模型列表"""
        return [
            name for name, model in self.models.items()
            if model.status != ModelStatus.UNHEALTHY
        ]
    
    def get_model_info(self, model_name: str) -> Optional[Dict[str, Any]]:
        """获取模型详细信息"""
        model = self.models.get(model_name)
        if not model:
            return None
        
        return {
            "name": model.name,
            "provider": model.provider,
            "status": model.status.value,
            "capabilities": model.capabilities,
            "complexity_level": model.complexity_level.value,
            "cost_tier": model.cost_tier,
            "context_window": model.context_window,
            "total_calls": model.total_calls,
            "success_rate": model.success_calls / max(model.total_calls, 1),
            "avg_response_time": model.avg_response_time,
        }
    
    def get_stats(self) -> Dict[str, Any]:
        """获取路由统计"""
        total_calls = sum(m.total_calls for m in self.models.values())
        total_success = sum(m.success_calls for m in self.models.values())
        
        return {
            "total_models": len(self.models),
            "healthy_models": len([m for m in self.models.values() if m.status == ModelStatus.HEALTHY]),
            "total_calls": total_calls,
            "overall_success_rate": total_success / max(total_calls, 1),
            "models": {name: self.get_model_info(name) for name in self.models}
        }
    
    def reset_stats(self):
        """重置统计"""
        for model in self.models.values():
            model.total_calls = 0
            model.success_calls = 0
            model.failed_calls = 0
            model.avg_response_time = 0
            model.consecutive_failures = 0
            model.status = ModelStatus.UNKNOWN
