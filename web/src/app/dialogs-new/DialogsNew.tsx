'use client';

import { useRef, useEffect } from 'react';
import Link from 'next/link';
import { useChat } from '@ai-sdk/react';
import ReactMarkdown from 'react-markdown';
import { MessageSquare, Send, Square, RotateCcw, Feather } from 'lucide-react';

/**
 * 新版对话（Vercel AI SDK v5 试点）
 * 体验对齐主流 AI 产品：流式输出 / 发送↔停止切换 / 重新生成 / Markdown 渲染
 * 消息走 /api/chat 服务端代理 → 腾讯云 DeepSeek（key 不出服务端）
 */
export default function DialogsNew() {
  const {
    messages, input, handleInputChange, handleSubmit, isLoading, stop, reload, error,
  } = useChat({ api: '/api/chat', streamProtocol: 'text' });
  const bottomRef = useRef<HTMLDivElement>(null);

  const safeMessages = messages ?? [];

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [safeMessages, isLoading]);

  const canStop = isLoading;
  const onSend = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (!input?.trim() || isLoading) return;
    handleSubmit(e);
  };

  return (
    <div className="flex flex-col h-screen" style={{ backgroundColor: 'var(--background)', color: 'var(--foreground)' }}>
      {/* 顶部栏 */}
      <header className="flex items-center justify-between px-5 h-14 shrink-0 border-b" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
        <div className="flex items-center gap-2.5">
          <span className="w-8 h-8 rounded-lg flex items-center justify-center" style={{ backgroundColor: 'var(--primary)', color: 'var(--primary-foreground)' }}>
            <Feather size={16} />
          </span>
          <div>
            <h1 className="text-sm font-semibold leading-tight" style={{ fontFamily: 'var(--font-serif)' }}>新版对话</h1>
            <p className="text-[11px] leading-tight" style={{ color: 'var(--muted-foreground)' }}>
              AI SDK 试点 · DeepSeek Flash（腾讯云）
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {safeMessages.length > 1 && !isLoading && (
            <button
              onClick={() => reload()}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs transition-colors"
              style={{ border: '1px solid var(--border)', color: 'var(--foreground)' }}
            >
              <RotateCcw size={13} /> 重新生成上一条
            </button>
          )}
          <Link
            href="/dialogs?project=34c603d4"
            className="px-3 py-1.5 rounded-lg text-xs transition-colors"
            style={{ border: '1px solid var(--border)', color: 'var(--foreground)' }}
          >
            ← 返回旧版对话
          </Link>
        </div>
      </header>

      {/* 消息区 */}
      <div className="flex-1 overflow-y-auto">
        <div className="max-w-3xl mx-auto px-5 py-6 space-y-5">
          {safeMessages.length === 0 && (
            <div className="mt-16 text-center space-y-3">
              <div className="mx-auto w-14 h-14 rounded-2xl flex items-center justify-center" style={{ backgroundColor: 'color-mix(in srgb, var(--primary) 12%, transparent)', color: 'var(--primary)' }}>
                <MessageSquare size={26} />
              </div>
              <h2 className="text-lg font-semibold" style={{ fontFamily: 'var(--font-serif)' }}>开始一次创作对话</h2>
              <p className="text-sm max-w-md mx-auto" style={{ color: 'var(--muted-foreground)' }}>
                试试：「帮我构思第 6 章的冲突高潮」「这段描写太直白了，帮我改得更有张力」「设计一个反转伏笔」
              </p>
            </div>
          )}

          {safeMessages.map((m) => (
            <div key={m.id} className="flex gap-3">
              <div
                className="w-8 h-8 rounded-lg flex items-center justify-center text-xs font-semibold shrink-0"
                style={m.role === 'user'
                  ? { backgroundColor: 'var(--muted)', color: 'var(--foreground)' }
                  : { backgroundColor: 'var(--primary)', color: 'var(--primary-foreground)' }}
              >
                {m.role === 'user' ? '我' : '青'}
              </div>
              <div className="flex-1 min-w-0">
                <div
                  className="rounded-xl px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap"
                  style={{
                    backgroundColor: m.role === 'user' ? 'var(--card)' : 'transparent',
                    border: m.role === 'user' ? '1px solid var(--border)' : 'none',
                  }}
                >
                  {m.role === 'user' ? (
                    m.content
                  ) : (
                    <ReactMarkdown
                      components={{
                        p: ({ children }) => <p className="mb-2 last:mb-0">{children}</p>,
                        strong: ({ children }) => <strong>{children}</strong>,
                        ul: ({ children }) => <ul className="list-disc pl-5 mb-2 last:mb-0 space-y-1">{children}</ul>,
                        ol: ({ children }) => <ol className="list-decimal pl-5 mb-2 last:mb-0 space-y-1">{children}</ol>,
                        code: ({ children }) => (
                          <code className="px-1.5 py-0.5 rounded text-[12.5px]" style={{ backgroundColor: 'var(--muted)' }}>{children}</code>
                        ),
                      }}
                    >
                      {m.content}
                    </ReactMarkdown>
                  )}
                </div>
              </div>
            </div>
          ))}

          {isLoading && (
            <div className="flex gap-3">
              <div className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0" style={{ backgroundColor: 'var(--primary)', color: 'var(--primary-foreground)' }}>
                <span className="text-[11px]">…</span>
              </div>
              <div className="text-sm" style={{ color: 'var(--muted-foreground)' }}>正在思考…</div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>
      </div>

      {/* 输入区 */}
      <div className="shrink-0 px-5 pb-5 pt-2">
        {error && (
          <div className="max-w-3xl mx-auto mb-2 px-3 py-2 rounded-lg text-xs" style={{ backgroundColor: 'color-mix(in srgb, #dc2626 10%, transparent)', color: '#dc2626' }}>
            请求失败：{error.message || '请检查后端 / 模型凭据'}
          </div>
        )}
        <form
          onSubmit={onSend}
          className="max-w-3xl mx-auto flex items-end gap-2 rounded-xl border p-2"
          style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
        >
          <textarea
            value={input ?? ''}
            onChange={handleInputChange}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                if ((input ?? '').trim() && !isLoading) handleSubmit(e as unknown as React.FormEvent<HTMLFormElement>);
              }
            }}
            placeholder="给青鸾发消息…（Enter 发送，Shift+Enter 换行）"
            rows={1}
            className="flex-1 resize-none outline-none text-sm bg-transparent px-2 py-1.5 max-h-40"
            style={{ color: 'var(--foreground)' }}
          />
          <button
            type="submit"
            disabled={!isLoading && !(input ?? '').trim()}
            onClick={isLoading ? (e) => { e.preventDefault(); stop(); } : undefined}
            className="w-9 h-9 rounded-full flex items-center justify-center shrink-0 transition-opacity disabled:opacity-40"
            style={{ backgroundColor: 'var(--primary)', color: 'var(--primary-foreground)' }}
            title={isLoading ? '停止生成' : '发送'}
          >
            {isLoading ? <Square size={15} fill="currentColor" /> : <Send size={15} />}
          </button>
        </form>
        <p className="max-w-3xl mx-auto mt-2 text-[11px] text-center" style={{ color: 'var(--muted-foreground)' }}>
          AI 生成内容仅供参考 · 试点页仅验证对话体验，暂未接入章节上下文
        </p>
      </div>
    </div>
  );
}
