# -*- coding: utf-8 -*-
"""
公共AI客户端 - 支持WorkBuddy、DeepSeek和NVIDIA NIM
"""
import logging
import aiohttp
import json
from src.core.secret_store import resolve_secret

logger = logging.getLogger(__name__)

# WorkBuddy配置（腾讯Copilot，白嫖模型额度；token 模式只发 Authorization，stream 必须 true，UA 需带版本号）
WORKBUDDY_BASE_URL = "https://copilot.tencent.com"
WORKBUDDY_MODEL = "deepseek-v4.1-flash"
WORKBUDDY_USER_AGENT = "CLI/unknown CodeBuddy/2.137.1"

# DeepSeek配置（OpenAI兼容格式）
DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"
DEEPSEEK_MODEL = "deepseek-chat"

# NVIDIA配置
NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"
NVIDIA_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"
NVIDIA_PROXY = ""  # 直连可用；如需代理再设置 http://127.0.0.1:4780


async def call_workbuddy_ai(prompt: str, max_tokens: int = 800, temperature: float = 0.8) -> str:
    """
    调用WorkBuddy AI生成（白嫖腾讯Copilot额度）
    
    Args:
        prompt: 提示词
        max_tokens: 最大生成token数
        temperature: 创造力温度
    
    Returns:
        AI生成的文本
    
    Raises:
        Exception: 调用失败时抛出
    """
    api_key = resolve_secret("@keyring:workbuddy")
    if not api_key:
        raise Exception("WorkBuddy未登录，请先在设置里登录WorkBuddy账号")
    
    url = f"{WORKBUDDY_BASE_URL}/v2/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "User-Agent": WORKBUDDY_USER_AGENT,
        "x-product": "SaaS",
    }
    payload = {
        "model": WORKBUDDY_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": temperature,
        "stream": True,  # WorkBuddy必须流式，不支持非流式
    }
    
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(url, headers=headers, json=payload) as resp:
            if resp.status != 200:
                error_text = await resp.text()
                logger.error(f"WorkBuddy API错误: {resp.status} - {error_text}")
                raise Exception(f"AI调用失败: HTTP {resp.status}")
            
            # 解析SSE流式响应
            content = ""
            async for line in resp.content:
                line = line.decode('utf-8').strip()
                if not line or not line.startswith('data: '):
                    continue
                data_str = line[6:]
                if data_str == '[DONE]':
                    break
                try:
                    data = json.loads(data_str)
                    if 'choices' in data and len(data['choices']) > 0:
                        delta = data['choices'][0].get('delta', {})
                        if 'content' in delta:
                            content += delta['content']
                except:
                    pass
            
            if not content:
                raise Exception("AI返回空内容")
            return content


async def call_deepseek_ai(prompt: str, max_tokens: int = 800, temperature: float = 0.8) -> str:
    """
    调用DeepSeek AI生成
    
    Args:
        prompt: 提示词
        max_tokens: 最大生成token数
        temperature: 创造力温度
    
    Returns:
        AI生成的文本
    
    Raises:
        Exception: 调用失败时抛出
    """
    api_key = resolve_secret("@keyring:deepseek")
    if not api_key:
        raise Exception("DeepSeek API key未配置")
    
    url = f"{DEEPSEEK_BASE_URL}/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": DEEPSEEK_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(url, headers=headers, json=payload) as resp:
            if resp.status != 200:
                error_text = await resp.text()
                logger.error(f"DeepSeek API错误: {resp.status} - {error_text}")
                raise Exception(f"AI调用失败: HTTP {resp.status}")
            data = await resp.json()
            content = data["choices"][0]["message"]["content"]
            if not content:
                raise Exception("AI返回空内容")
            return content


async def call_nvidia_ai(prompt: str, max_tokens: int = 800, temperature: float = 0.8) -> str:
    """
    调用NVIDIA NIM AI生成
    
    Args:
        prompt: 提示词
        max_tokens: 最大生成token数
        temperature: 创造力温度
    
    Returns:
        AI生成的文本
    
    Raises:
        Exception: 调用失败时抛出
    """
    api_key = resolve_secret("@keyring:nvidia")
    if not api_key:
        raise Exception("NVIDIA API key未配置")
    
    url = f"{NVIDIA_BASE_URL}/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": NVIDIA_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        post_kwargs = {"json": payload, "headers": headers}
        if NVIDIA_PROXY:
            post_kwargs["proxy"] = NVIDIA_PROXY
        async with session.post(url, **post_kwargs) as resp:
            if resp.status != 200:
                error_text = await resp.text()
                logger.error(f"NVIDIA API错误: {resp.status} - {error_text}")
                raise Exception(f"AI调用失败: HTTP {resp.status}")
            data = await resp.json()
            msg = data["choices"][0]["message"]
            content = msg.get("content") or ""
            if not content:
                # 推理模型（如 nemotron）可能把 max_tokens 全部用于 reasoning，正文为空
                reasoning = msg.get("reasoning_content") or ""
                if reasoning:
                    content = reasoning[-800:]  # 保留推理尾部作为可用输出
            if not content:
                raise Exception("AI返回空内容")
            return content


async def call_ai_with_fallback(prompt: str, fallback_func, max_tokens: int = 800, temperature: float = 0.8):
    """
    调用AI，按当前可用性顺序（NVIDIA 直连可用 → DeepSeek → WorkBuddy[已登录时]），
    全部失败后降级到模板。
    
    Args:
        prompt: AI提示词
        fallback_func: 降级函数（同步或异步）
        max_tokens: 最大token
        temperature: 温度
    
    Returns:
        AI生成结果 或 fallback结果
    """
    # 1) NVIDIA（直连可用，实测稳定）
    try:
        result = await call_nvidia_ai(prompt, max_tokens, temperature)
        return result, True  # (结果, 是否AI生成)
    except Exception as e:
        logger.warning(f"NVIDIA调用失败，尝试DeepSeek: {e}")
    
    # 2) DeepSeek（端点已修复，余额充足时可用）
    try:
        result = await call_deepseek_ai(prompt, max_tokens, temperature)
        return result, True  # (结果, 是否AI生成)
    except Exception as e:
        logger.warning(f"DeepSeek调用失败，尝试WorkBuddy: {e}")
    
    # 3) WorkBuddy（免费，需 OAuth 登录；未登录/无 key 时快速跳过）
    try:
        api_key = resolve_secret("@keyring:workbuddy")
        if api_key:
            result = await call_workbuddy_ai(prompt, max_tokens, temperature)
            return result, True  # (结果, 是否AI生成)
        logger.warning("WorkBuddy未登录（密钥环为空），跳过")
    except Exception as e:
        logger.warning(f"WorkBuddy调用失败，降级到模板: {e}")
    
    # 最后降级到模板
    import asyncio
    if asyncio.iscoroutinefunction(fallback_func):
        result = await fallback_func()
    else:
        result = fallback_func()
    return result, False  # (结果, 是否AI生成)
