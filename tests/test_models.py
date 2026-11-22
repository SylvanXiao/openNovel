# -*- coding: utf-8 -*-
"""iFlow 平台模型可用性探测脚本（手动运行，非 pytest 测试）

用法：
    python tests/test_models.py
密钥通过环境变量 IFLOW_API_KEY 提供，不写入代码。
"""
import asyncio
import os

import aiohttp
import json

BASE_URL = os.getenv("IFLOW_BASE_URL", "https://apis.iflow.cn/v1")
API_KEY = os.getenv("IFLOW_API_KEY", "")

if not API_KEY:
    print("未设置 IFLOW_API_KEY 环境变量，跳过模型探测。")
    import pytest
    pytest.skip("未设置 IFLOW_API_KEY，跳过 iFlow 模型探测", allow_module_level=True)

# 常见的模型名称
MODELS_TO_TEST = [
    # GLM系列
    "glm-4",
    "glm-4-plus",
    "glm-4-air",
    "glm-4-airx",
    "glm-4-flash",
    "glm-4-long",
    "glm-4v",
    "glm-4v-plus",
    "glm-z1-air",
    "glm-z1-airx",
    "glm-z1-flash",

    # Qwen系列
    "qwen-turbo",
    "qwen-plus",
    "qwen-max",
    "qwen-max-longcontext",
    "qwen-long",
    "qwen-vl-max",
    "qwen-vl-plus",

    # DeepSeek系列
    "deepseek-chat",
    "deepseek-coder",
    "deepseek-reasoner",

    # 其他常见模型
    "gpt-4",
    "gpt-4-turbo",
    "gpt-3.5-turbo",
    "claude-3-opus",
    "claude-3-sonnet",
    "moonshot-v1-8k",
    "moonshot-v1-32k",
    "moonshot-v1-128k",
]


async def probe_model(session: aiohttp.ClientSession, model_name: str) -> dict:
    """探测单个模型（函数名不以 test_ 开头，避免被 pytest 收集）"""
    url = f"{BASE_URL}/chat/completions"
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }
    data = {
        "model": model_name,
        "messages": [{"role": "user", "content": "说'你好'两个字"}],
        "max_tokens": 10
    }

    try:
        async with session.post(url, json=data, headers=headers, timeout=30) as resp:
            result = await resp.json()

            if "choices" in result:
                return {
                    "model": model_name,
                    "status": "✅ 可用",
                    "response": result["choices"][0]["message"]["content"][:50]
                }
            elif "error" in result:
                return {
                    "model": model_name,
                    "status": "❌ 不可用",
                    "error": result["error"].get("message", str(result["error"]))
                }
            else:
                return {
                    "model": model_name,
                    "status": "❓ 未知",
                    "response": str(result)[:100]
                }
    except asyncio.TimeoutError:
        return {"model": model_name, "status": "⏱️ 超时"}
    except Exception as e:
        return {"model": model_name, "status": "❌ 错误", "error": str(e)[:100]}


async def main():
    print("=" * 60)
    print("  iFlow 平台模型可用性测试")
    print("=" * 60)
    print(f"\n测试模型数量: {len(MODELS_TO_TEST)}")
    print(f"API地址: {BASE_URL}")
    print("\n正在测试...\n")

    available = []
    unavailable = []

    async with aiohttp.ClientSession() as session:
        # 批量测试
        tasks = [probe_model(session, model) for model in MODELS_TO_TEST]
        results = await asyncio.gather(*tasks)

    # 分类结果
    for r in results:
        if "✅" in r["status"]:
            available.append(r)
        else:
            unavailable.append(r)

    # 打印可用模型
    print("=" * 60)
    print(f"  可用模型 ({len(available)}个)")
    print("=" * 60)
    for r in available:
        print(f"  ✅ {r['model']}")
        print(f"     响应: {r.get('response', '')[:40]}")

    # 打印不可用模型（简略）
    print("\n" + "=" * 60)
    print(f"  不可用模型 ({len(unavailable)}个)")
    print("=" * 60)
    for r in unavailable:
        error_msg = r.get('error', '')[:50] if r.get('error') else ''
        print(f"  ❌ {r['model']}: {error_msg}")

    # 保存结果
    with open("model_test_results.json", "w", encoding="utf-8") as f:
        json.dump({
            "available": [r["model"] for r in available],
            "unavailable": [r["model"] for r in unavailable],
            "details": results
        }, f, ensure_ascii=False, indent=2)

    print(f"\n结果已保存到: model_test_results.json")

    return available


if __name__ == "__main__":
    asyncio.run(main())
