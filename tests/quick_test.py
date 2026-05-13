import asyncio, aiohttp
async def test():
    models = ["qwen3-max", "deepseek-v3", "deepseek-r1"]
    for m in models:
        async with aiohttp.ClientSession() as s:
            async with s.post(
                "https://apis.iflow.cn/v1/chat/completions",
                headers={"Authorization": "Bearer sk-REDACTED"},
                json={"model": m, "messages": [{"role": "user", "content": "say hi"}], "max_tokens": 10}
            ) as r:
                result = await r.json()
                if "choices" in result:
                    print(f"{m}: OK - {result['choices'][0]['message']['content']}")
                else:
                    print(f"{m}: FAIL - {result}")
asyncio.run(test())
