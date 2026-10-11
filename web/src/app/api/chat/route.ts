import { NextRequest } from 'next/server';
import { createOpenAI } from '@ai-sdk/openai';
import { streamText } from 'ai';
import fs from 'fs';
import path from 'path';

// 从 config/agent-config.json 读取 tokenhub（腾讯云 DeepSeek）凭据，key 只存在于服务端
function loadTokenHub(): { baseUrl: string; apiKey: string; model: string } {
  const cfgPath = path.resolve(process.cwd(), '../config/agent-config.json');
  const raw = JSON.parse(fs.readFileSync(cfgPath, 'utf-8'));
  const creds = (raw.model_credentials || []) as any[];
  const hub = creds.find(
    (c: any) => c.status === 'active' && c.provider === 'openai' && (c.base_url || '').includes('tokenhub')
  ) || creds.find((c: any) => c.status === 'active' && c.provider === 'openai');
  if (!hub || !hub.api_key || hub.api_key.startsWith('${')) {
    throw new Error('未找到可用的 tokenhub 模型凭据');
  }
  return { baseUrl: hub.base_url, apiKey: hub.api_key, model: hub.model_name };
}

const hub = loadTokenHub();
const openai = createOpenAI({ baseURL: hub.baseUrl, apiKey: hub.apiKey });

export const runtime = 'nodejs';

export async function POST(req: NextRequest) {
  try {
    const { messages, system } = await req.json();
    const result = streamText({
      model: openai(hub.model),
      system:
        system ||
        '你是 OpenNovel（AI 小说创作平台）的创作助手「青鸾」。' +
        '帮助用户进行小说创作：构思情节、打磨文笔、审校章节、设计人物与世界观。' +
        '回答使用简体中文，条理清晰，创作建议具体可执行。',
      messages,
    });
    return result.toTextStreamResponse();
  } catch (e: any) {
    return new Response(JSON.stringify({ error: e?.message || 'chat 代理失败' }), {
      status: 500,
      headers: { 'Content-Type': 'application/json' },
    });
  }
}
