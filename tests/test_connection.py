# -*- coding: utf-8 -*-
"""测试模型连接（手动探测脚本：需要外部模型 API）"""
import asyncio
import aiohttp
import json
import os
import pytest

pytestmark = pytest.mark.live

if not os.path.exists("config/agent-config.json"):
    pytest.skip("缺少 config/agent-config.json，跳过模型连接探测", allow_module_level=True)

async def test_model():
    # 加载配置
    with open('config/agent-config.json', 'r', encoding='utf-8-sig') as f:
        config = json.load(f)
    
    for cred in config['model_credentials']:
        print(f"\n{'='*50}")
        print(f"测试模型: {cred['model_name']}")
        print(f"API地址: {cred['base_url']}")
        print(f"状态: {cred.get('status', 'unknown')}")
        
        url = f"{cred['base_url']}/chat/completions"
        headers = {
            'Authorization': f'Bearer {cred["api_key"]}',
            'Content-Type': 'application/json'
        }
        data = {
            'model': cred['model_name'],
            'messages': [{'role': 'user', 'content': '你好，请回复OK'}],
            'max_tokens': 50
        }
        
        try:
            timeout = aiohttp.ClientTimeout(total=30)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(url, json=data, headers=headers) as resp:
                    print(f'HTTP状态: {resp.status}')
                    result = await resp.json()
                    
                    if 'choices' in result:
                        content = result['choices'][0]['message']['content']
                        print(f'✓ 连接成功! 响应: {content[:100]}')
                    elif 'error' in result:
                        print(f'✗ API错误: {result["error"]}')
                    else:
                        print(f'响应: {json.dumps(result, ensure_ascii=False)[:300]}')
                        
        except asyncio.TimeoutError:
            print('✗ 请求超时')
        except Exception as e:
            print(f'✗ 错误: {type(e).__name__}: {e}')

if __name__ == '__main__':
    asyncio.run(test_model())
