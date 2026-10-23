import { NextRequest } from 'next/server';

// 桥接层：useChat（AI SDK v5，text stream）→ 自研编排层（Python FastAPI chapter-chat/stream SSE）
// 保留后端全部编排：章节上下文注入 → 伙伴人设 → 技能/插件能力 → 模型调度 → 流式生成
const BACKEND = process.env.BACKEND_URL || 'http://127.0.0.1:8003';

export const runtime = 'nodejs';

export async function POST(req: NextRequest) {
  try {
    const body = await req.json();
    const messages: Array<{ role: string; content: string }> = body.messages || [];
    const last = [...messages].reverse().find((m) => m.role === 'user');
    if (!last) {
      return new Response(JSON.stringify({ error: '缺少用户消息' }), { status: 400, headers: { 'Content-Type': 'application/json' } });
    }
    const msg = String(last.content || '');

    // 编排参数（由前端 useChat body 传入，保持与旧 SSE 调用一致）
    const projectId = body.project_id || '';
    const chapterId = body.chapter_id || '';
    const partner = body.partner || '青鸾';
    const abilities: string[] = body.abilities || [];
    const context = body.context || '';
    const scope: 'project' | 'all' = body.scope === 'all' ? 'all' : 'project';
    const model = body.model || undefined;
    const token = body.token || '';

    // 通用对话模式：没有projectId和chapterId时，调用/general-chat
    if (!projectId || !chapterId) {
        // 把历史消息也传过去，让AI有上下文记忆
        const history = messages.slice(-10, -1); // 最近10条历史（除了最后一条用户消息）
        const upstream = await fetch(`${BACKEND}/general-chat`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                ...(token ? { Authorization: `Bearer ${token}` } : {}),
            },
            body: JSON.stringify({ message: msg, context, model, project_id: projectId || undefined, history }),
            signal: req.signal,
        });
        
        if (!upstream.ok || !upstream.body) {
            const errText = await upstream.text().catch(() => '');
            return new Response(
                JSON.stringify({ error: `通用对话服务错误 ${upstream.status}：${errText.slice(0, 200)}` }),
                { status: 502, headers: { 'Content-Type': 'application/json' } }
            );
        }
        
        const data = await upstream.json();
        const encoder = new TextEncoder();
        const stream = new ReadableStream({
            start(controller) {
                controller.enqueue(encoder.encode(data.reply || '（无回复）'));
                controller.close();
            },
        });
        return new Response(stream, {
            headers: { 'Content-Type': 'text/plain; charset=utf-8' },
        });
    }

    // 项目内对话：转发到 Python 编排 SSE；req.signal 支持 useChat stop() 的中断
    const upstream = await fetch(`${BACKEND}/projects/${encodeURIComponent(projectId)}/chapter-chat/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ chapter_id: chapterId, message: msg, model, partner, abilities, context, scope }),
      signal: req.signal,
    });

    if (!upstream.ok || !upstream.body) {
      const errText = await upstream.text().catch(() => '');
      return new Response(
        JSON.stringify({ error: `编排服务错误 ${upstream.status}：${errText.slice(0, 200)}` }),
        { status: 502, headers: { 'Content-Type': 'application/json' } }
      );
    }

    const reader = upstream.body.getReader();
    const decoder = new TextDecoder();
    const encoder = new TextEncoder();

    const stream = new ReadableStream<Uint8Array>({
      async start(controller) {
        let buffer = '';
        let injectedSent = false;
        try {
          while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            buffer += decoder.decode(value, { stream: true });
            let idx;
            while ((idx = buffer.indexOf('\n\n')) >= 0) {
              const raw = buffer.slice(0, idx);
              buffer = buffer.slice(idx + 2);
              const dataLine = raw.split('\n').find((l) => l.startsWith('data:'));
              if (!dataLine) continue;
              let ev: Record<string, any>;
              try { ev = JSON.parse(dataLine.slice(5).trim()); } catch { continue; }
              if (ev.type === 'start' && ev.injected && !injectedSent) {
                injectedSent = true;
                controller.enqueue(encoder.encode(`📎 本次对话注入设定：${ev.injected}\n\n`));
              } else if (ev.type === 'delta') {
                controller.enqueue(encoder.encode(ev.content || ''));
              } else if (ev.type === 'capability') {
                // v1.63 对话自动调用技能：执行结果入流
                const icon = ev.status === 'done' ? '✅' : '❌';
                controller.enqueue(encoder.encode(`\n\n${icon} 技能「${ev.name}」${ev.status === 'done' ? '已自动执行' : '执行失败'}：${ev.result || ''}\n\n`));
              } else if (ev.type === 'capability_confirm') {
                // v1.63 需确认能力：提示用户在意图卡片确认执行
                controller.enqueue(encoder.encode(`\n\n⚠️ 需确认：调用能力「${ev.name}」（${ev.reason || ''}），请在右侧意图卡片确认执行\n\n`));
              } else if (ev.type === 'error') {
                controller.enqueue(encoder.encode(`\n\n（生成失败：${ev.error}）`));
              }
            }
          }
        } catch (e: any) {
          if (e?.name !== 'AbortError') {
            controller.enqueue(encoder.encode(`\n\n（生成中断：${e?.message || e}）`));
          }
        } finally {
          try { reader.releaseLock(); } catch { /* noop */ }
          controller.close();
        }
      },
      cancel() {
        try { reader.cancel(); } catch { /* noop */ }
      },
    });

    return new Response(stream, {
      headers: { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-cache' },
    });
  } catch (e: any) {
    return new Response(JSON.stringify({ error: e?.message || 'chat 代理失败' }), {
      status: 500,
      headers: { 'Content-Type': 'application/json' },
    });
  }
}
