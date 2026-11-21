# -*- coding: utf-8 -*-
"""
模型管理器 - 多模型调度和路由

提供：
- 模型配置管理
- API调用封装
- 智能路由（自动选择和故障转移）
"""
import json
import asyncio
import logging
import time
import aiohttp
from typing import Dict, List, Optional, Any
from src.core import storage
from src.core import model_gateway as gateway
from functools import lru_cache
from .model_router import ModelRouter, TaskComplexity, ModelCallResult
from .secret_store import resolve_secret


# Session 池 - 复用 HTTP sessions 避免内存泄漏
_session_cache: Dict[str, aiohttp.ClientSession] = {}
_session_lock = None


def _get_session(base_url: str = None) -> aiohttp.ClientSession:
    """获取或创建复用的 session"""
    global _session_cache
    cache_key = base_url or "default"

    if cache_key not in _session_cache or _session_cache[cache_key].closed:
        timeout = aiohttp.ClientTimeout(total=120)
        _session_cache[cache_key] = aiohttp.ClientSession(timeout=timeout)

    return _session_cache[cache_key]


async def close_all_sessions():
    """关闭所有 session（应用退出时调用）"""
    global _session_cache
    for session in _session_cache.values():
        if not session.closed:
            await session.close()
    _session_cache.clear()


