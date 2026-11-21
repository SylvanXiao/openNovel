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
import logging
from typing import Dict, List, Optional, Any, Callable
from src.core import storage
from src.core import model_gateway as gateway
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import json
import random
from .secret_store import resolve_secret

logger = logging.getLogger("model_router")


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


def _is_retryable_error(err: str) -> bool:
    """瞬时类错误判定（同模型重试可缓解）：
    - 限流：429 / Too Many Requests（重试可缓解）
    - 网络瞬时：timeout / 超时 / Cannot connect / Connection / reset
    - 服务端 5xx
    非瞬时（401 认证、404 模型不存在、400 参数错误、402/Insufficient Balance 余额不足）不重试，
    直接切换模型（重试 402 不会恢复余额）。
    """
    if not err:
        return False
    low = err.lower()
    # 402 余额不足 / 配额耗尽：重试无意义，直接熔断切换
    if "402" in err or "insufficient balance" in low or "balance" in low or "quota" in low:
        return False
    retry_keys = (
        "429", "too many requests", "限流",
        "timeout", "timed out", "超时", "cannot connect", "connection",
        "reset by peer", "temporarily", "unavailable", "internal server",
        "service unavailable", "502", "503", "504",
    )
    return any(k in low for k in retry_keys)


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
    # 代理地址（访问 Anthropic/OpenAI 等海外 API 时使用，可为空）
    proxy: str = ""
    # 计价（每百万 token 美元）；为空时按 cost_tier 估算
    input_per_1m: float = 0
    output_per_1m: float = 0
    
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
    error_code: str = ""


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
        self.max_fallback_attempts = 6
        self.health_check_interval = 300  # 5分钟
        
        # 统计
        self._call_history: List[Dict] = []
    
    def _load_config(self):
        """加载配置"""
        import os
        try:
            config = storage.read_json(self.config_path, encoding="utf-8-sig", default=None)
            if config is None:
                config = {}
            credentials = config.get("model_credentials", [])
            
            for cred in credentials:
                if cred.get("status") != "active":
                    continue
                
                model_name = cred["model_name"]
                # api_key 在 JSON 中可能为 null，统一归一化为字符串
                api_key = (cred.get("api_key") or "").strip()

                # 解析凭证来源：@keyring:xxx（系统密钥环）/ ${ENV}（环境变量）/ 明文（兼容）
                api_key = resolve_secret(api_key, warn_plaintext=False)
                if not api_key:  # 跳过无效凭证
                    continue

                # 代理地址（同样支持环境变量占位符）
                proxy = cred.get("proxy", "") or ""
                if proxy.startswith("${") and proxy.endswith("}"):
                    proxy = os.environ.get(proxy[2:-1], "")
                
                # 根据模型名称推断能力
                capabilities = self._infer_capabilities(model_name)
                complexity = self._infer_complexity(model_name)
                cost_tier = self._infer_cost_tier(model_name)
                context_window = self._infer_context_window(model_name)
                pricing = cred.get("pricing") or {}
                try:
                    input_per_1m = float(pricing.get("input_per_1m", 0) or 0)
                    output_per_1m = float(pricing.get("output_per_1m", 0) or 0)
                except (TypeError, ValueError):
                    input_per_1m = output_per_1m = 0
                
                self.models[model_name] = ModelInfo(
                    name=model_name,
                    provider=cred.get("provider", "openai"),
                    api_key=api_key,
                    base_url=cred.get("base_url", "https://api.openai.com/v1"),
                    capabilities=capabilities,
                    complexity_level=complexity,
                    cost_tier=cost_tier,
                    context_window=context_window,
                    proxy=proxy,
                    input_per_1m=input_per_1m,
                    output_per_1m=output_per_1m,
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
        # Anthropic Claude 系列：长文本创作与编辑能力突出
        if "claude" in name_lower:
            caps.extend(["creative", "writing", "editing", "quality"])
        if "opus" in name_lower:
            caps.append("reasoning")
        # Agnes 系列（apihub.agnes-ai.com）：长文本创作 + 图像/视频多模态
        if "agnes" in name_lower:
            caps.extend(["creative", "writing", "editing", "quality", "vision"])
        # NVIDIA NIM（build.nvidia.com / integrate.api.nvidia.com）：免费额度模型
        if name_lower.startswith("nvidia/") or "nemotron" in name_lower:
            caps.extend(["creative", "writing"])
            if "vl" in name_lower:
                caps.append("vision")
            if "super" in name_lower or "ultra" in name_lower:
                caps.extend(["reasoning", "quality", "editing"])
        if "llama" in name_lower:
            caps.extend(["creative", "writing"])
        
        # 去重（多规则可能命中同一能力）且保持顺序
        return list(dict.fromkeys(caps))
    
    def _infer_complexity(self, model_name: str) -> TaskComplexity:
        """推断模型适合的复杂度"""
        name_lower = model_name.lower()
        
        # Agnes 系列虽名为 flash，但为强通用模型，按复杂任务处理
        if "agnes" in name_lower:
            return TaskComplexity.COMPLEX
        # NVIDIA NIM：nemotron-super/ultra 为大模型，lightning/flash 走简单档
        if "nemotron" in name_lower or name_lower.startswith("nvidia/"):
            if "ultra" in name_lower or "super" in name_lower:
                return TaskComplexity.COMPLEX
            if "lightning" in name_lower or "nano" in name_lower or "flash" in name_lower:
                return TaskComplexity.SIMPLE
            return TaskComplexity.MEDIUM
        if "max" in name_lower or "235b" in name_lower or "opus" in name_lower:
            return TaskComplexity.COMPLEX
        elif "sonnet" in name_lower:
            return TaskComplexity.COMPLEX
        elif "r1" in name_lower:
            return TaskComplexity.REASONING
        elif "turbo" in name_lower or "flash" in name_lower or "haiku" in name_lower:
            return TaskComplexity.SIMPLE
        else:
            return TaskComplexity.MEDIUM
    
    def _infer_cost_tier(self, model_name: str) -> int:
        """推断成本等级 (1最便宜)"""
        name_lower = model_name.lower()
        
        if "agnes" in name_lower:
            return 5
        # NVIDIA NIM 免费额度 → 成本等级按最低档，路由时优先被选中
        if name_lower.startswith("nvidia/") or "nemotron" in name_lower:
            return 1
        if "max" in name_lower or "235b" in name_lower or "opus" in name_lower:
            return 8
        elif "r1" in name_lower:
            return 7
        elif "sonnet" in name_lower:
            return 6
        elif "v3" in name_lower:
            return 5
        elif "turbo" in name_lower or "flash" in name_lower or "haiku" in name_lower:
            return 2
        else:
            return 4
    
    def _infer_context_window(self, model_name: str) -> int:
        """推断上下文窗口"""
        name_lower = model_name.lower()
        
        if "agnes" in name_lower:
            # Agnes 3.0 系列 512K 上下文
            return 512000
        if "nemotron" in name_lower or name_lower.startswith("nvidia/"):
            # NIM 托管模型普遍 128K（lightning 30b 为 1M，保守取 128K）
            return 128000
        if "claude" in name_lower:
            # Claude 3.5 Sonnet / 3 Sonnet 均为 200K
            return 200000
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
    
    def _record_attempt(self, model_name: str, task_type: Optional[str],
                        result: Dict[str, Any], response_time: float,
                        fallback: bool, attempt: int) -> None:
        """P0-6：每次模型尝试都记账（成功/限流/超时/失败都留记录）。"""
        model = self.models.get(model_name)
        if not model:
            return
        status = "success" if result.get("success") else gateway.classify_error(result.get("error") or "")
        try:
            gateway.record_call(
                provider=model.provider, model=model_name, task_type=task_type or "",
                status=status, error=result.get("error") or "",
                prompt_tokens=int(result.get("prompt_tokens") or 0),
                completion_tokens=int(result.get("completion_tokens") or 0),
                latency_ms=int(response_time * 1000), fallback=fallback, attempt=attempt,
                cost_tier=model.cost_tier, input_per_1m=model.input_per_1m,
                output_per_1m=model.output_per_1m,
            )
        except Exception as e:  # 记账失败不能中断模型调用
            logger.warning("[model_router] 记账失败 %s: %s", model_name, e)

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
        last_error = ""
        retries = gateway.max_same_model_retries()

        # P0-6：额度检查在选模型之前，超限明确报错，不做静默降级
        try:
            gateway.check_quota()
        except gateway.QuotaExceeded as e:
            return ModelCallResult(
                success=False, error=str(e), error_code=gateway.QuotaExceeded.code,
                original_model=original_model or "")
        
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
            
            # 调用模型：瞬时类错误（余额误判/限流/网络抖动）同模型重试（默认 3 次），再切换模型
            last_result = None
            for r in range(retries):
                start_time = datetime.now()
                result = await self._call_model(model_name, prompt, max_tokens, messages=messages, **kwargs)
                response_time = (datetime.now() - start_time).total_seconds()
                
                # 更新统计
                self._update_model_stats(model_name, result["success"], response_time, result.get("error") or "")
                is_fallback = (model_name != original_model) if original_model else attempts > 1
                self._record_attempt(model_name, task_type, result, response_time,
                                     is_fallback, (attempts - 1) * retries + r + 1)
                
                if result["success"]:
                    return ModelCallResult(
                        success=True,
                        content=result["content"],
                        model_used=model_name,
                        response_time=response_time,
                        fallback_used=(model_name != original_model) if original_model else False,
                        original_model=original_model or ""
                    )
                
                last_result = result
                if r < retries - 1 and _is_retryable_error(result.get("error") or ""):
                    await asyncio.sleep(0.6 * (r + 1))
                    continue
                break  # 非瞬时错误或重试用尽 → 切换模型
            
            # 失败，准备故障转移
            exclude_models.append(model_name)
            preferred_model = None  # 清除首选，让路由选择下一个
            last_error = (last_result or {}).get("error") or last_error
            
            if not self.enable_fallback:
                break
        
        detail = f"（最近失败：{last_error}）" if last_error else ""
        return ModelCallResult(
            success=False,
            error=f"所有模型尝试失败，已尝试: {exclude_models}{detail}",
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
        """实际调用模型API（非流式，自动适配 OpenAI 兼容 / Anthropic 协议）"""
        model = self.models.get(model_name)
        if not model:
            return {"success": False, "error": f"模型 {model_name} 不存在"}

        # 上游硬上限：超出会直接 400（max_tokens exceeds the limit），整条降级链被拖垮。
        # 写作链路传 8192，落到上限 4096 的通道时必然失败，这里统一裁剪。
        max_tokens = self._clamp_max_tokens(model_name, max_tokens)

        url, headers, body = self._build_http_request(model, prompt, max_tokens, messages)

        try:
            timeout = aiohttp.ClientTimeout(total=gateway.call_timeout_sec())
            async with aiohttp.ClientSession(timeout=timeout, trust_env=True) as session:
                post_kwargs = {"json": body, "headers": headers}
                if model.proxy:
                    post_kwargs["proxy"] = model.proxy
                async with session.post(url, **post_kwargs) as resp:
                    result = await resp.json()
                    if resp.status != 200 or "error" in result:
                        logger.error("[model_router] %s non-stream HTTP %s: %s", model_name, resp.status, str(result)[:500])

                    if model.provider == "anthropic":
                        return self._parse_anthropic_response(resp.status, result)
                    if model.provider == "gemini":
                        return self._parse_gemini_response(resp.status, result)
                    return self._parse_openai_response(resp.status, result)

        except asyncio.TimeoutError:
            return {"success": False, "error": "请求超时"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ========== 协议适配 ==========

    def _build_http_request(
        self,
        model: ModelInfo,
        prompt: str,
        max_tokens: int,
        messages: List[Dict[str, str]] = None,
        stream: bool = False,
    ) -> tuple:
        """
        构建 HTTP 请求 (url, headers, body)，根据 provider 自动适配协议。

        Returns:
            (url, headers, body)
        """
        if not messages:
            messages = [{"role": "user", "content": prompt}]

        if model.provider == "anthropic":
            # Anthropic Messages API: https://api.anthropic.com/v1/messages
            url = f"{model.base_url.rstrip('/')}/messages"
            headers = {
                "x-api-key": model.api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            }
            # 抽取 system 消息为独立字段
            system_parts = [m["content"] for m in messages if m.get("role") == "system"]
            chat_messages = [
                {"role": m["role"], "content": m["content"]}
                for m in messages
                if m.get("role") in ("user", "assistant") and m.get("content")
            ]
            if not chat_messages:
                chat_messages = [{"role": "user", "content": prompt}]
            body = {
                "model": model.name,
                "messages": chat_messages,
                "max_tokens": max_tokens,
            }
            if stream:
                body["stream"] = True
            if system_parts:
                body["system"] = "\n\n".join(system_parts)
            return url, headers, body

        if model.provider == "gemini":
            # Google Gemini API: /v1beta/models/{model}:generateContent
            url = f"{model.base_url.rstrip('/')}/v1beta/models/{model.name}:generateContent"
            if stream:
                url += "?alt=sse"
            headers = {
                "x-goog-api-key": model.api_key,
                "Content-Type": "application/json",
            }
            # 抽取 system 消息
            system_parts = [m["content"] for m in messages if m.get("role") == "system"]
            chat_messages = [
                {"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
                for m in messages
                if m.get("role") in ("user", "assistant") and m.get("content")
            ]
            if not chat_messages:
                chat_messages = [{"role": "user", "parts": [{"text": prompt}]}]
            body = {
                "contents": chat_messages,
                "generationConfig": {"maxOutputTokens": max_tokens},
            }
            if system_parts:
                body["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_parts)}]}
            return url, headers, body

        # 默认：OpenAI 兼容协议 (/chat/completions)
        url = f"{model.base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {model.api_key}",
            "Content-Type": "application/json"
        }
        body = {
            "model": model.name,
            "messages": messages,
            "max_tokens": max_tokens
        }
        if stream:
            body["stream"] = True
        return url, headers, body

    # 已知上游硬上限（超出直接 400，不是软失败）
    HARD_MAX_TOKENS = {
        "agnes-3.0-flash": 4096,
    }

    def _clamp_max_tokens(self, model_name: str, max_tokens: int) -> int:
        """按上游硬上限裁剪 max_tokens，避免整条降级链因一个 400 全部失败。"""
        limit = self.HARD_MAX_TOKENS.get(model_name)
        if limit and max_tokens > limit:
            logger.warning("[model_router] %s 上限 %s，max_tokens %s 已裁剪", model_name, limit, max_tokens)
            return limit
        return max_tokens

    @staticmethod
    def _usage_dict(prompt_tokens: int = 0, completion_tokens: int = 0, total_tokens: int = 0) -> Dict[str, int]:
        prompt = max(0, int(prompt_tokens or 0))
        completion = max(0, int(completion_tokens or 0))
        return {
            "prompt_tokens": prompt,
            "completion_tokens": completion,
            "total_tokens": max(0, int(total_tokens or 0)) or (prompt + completion),
        }

    def _parse_openai_response(self, status: int, result: Dict[str, Any]) -> Dict[str, Any]:
        """解析 OpenAI 兼容响应"""
        if "choices" in result and result["choices"]:
            msg = result["choices"][0].get("message", {})
            content = msg.get("content", "") or ""
            usage = result.get("usage") or {}
            tokens = self._usage_dict(
                usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0),
                usage.get("total_tokens", 0))
            if not content:
                # 推理模型 reasoning_content 过长耗尽 max_tokens 时 content 为空。
                # 不能让推理链冒充正文：否则 success=True 会掩盖失败，且路由的换模型兜底永不触发。
                reasoning = msg.get("reasoning_content") or ""
                reason = result["choices"][0].get("finish_reason", "")
                if reasoning:
                    return {
                        "success": False,
                        "error": f"模型只输出了推理内容、正文为空（reasoning {len(reasoning)} 字符，finish_reason={reason}），推理已耗尽额度",
                    }
                if reason == "length":
                    return {"success": False, "error": "模型推理输出过长，max_tokens 不足（推理已占用全部额度，正文为空）；请调大 max_tokens 或缩短输入"}
                return {"success": False, "error": "模型返回空内容", **tokens}
            return {"success": True, "content": content, **tokens}
        if "error" in result:
            err = result["error"]
            return {"success": False, "error": err.get("message", str(err)) if isinstance(err, dict) else str(err)}
        return {"success": False, "error": f"HTTP {status} 未知响应格式: {str(result)[:200]}"}

    def _parse_anthropic_response(self, status: int, result: Dict[str, Any]) -> Dict[str, Any]:
        """解析 Anthropic Messages API 响应"""
        if status == 200 and "content" in result:
            texts = [
                block.get("text", "")
                for block in result.get("content", [])
                if block.get("type") == "text"
            ]
            usage = result.get("usage") or {}
            tokens = self._usage_dict(
                usage.get("input_tokens", 0), usage.get("output_tokens", 0))
            return {"success": True, "content": "".join(texts), **tokens}
        if "error" in result:
            err = result["error"]
            return {"success": False, "error": err.get("message", str(err)) if isinstance(err, dict) else str(err)}
        return {"success": False, "error": f"HTTP {status} 未知响应格式: {str(result)[:200]}"}

    def _parse_gemini_response(self, status: int, result: Dict[str, Any]) -> Dict[str, Any]:
        """解析 Google Gemini generateContent 响应"""
        candidates = result.get("candidates") or []
        if candidates:
            parts = (candidates[0].get("content") or {}).get("parts") or []
            text = "".join(p.get("text", "") for p in parts if p.get("text"))
            if text:
                usage = result.get("usageMetadata") or {}
                tokens = self._usage_dict(
                    usage.get("promptTokenCount", 0), usage.get("candidatesTokenCount", 0),
                    usage.get("totalTokenCount", 0))
                return {"success": True, "content": text, **tokens}
        if "error" in result:
            err = result["error"]
            return {"success": False, "error": err.get("message", str(err)) if isinstance(err, dict) else str(err)}
        if candidates and candidates[0].get("finishReason"):
            return {"success": False, "error": f"生成未完成: {candidates[0].get('finishReason')}"}
        return {"success": False, "error": f"HTTP {status} 未知响应格式: {str(result)[:200]}"}

    # ========== 流式调用 ==========

    async def call_stream(
        self,
        prompt: str = None,
        task_type: str = None,
        complexity: TaskComplexity = None,
        role: str = None,
        preferred_model: str = None,
        max_tokens: int = 4096,
        messages: List[Dict[str, str]] = None,
        **kwargs
    ):
        """
        流式调用模型（自动路由 + 故障转移）

        以异步生成器方式产出事件字典：
        - {"type": "model", "model": 模型名}   本次实际使用的模型
        - {"type": "delta", "content": 文本增量} 正文增量
        - {"type": "done", "model": 模型名}    正常结束
        - {"type": "error", "error": 错误信息}  失败
        """
        exclude_models = []
        original_model = preferred_model
        attempts = 0
        model_errors = {}
        out_chars = 0
        prompt_est = len((prompt or "") + json.dumps(messages or [], ensure_ascii=False)) // 4
        retries = gateway.max_same_model_retries()

        # P0-6：流式调用同样先过额度
        try:
            gateway.check_quota()
        except gateway.QuotaExceeded as e:
            yield {"type": "error", "error": str(e), "error_code": gateway.QuotaExceeded.code}
            return

        while attempts < self.max_fallback_attempts:
            attempts += 1

            model_name = self.select_model(
                task_type=task_type,
                complexity=complexity,
                role=role,
                preferred_model=preferred_model,
                exclude_models=exclude_models
            )

            if not model_name:
                yield {"type": "error", "error": "没有可用的模型"}
                return

            yield {"type": "model", "model": model_name}

            # 瞬时类错误（余额误判/限流/网络抖动）同模型重试（默认 3 次），再切换模型
            last_error = ""
            for r in range(retries):
                start_time = datetime.now()
                got_delta = False
                stream_failed = False
                error_msg = ""

                try:
                    async for event in self._call_model_stream(
                        model_name, prompt or "", max_tokens, messages=messages, **kwargs
                    ):
                        if event.get("type") == "delta":
                            got_delta = True
                            out_chars += len(event.get("content") or "")
                            yield event
                        elif event.get("type") == "error":
                            stream_failed = True
                            error_msg = event.get("error", "流式调用失败")
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    stream_failed = True
                    error_msg = str(e)

                response_time = (datetime.now() - start_time).total_seconds()
                self._update_model_stats(model_name, not stream_failed, response_time)
                # 流式响应不返回 usage，按字符数估算 token（约 4 字符/token），口径标注为估算
                model = self.models.get(model_name)
                if model:
                    try:
                        gateway.record_call(
                            provider=model.provider, model=model_name,
                            task_type=task_type or "",
                            status="success" if not stream_failed else gateway.classify_error(error_msg),
                            error=error_msg,
                            prompt_tokens=prompt_est,
                            completion_tokens=(out_chars + 3) // 4,
                            latency_ms=int(response_time * 1000),
                            fallback=((model_name != original_model) if original_model else attempts > 1),
                            attempt=(attempts - 1) * retries + r + 1,
                            cost_tier=model.cost_tier,
                            input_per_1m=model.input_per_1m, output_per_1m=model.output_per_1m,
                        )
                    except Exception as e:  # noqa: BLE001
                        logger.warning("[model_router] 流式记账失败 %s: %s", model_name, e)

                if not stream_failed:
                    yield {"type": "done", "model": model_name}
                    return

                # 已经吐过内容后中途失败，无法干净地切换模型，直接报错
                if got_delta:
                    yield {"type": "error", "error": f"生成中断: {error_msg}"}
                    return

                last_error = error_msg
                model_errors[model_name] = error_msg
                if r < retries - 1 and _is_retryable_error(error_msg):
                    yield {"type": "retry", "model": model_name, "attempt": r + 2}
                    await asyncio.sleep(0.6 * (r + 1))
                    continue
                break  # 非瞬时错误或重试用尽 → 切换模型

            # 尚未产生内容 → 故障转移到下一个模型
            exclude_models.append(model_name)
            preferred_model = None
            if not self.enable_fallback:
                break

        yield {"type": "error", "error": f"所有模型尝试失败，已尝试: {exclude_models}（各模型错误: {json.dumps(model_errors, ensure_ascii=False)[:600]}）"}

    async def _call_model_stream(
        self,
        model_name: str,
        prompt: str,
        max_tokens: int,
        messages: List[Dict[str, str]] = None,
        **kwargs
    ):
        """
        实际流式调用，逐块产出事件：
        - {"type": "delta", "content": ...}
        - {"type": "error", "error": ...}
        （正常结束由生成器自然结束表示）
        """
        model = self.models.get(model_name)
        if not model:
            yield {"type": "error", "error": f"模型 {model_name} 不存在"}
            return

        url, headers, body = self._build_http_request(
            model, prompt, max_tokens, messages, stream=True
        )

        timeout = aiohttp.ClientTimeout(total=gateway.stream_timeout_sec(), sock_read=gateway.stream_read_timeout_sec())
        try:
            async with aiohttp.ClientSession(timeout=timeout, trust_env=True) as session:
                post_kwargs = {"json": body, "headers": headers}
                if model.proxy:
                    post_kwargs["proxy"] = model.proxy

                async with session.post(url, **post_kwargs) as resp:
                    if resp.status != 200:
                        error_text = await resp.text()
                        logger.error("[model_router] %s HTTP %s: %s", model_name, resp.status, error_text[:500])
                        yield {"type": "error", "error": f"HTTP {resp.status}: {error_text[:300]}"}
                        return

                    if model.provider == "anthropic":
                        async for event in self._iter_anthropic_sse(resp):
                            yield event
                    elif model.provider == "gemini":
                        async for event in self._iter_gemini_sse(resp):
                            yield event
                    else:
                        async for event in self._iter_openai_sse(resp):
                            yield event

        except asyncio.CancelledError:
            raise
        except asyncio.TimeoutError:
            yield {"type": "error", "error": "请求超时"}
        except Exception as e:
            yield {"type": "error", "error": str(e)}

    async def _iter_openai_sse(self, resp) -> Dict[str, Any]:
        """解析 OpenAI 兼容 SSE 流: data: {json} ... data: [DONE]"""
        async for raw_line in resp.content:
            line = raw_line.decode("utf-8", errors="ignore").strip()
            if not line or not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if payload == "[DONE]":
                return
            try:
                chunk = json.loads(payload)
            except json.JSONDecodeError:
                continue
            # v1.64：显式处理 SSE 帧内的 error（OpenAI 兼容供应商以 HTTP 200 + error 帧返回业务错误）
            if chunk.get("error"):
                err = chunk["error"]
                err_text = err.get("message", str(err)) if isinstance(err, dict) else str(err)
                logger.error("[model_router] %s SSE error: %s", resp.url, str(chunk)[:500])
                yield {"type": "error", "error": f"{err_text}"}
                return
            choices = chunk.get("choices") or []
            if not choices:
                continue
            delta = choices[0].get("delta") or {}
            text = delta.get("content")
            if text:
                yield {"type": "delta", "content": text}

    async def _iter_anthropic_sse(self, resp) -> Dict[str, Any]:
        """
        解析 Anthropic SSE 流。
        Anthropic 的事件形如：
            event: content_block_delta
            data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"..."}}
        """
        current_event = ""
        async for raw_line in resp.content:
            line = raw_line.decode("utf-8", errors="ignore").strip()
            if not line:
                continue
            if line.startswith("event:"):
                current_event = line[6:].strip()
                continue
            if not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            try:
                data = json.loads(payload)
            except json.JSONDecodeError:
                continue

            event_type = data.get("type", current_event)

            if event_type == "content_block_delta":
                delta = data.get("delta") or {}
                if delta.get("type") == "text_delta" and delta.get("text"):
                    yield {"type": "delta", "content": delta["text"]}
            elif event_type == "message_stop":
                return
            elif event_type == "error":
                err = data.get("error") or {}
                yield {"type": "error", "error": err.get("message", str(data)[:300])}

    
    def _update_model_stats(self, model_name: str, success: bool, response_time: float, error: str = ""):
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
        
        # 余额不足 / 配额耗尽：重试无意义，直接熔断（整进程内不再选择该模型）
        low_err = (error or "").lower()
        if "402" in error or "insufficient balance" in low_err or "quota" in low_err:
            model.status = ModelStatus.UNHEALTHY
            model.consecutive_failures = 999
            logger.warning(f"模型 {model_name} 余额不足/配额耗尽，已熔断跳过（充值后可重启恢复）")
            return
        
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
    
    async def _iter_gemini_sse(self, resp) -> Dict[str, Any]:
        """
        解析 Google Gemini SSE 流（streamGenerateContent）。
        事件形如: data: {"candidates":[{"content":{"parts":[{"text":"..."}]}}]}
        """
        async for raw_line in resp.content:
            line = raw_line.decode("utf-8", errors="ignore").strip()
            if not line or not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if payload == "[DONE]":
                return
            try:
                chunk = json.loads(payload)
            except json.JSONDecodeError:
                continue
            candidates = chunk.get("candidates") or []
            if not candidates:
                continue
            parts = (candidates[0].get("content") or {}).get("parts") or []
            text = "".join(p.get("text", "") for p in parts if p.get("text"))
            if text:
                yield {"type": "delta", "content": text}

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
