# -*- coding: utf-8 -*-
"""
公共AI客户端 - 支持DeepSeek和NVIDIA NIM
"""
import logging
import aiohttp
from src.core.secret_store import resolve_secret

logger = logging.getLogger(__name__)

# DeepSeek配置（Anthropic格式）
DEEPSEEK_BASE_URL = "https://api.deepseek.com/anthropic"
DEEPSEEK_MODEL = "deepseek-flash"

# NVIDIA配置
NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"
NVIDIA_MODEL = "mistralai/mixtral-8x7b-instruct-v0.1"
NVIDIA_PROXY = "http://127.0.0.1:4780"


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
        async with session.post(url, headers=headers, json=payload, proxy=NVIDIA_PROXY) as resp:
            if resp.status != 200:
                error_text = await resp.text()
                logger.error(f"NVIDIA API错误: {resp.status} - {error_text}")
                raise Exception(f"AI调用失败: HTTP {resp.status}")
            data = await resp.json()
            content = data["choices"][0]["message"]["content"]
            if not content:
                raise Exception("AI返回空内容")
            return content


async def call_ai_with_fallback(prompt: str, fallback_func, max_tokens: int = 800, temperature: float = 0.8):
    """
    调用AI，优先DeepSeek，失败再NVIDIA，最后降级到fallback函数
    
    Args:
        prompt: AI提示词
        fallback_func: 降级函数（同步或异步）
        max_tokens: 最大token
        temperature: 温度
    
    Returns:
        AI生成结果 或 fallback结果
    """
    # 优先尝试DeepSeek
    try:
        result = await call_deepseek_ai(prompt, max_tokens, temperature)
        return result, True  # (结果, 是否AI生成)
    except Exception as e:
        logger.warning(f"DeepSeek调用失败，尝试NVIDIA: {e}")
    
    # 再尝试NVIDIA
    try:
        result = await call_nvidia_ai(prompt, max_tokens, temperature)
        return result, True  # (结果, 是否AI生成)
    except Exception as e:
        logger.warning(f"NVIDIA调用也失败，降级到模板: {e}")
    
    # 最后降级到模板
    import asyncio
    if asyncio.iscoroutinefunction(fallback_func):
        result = await fallback_func()
    else:
        result = fallback_func()
    return result, False  # (结果, 是否AI生成)