class ModelManager:
    """模型管理器"""

    def __init__(self, config_path="config/agent-config.json", enable_router: bool = True):
        self.config = {}
        self.credentials = {}
        self.role_model_map = {}
        self._load_config(config_path)

        # 初始化路由器
        self.enable_router = enable_router
        self.router = None
        if enable_router:
            self.router = ModelRouter(config_path)
    
    def _load_config(self, config_path):
        import os
        # 首次运行引导：config/agent-config.json 不入库（避免密钥泄露），
        # 缺失时从同目录 agent-config.example.json 复制一份占位配置，用户再填密钥。
        if not storage.exists(config_path):
            example = os.path.join(os.path.dirname(config_path), "agent-config.example.json")
            if storage.exists(example):
                try:
                    storage.make_dirs(os.path.dirname(config_path))
                    storage.copy(example, config_path)
                    logging.getLogger(__name__).info(
                        "未找到 %s，已从 agent-config.example.json 创建（请填入 API Key 或用环境变量注入）",
                        config_path,
                    )
                except Exception as _e:  # noqa: BLE001
                    logging.getLogger(__name__).warning("创建模型配置失败: %s", _e)
        try:
            self.config = storage.read_json(config_path, encoding="utf-8-sig", default=None) or {}
            
            # 处理模型凭证，支持环境变量
            creds = []
            for c in self.config.get("model_credentials", []):
                # 注意：JSON 中 api_key / proxy 可能为 null（见 config/agent-config.json），
                # 直接 .startswith 会抛 AttributeError 并导致整份配置加载失败（无任何可用凭证）
                api_key = (c.get("api_key") or "").strip()
                # 解析凭证来源（优先级）：
                #   @keyring:xxx      -> 系统密钥环（推荐，密钥不落盘）
                #   ${ENV_VAR}        -> 环境变量
                #   明文              -> 兼容老配置，打告警提示迁移
                api_key = resolve_secret(api_key)
                if api_key:  # 只添加有效凭证
                    c["api_key"] = api_key
                    # 处理代理
                    proxy = (c.get("proxy") or "").strip()
                    if proxy.startswith("${") and proxy.endswith("}"):
                        proxy = os.environ.get(proxy[2:-1], "") or ""
                    c["proxy"] = proxy
                    creds.append(c)
            
            self.credentials = {c["model_name"]: c for c in creds}
            self.role_model_map = self.config.get("role_model_mapping", {})
            
            # 默认模型：显式声明的 default_model > 常用优先表里有凭证的 > 第一个有凭证的 > 兜底
            # 曾经写死 "gpt-4o-mini"，而该模型在默认配置里没有凭证，
            # 导致所有用 default_model 的功能（连贯性检查等）静默失败。
            declared = str(self.config.get("default_model") or "").strip()
            preferred = ["glm-5.3", "glm-5.2", "deepseek-v4-flash"]
            if declared and declared in self.credentials:
                self.default_model = declared
            else:
                pick = next((m for m in preferred if m in self.credentials), None)
                if not pick and self.credentials:
                    pick = next(iter(self.credentials))
                self.default_model = pick or "gpt-4o-mini"
        except Exception as e:
            # 用 logger 而非 print：启动日志结构化，便于排查「无任何可用模型」的根因
            logging.getLogger(__name__).warning("加载模型配置失败 (%s)：%s", config_path, e)
    
    def get_model_for_role(self, role: str) -> str:
        return self.role_model_map.get(role, self.default_model)
    
    def _record_direct(self, model_name: str, cred: Dict[str, Any],
                       result: Dict[str, Any], elapsed: float, fallback: bool) -> None:
        """P0-6：未启用 router 的直连路径也要记账，避免成本口径漏账。"""
        try:
            gateway.record_call(
                provider=str(cred.get("provider", "openai")),
                model=model_name,
                task_type="",
                status="success" if result.get("success") else gateway.classify_error(result.get("error") or ""),
                error=result.get("error") or "",
                prompt_tokens=int(result.get("prompt_tokens") or 0),
                completion_tokens=int(result.get("completion_tokens") or 0),
                latency_ms=int(elapsed * 1000),
                fallback=fallback,
                cost_tier=int(cred.get("cost_tier") or 5),
                input_per_1m=float((cred.get("pricing") or {}).get("input_per_1m", 0) or 0),
                output_per_1m=float((cred.get("pricing") or {}).get("output_per_1m", 0) or 0),
            )
        except Exception as e:  # noqa: BLE001
            logging.getLogger(__name__).warning("直连模型记账失败 %s: %s", model_name, e)

    async def call_model(self, model_name: str, prompt: str, single_timeout: int = 30, **kwargs) -> Dict[str, Any]:
        """
        调用模型（支持自动路由）
        
        如果启用了路由器，会自动进行故障转移
        """
        # 优先使用路由器
        if self.enable_router and self.router:
            # 从kwargs中提取max_tokens，避免重复传递
            max_tokens = kwargs.pop("max_tokens", 4096)
            result = await self.router.call(
                prompt=prompt,
                preferred_model=model_name,
                max_tokens=max_tokens,
                **kwargs
            )
            
            return {
                "success": result.success,
                "response": result.content if result.success else None,
                "error": result.error if not result.success else None,
                "model_used": result.model_used,
                "fallback_used": result.fallback_used,
                "original_model": result.original_model,
                "error_code": result.error_code,
            }
        
        # 直接调用（不使用路由器）
        cred = self.credentials.get(model_name)
        if not cred:
            return {"success": False, "error": f"No credentials for {model_name}"}
        # P0-6：直连路径同样先过额度
        try:
            gateway.check_quota()
        except gateway.QuotaExceeded as e:
            return {"success": False, "error": str(e),
                    "error_code": gateway.QuotaExceeded.code}
        provider = str(cred.get("provider", "openai") or "openai").strip()
        # 单模型给 30 秒：实测 glm-5.3 的 900 token 输出要 13 秒、短问答波动到 28 秒，
        # 18 秒会把本来能成的请求判死；又不能让单次无上限，否则限流时一直挂住。
        started = time.perf_counter()
        result = await self._call_with_timeout(cred, provider, prompt, timeout=single_timeout, **kwargs)
        self._record_direct(model_name, cred, result, time.perf_counter() - started, False)
        if result.get("success"):
            return result

        # 直连路径没有故障转移，429/TPM 超限时调用方只能落模板。
        # 这里对限流/超时做一次换模型重试，避免一次限流就让整块功能退化成假数据。
        err = str(result.get("error") or "").lower()
        if any(k in err for k in ("rate_limit", "tpm", "rpm", "429", "quota", "exceed", "timeout")):
            # 只换一次：30s×2 = 60s，还能落在外层 75s 的预算内。
            # 之前 4 个候选 ×18s 合计 72s，外层 40s 一到就被砍断，
            # 换模型这条路根本没机会跑完，作者只看到「模型未返回」。
            for alt in ("glm-5.2", "nvidia/nemotron-3.5-lightning-30b-a3b", "glm-5.3"):
                if alt == model_name or alt not in self.credentials:
                    continue
                alt_cred = self.credentials.get(alt) or {}
                alt_provider = str(alt_cred.get("provider", "openai") or "openai").strip()
                alt_started = time.perf_counter()
                alt_result = await self._call_with_timeout(alt_cred, alt_provider, prompt, timeout=single_timeout, **kwargs)
                self._record_direct(alt, alt_cred, alt_result, time.perf_counter() - alt_started, True)
                if alt_result.get("success"):
                    alt_result["fallback_from"] = model_name
                    return alt_result
                break
        if not result.get("success"):
            result["error"] = self.humanize_error(result.get("error"))
        return result

    @staticmethod
    def humanize_error(error) -> str:
        """把供应商的原始报错转成作者能看懂的一句话。

        网关有时把错误塞成 dict 字符串（{'error': {'message': 'inference exceeds tpm/rpm limit',
        'code': 'insufficient_quota'}}），直接回显到界面上就是一段看不懂的 JSON。
        """
        s = str(error or "").strip()
        low = s.lower()
        if any(k in low for k in ("insufficient_quota", "rate_limit", "tpm", "rpm", "quota", "429", "exceed")):
            return "模型额度已用尽或触发限流，请等 1–2 分钟再试"
        return s

    async def _call_with_timeout(self, cred: Dict[str, Any], provider: str, prompt: str, timeout: int, **kwargs) -> Dict[str, Any]:
        try:
            return await asyncio.wait_for(self._call_by_provider(cred, provider, prompt, **kwargs), timeout=timeout)
        except asyncio.TimeoutError:
            return {"success": False, "error": f"timeout after {timeout}s"}

    async def _call_by_provider(self, cred: Dict[str, Any], provider: str, prompt: str, **kwargs) -> Dict[str, Any]:
        try:
            # 除 anthropic / gemini / zhipu 外，配置里出现的 provider 都走 OpenAI 兼容格式；
            # 「日日新」承接了 glm-5.x、deepseek-v4-flash、kimi-k3 等一大批可用模型，
            # 早前不在白名单里，导致非路由调用一律 Unknown provider。
            if provider.lower() in ["openai", "iflow", "nvidia", "deepseek", "tencent", "agnes", "日日新"]:
                # 这些 provider 都是 OpenAI 兼容格式
                return await self._call_openai(cred, prompt, **kwargs)
            elif provider == "zhipu":
                return await self._call_zhipu(cred, prompt, **kwargs)
            else:
                return {"success": False, "error": f"Unknown provider: {provider}"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    # ========== 流式调用 ==========

    async def call_model_stream(self, model_name: str, prompt: str, **kwargs):
        """
        流式调用模型（支持自动路由与故障转移）

        异步生成器，产出与 ModelRouter.call_stream 相同的事件字典：
        - {"type": "model", "model": ...}
        - {"type": "delta", "content": ...}
        - {"type": "done", "model": ...}
        - {"type": "error", "error": ...}

        非流式 call_model 的平行接口，不改变原有调用链行为。
        """
        if self.enable_router and self.router:
            max_tokens = kwargs.pop("max_tokens", 4096)
            got_delta = False
            async for event in self.router.call_stream(
                prompt=prompt,
                preferred_model=model_name,
                max_tokens=max_tokens,
                **kwargs
            ):
                if event.get("type") == "delta":
                    got_delta = True
                yield event
            # v1.46：部分供应商（如 deepseek 经代理）SSE 流式可能返回空内容；
            # 零 delta 时降级为非流式调用补发一次完整响应，避免对话/写作静默失败。
            if not got_delta:
                result = await self.call_model(model_name, prompt, max_tokens=max_tokens, **kwargs)
                if result.get("success") and result.get("response"):
                    yield {"type": "delta", "content": result["response"]}
                else:
                    yield {"type": "error", "error": result.get("error", "流式调用无返回且非流式降级失败")}
            return

        # 未启用路由器：没有可复用的直连流式实现，降级为一次性返回
        cred = self.credentials.get(model_name)
        if not cred:
            yield {"type": "error", "error": f"No credentials for {model_name}"}
            return
        result = await self.call_model(model_name, prompt, **kwargs)
        if result.get("success"):
            content = result.get("response") or ""
            if content:
                yield {"type": "model", "model": model_name}
                yield {"type": "delta", "content": content}
                yield {"type": "done", "model": model_name}
        else:
            yield {"type": "error", "error": result.get("error", "调用失败")}

    # ========== 智能路由接口 ==========
    
    async def call_with_routing(
        self,
        prompt: str,
        task_type: str = None,
        complexity: TaskComplexity = None,
        role: str = None,
        preferred_model: str = None,
        **kwargs
    ) -> ModelCallResult:
        """
        智能路由调用
        
        自动选择最佳模型，支持故障转移
        
        Args:
            prompt: 提示词
            task_type: 任务类型 (write_chapter, world_building, etc.)
            complexity: 任务复杂度
            role: 角色名称
            preferred_model: 首选模型
            
        Returns:
            ModelCallResult
        """
        if not self.router:
            # 没有路由器，直接调用
            model_name = preferred_model or self.get_model_for_role(role or "")
            result = await self.call_model(model_name, prompt, **kwargs)
            return ModelCallResult(
                success=result.get("success", False),
                content=result.get("response", ""),
                model_used=model_name,
                error=result.get("error", "")
            )
        
        return await self.router.call(
            prompt=prompt,
            task_type=task_type,
            complexity=complexity,
            role=role,
            preferred_model=preferred_model,
            **kwargs
        )
    
    async def health_check(self) -> Dict[str, str]:
        """健康检查所有模型"""
        if self.router:
            return {k: v.value for k, v in await self.router.health_check()}
        return {}
    
    def get_available_models(self) -> List[str]:
        """获取可用模型列表"""
        if self.router:
            return self.router.get_available_models()
        return list(self.credentials.keys())
    
    def get_routing_stats(self) -> Dict[str, Any]:
        """获取路由统计"""
        if self.router:
            return self.router.get_stats()
        return {}
    
    # ========== 原始API调用方法 ==========
    
    async def _call_iflow(self, cred, prompt, **kwargs):
        """iFlow API (OpenAI兼容)"""
        base_url = cred.get("base_url", "https://apis.iflow.cn/v1")
        url = f"{base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {cred['api_key']}",
            "Content-Type": "application/json"
        }
        data = {
            "model": cred["model_name"],
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": kwargs.get("max_tokens", 8192)
        }
        session = _get_session(base_url)
        async with session.post(url, json=data, headers=headers) as resp:
            result = await resp.json()
            if "choices" in result:
                return {"success": True, "response": result["choices"][0]["message"]["content"]}
            return {"success": False, "error": str(result)}

    async def _call_zhipu(self, cred, prompt, **kwargs):
        url = "https://open.bigmodel.cn/api/paas/v4/chat/completions"
        headers = {"Authorization": f"Bearer {cred['api_key']}", "Content-Type": "application/json"}
        data = {"model": cred["model_name"], "messages": [{"role": "user", "content": prompt}]}
        session = _get_session()
        async with session.post(url, json=data, headers=headers) as resp:
            result = await resp.json()
            if "choices" in result:
                usage = result.get("usage") or {}
                return {"success": True, "response": result["choices"][0]["message"]["content"],
                        "prompt_tokens": int(usage.get("prompt_tokens", 0) or 0),
                        "completion_tokens": int(usage.get("completion_tokens", 0) or 0)}
            return {"success": False, "error": str(result)}

    async def _call_openai(self, cred, prompt, **kwargs):
        base = cred.get("base_url", "https://api.openai.com/v1").rstrip("/")
        url = f"{base}/chat/completions"
        headers = {"Authorization": f"Bearer {cred['api_key']}", "Content-Type": "application/json"}
        data = {"model": cred["model_name"], "messages": [{"role": "user", "content": prompt}]}
        session = _get_session()
        async with session.post(url, json=data, headers=headers) as resp:
            result = await resp.json()
            if "choices" in result:
                usage = result.get("usage") or {}
                return {"success": True, "response": result["choices"][0]["message"]["content"],
                        "prompt_tokens": int(usage.get("prompt_tokens", 0) or 0),
                        "completion_tokens": int(usage.get("completion_tokens", 0) or 0)}
            return {"success": False, "error": str(result)}
