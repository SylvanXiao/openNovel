'use client';

import { useEffect, useState, useRef } from 'react';
import { api } from '@/lib/api';
import Link from 'next/link';
import { MessageSquare, Plus, RefreshCw, Square, RotateCcw, Sparkles, Trash2, Send, FileDown } from 'lucide-react';

type Dialog = {
  id: string;
  project_id: string;
  chapter_ref?: string | null;
  streaming?: boolean;
  last_user_msg?: string | null;
  last_short?: string | null;
  model?: string;
  stop_requested?: boolean;
  updated_at: string;
  title?: string | null;
};

type Msg = { role: 'user' | 'assistant'; content: string };

const LS_KEY = 'opennovel_dialogs';

// 解析章节引用："卷1-第3章" / "1-3" / "第3章" → {vol, ch} 或 null
function parseChapterRef(ref?: string | null): { vol: number; ch: number } | null {
  if (!ref) return null;
  const m = ref.match(/卷?(\d+)\s*-?\s*第?(\d+)章?/);
  if (!m) return null;
  return { vol: Number(m[1]), ch: Number(m[2]) };
}

export default function DialogsPage() {
  const [projectId, setProjectId] = useState('34c603d4');
  const [known, setKnown] = useState<Dialog[]>([]);
  const [current, setCurrent] = useState<Dialog | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [showNew, setShowNew] = useState(false);
  const [form, setForm] = useState({ chapter_ref: '', title: '' });

  const [intentText, setIntentText] = useState('');
  const [intent, setIntent] = useState<any>(null);

  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState('');
  const [streaming, setStreaming] = useState(false);
  const [lastReply, setLastReply] = useState('');
  const msgEndRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    try { setKnown(JSON.parse(localStorage.getItem(LS_KEY) || '[]')); } catch { /* ignore */ }
  }, []);

  useEffect(() => {
    msgEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const persist = (list: Dialog[]) => {
    setKnown(list);
    localStorage.setItem(LS_KEY, JSON.stringify(list));
  };

  const create = async () => {
    try {
      const d = await api.openDialog({
        project_id: projectId,
        chapter_ref: form.chapter_ref || undefined,
        title: form.title || undefined,
      });
      persist([d, ...known.filter((k) => k.id !== d.id)]);
      setCurrent(d);
      setMessages([]); setLastReply('');
      setShowNew(false);
      setForm({ chapter_ref: '', title: '' });
    } catch (e: any) {
      setError(e.message || '新建会话失败');
    }
  };

  const refreshStatus = async (d: Dialog) => {
    setLoading(true); setError(null);
    try {
      const s = await api.dialogStatus(d.id);
      const updated = { ...d, ...s, title: s.title || d.title };
      setCurrent(updated);
      persist(known.map((k) => (k.id === d.id ? updated : k)));
    } catch (e: any) {
      setError(e.message || '状态读取失败');
    } finally {
      setLoading(false);
    }
  };

  const stop = async (d: Dialog) => {
    try {
      const r = await api.stopDialog(d.id, d.project_id);
      setError(r.message || null);
      await refreshStatus(d);
    } catch (e: any) {
      setError(e.message || '停止失败');
    }
  };

  const regen = async (d: Dialog) => {
    const ctx = prompt('上下文引用卡 id（逗号分隔，可留空）：');
    const model = prompt('模型（留空=自动调度）：') || '自动调度';
    try {
      const r = await api.regenDialog(d.id, d.project_id, {
        context_ids: ctx ? ctx.split(',').map((s) => s.trim()).filter(Boolean) : [],
        model,
      });
      setError(r.message || null);
      await refreshStatus(d);
    } catch (e: any) {
      setError(e.message || '重新生成失败');
    }
  };

  const removeLocal = (id: string) => {
    persist(known.filter((k) => k.id !== id));
    if (current?.id === id) { setCurrent(null); setMessages([]); }
  };

  const send = async () => {
    if (!current || !input.trim() || streaming) return;
    const msg = input.trim();
    setInput('');
    const chapterId = parseChapterRef(current.chapter_ref)
      ? `${parseChapterRef(current.chapter_ref)!.vol}-${parseChapterRef(current.chapter_ref)!.ch}`
      : current.id;
    setMessages((m) => [...m, { role: 'user', content: msg }]);
    setStreaming(true);
    let full = '';
    try {
      await api.chapterChatStream(
        current.project_id,
        { chapter_id: chapterId, message: msg },
        {
          onDelta: (_d, acc) => {
            full = acc;
            setMessages((m) => {
              const arr = [...m];
              const last = arr[arr.length - 1];
              if (last && last.role === 'assistant') {
                arr[arr.length - 1] = { role: 'assistant', content: acc };
              } else {
                arr.push({ role: 'assistant', content: acc });
              }
              return arr;
            });
          },
          onModel: (model) => setCurrent((c) => (c ? { ...c, model } : c)),
        }
      );
      setLastReply(full);
      // 记录最近消息到状态卡（last_user_msg / last_short）
      setCurrent((c) => (c ? { ...c, last_user_msg: msg, last_short: full.slice(0, 120) } : c));
      const s = await api.dialogStatus(current.id).catch(() => null);
      if (s) setCurrent((c) => (c ? { ...c, ...s } : c));
    } catch (e: any) {
      // 降级：非流式接口
      try {
        const r = await api.chapterChat(current.project_id, { chapter_id: chapterId, message: msg });
        if (r.error) throw new Error(r.error);
        const resp = r.response || '';
        full = resp;
        setMessages((m) => [...m, { role: 'assistant', content: resp }]);
        setLastReply(resp);
      } catch (e2: any) {
        setError(e2.message || '生成失败');
        setMessages((m) => [...m, { role: 'assistant', content: `（生成失败：${e2.message}）` }]);
      }
    } finally {
      setStreaming(false);
    }
  };

  const writeChapter = async () => {
    if (!current || !lastReply) return;
    const ref = parseChapterRef(current.chapter_ref);
    if (!ref) { setError('该会话未绑定章节引用，无法写入（请新建会话时填 卷N-第N章）'); return; }
    if (!confirm(`将 AI 生成的正文整章覆写到 卷${ref.vol} 第${ref.ch} 章？原内容会先做版本备份。`)) return;
    try {
      const r = await api.rewriteChapter(current.project_id, ref.vol, ref.ch, lastReply, 'dialogs 生成链路');
      setError(r.message || null);
    } catch (e: any) {
      setError(e.message || '写入失败');
    }
  };

  const recognize = async () => {
    if (!intentText.trim()) return;
    try {
      setIntent(await api.recognizeIntent({ user_input: intentText, project_id: projectId }));
    } catch (e: any) {
      setError(e.message || '意图识别失败');
    }
  };

  return (
    <main style={{ maxWidth: 1100, margin: '0 auto', padding: '32px 20px', fontFamily: 'system-ui, -apple-system, sans-serif' }}>
      <header style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 20 }}>
        <MessageSquare size={26} color="#6366f1" />
        <div>
          <h1 style={{ fontSize: 22, fontWeight: 700, margin: 0 }}>对话控制 · 章节会话</h1>
          <p style={{ margin: '2px 0 0', color: '#666', fontSize: 13 }}>发送消息 → 流式生成章节正文 → 可整章写入 · 停止 / 重新生成 · 意图识别（半自动）</p>
        </div>
        <Link href="/workspace" style={{ marginLeft: 'auto', fontSize: 13, color: '#6366f1' }}>← 返回工作台</Link>
      </header>

      <div style={{ display: 'flex', gap: 8, marginBottom: 14, alignItems: 'center' }}>
        <input value={projectId} onChange={(e) => setProjectId(e.target.value)} placeholder="项目 ID（会话归属）"
          style={{ flex: 1, padding: '8px 12px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }} />
        <button onClick={() => setShowNew(!showNew)} style={{ padding: '8px 14px', borderRadius: 8, border: 'none', background: '#6366f1', color: '#fff', cursor: 'pointer', fontWeight: 600, display: 'flex', alignItems: 'center', gap: 4, fontSize: 13 }}>
          <Plus size={14} /> 新对话
        </button>
      </div>

      {showNew && (
        <div style={{ border: '1px solid #e5e7eb', borderRadius: 12, padding: 16, marginBottom: 16, background: '#fafafa', display: 'grid', gap: 10, gridTemplateColumns: 'repeat(auto-fit, minmax(180px,1fr))' }}>
          <input placeholder="标题（可选）" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} style={{ padding: '8px 10px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }} />
          <input placeholder="章节引用（如 卷1-第3章，用于写入章节）" value={form.chapter_ref} onChange={(e) => setForm({ ...form, chapter_ref: e.target.value })} style={{ padding: '8px 10px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }} />
          <button onClick={create} style={{ padding: '8px 14px', borderRadius: 8, border: 'none', background: '#059669', color: '#fff', cursor: 'pointer', fontWeight: 600, fontSize: 13 }}>创建</button>
        </div>
      )}

      {error && <p style={{ color: '#dc2626', background: '#fee2e2', padding: 10, borderRadius: 8, fontSize: 13 }}>{error}</p>}
      {loading && <p style={{ color: '#666', fontSize: 13 }}>加载中…</p>}

      <div style={{ display: 'grid', gridTemplateColumns: '320px 1fr', gap: 16, alignItems: 'start' }}>
        <div style={{ display: 'grid', gap: 8 }}>
          {known.map((d) => (
            <div key={d.id} onClick={() => { setCurrent(d); setMessages([]); setLastReply(''); refreshStatus(d); }}
              style={{ border: current?.id === d.id ? '1px solid #6366f1' : '1px solid #e5e7eb', borderRadius: 10, padding: 10, background: '#fff', cursor: 'pointer' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <strong style={{ fontSize: 13 }}>{d.title || d.id}</strong>
                {d.streaming && <span style={{ fontSize: 11, color: '#2563eb', background: '#eff6ff', padding: '1px 6px', borderRadius: 999 }}>流式中</span>}
              </div>
              <p style={{ fontSize: 11, color: '#999', margin: '4px 0 0', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {d.project_id}{d.chapter_ref ? ` · ${d.chapter_ref}` : ''} · {new Date(d.updated_at).toLocaleString('zh-CN')}
              </p>
            </div>
          ))}
          {known.length === 0 && <p style={{ color: '#999', fontSize: 12 }}>暂无会话记录（新建后自动保存于此浏览器）</p>}
        </div>

        <div style={{ border: '1px solid #e5e7eb', borderRadius: 14, padding: 20, background: '#fff', minHeight: 300 }}>
          {current ? (
            <>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', marginBottom: 14 }}>
                <h2 style={{ fontSize: 17, margin: 0 }}>{current.title || current.id}</h2>
                <span style={{ fontSize: 11, background: '#eef2ff', color: '#3730a3', padding: '2px 8px', borderRadius: 999 }}>{current.project_id}</span>
                {current.chapter_ref && <span style={{ fontSize: 11, background: '#fef3c7', color: '#92400e', padding: '2px 8px', borderRadius: 999 }}>{current.chapter_ref}</span>}
                <span style={{ fontSize: 11, color: streaming ? '#2563eb' : '#6b7280' }}>{streaming ? '● 生成中' : '○ 空闲'}</span>
              </div>

              <div style={{ minHeight: 140, maxHeight: 300, overflowY: 'auto', background: '#f9fafb', borderRadius: 10, padding: 12, marginBottom: 12, display: 'grid', gap: 10 }}>
                {messages.length === 0 && <p style={{ color: '#999', fontSize: 12, margin: 0 }}>发送消息开始章节生成（绑定章节 {parseChapterRef(current.chapter_ref) ? `卷${parseChapterRef(current.chapter_ref)!.vol} 第${parseChapterRef(current.chapter_ref)!.ch}章` : '（未绑定）'}）</p>}
                {messages.map((m, i) => (
                  <p key={i} style={{ margin: 0, fontSize: 13, lineHeight: 1.7, whiteSpace: 'pre-wrap',
                    alignSelf: m.role === 'user' ? 'flex-end' : 'flex-start',
                    background: m.role === 'user' ? '#6366f1' : '#fff', color: m.role === 'user' ? '#fff' : '#2d2d2d',
                    padding: '8px 12px', borderRadius: 10, maxWidth: '85%', border: m.role === 'user' ? 'none' : '1px solid #e5e7eb' }}>
                    {m.content}
                  </p>
                ))}
                {streaming && <p style={{ margin: 0, fontSize: 12, color: '#2563eb' }}>正在生成…</p>}
                <div ref={msgEndRef} />
              </div>

              <div style={{ display: 'flex', gap: 8, marginBottom: 12 }}>
                <input value={input} onChange={(e) => setInput(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && send()}
                  placeholder="输入创作指令，如：写第3章开头，要有悬念…" disabled={streaming}
                  style={{ flex: 1, padding: '9px 12px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }} />
                <button onClick={send} disabled={streaming || !input.trim()}
                  style={{ padding: '9px 16px', borderRadius: 8, border: 'none', background: streaming ? '#c7d2fe' : '#6366f1', color: '#fff', cursor: streaming ? 'not-allowed' : 'pointer', fontSize: 13, fontWeight: 600, display: 'flex', alignItems: 'center', gap: 4 }}>
                  <Send size={14} /> 发送
                </button>
                {lastReply && (
                  <button onClick={writeChapter}
                    style={{ padding: '9px 14px', borderRadius: 8, border: '1px solid #059669', background: '#ecfdf5', color: '#065f46', cursor: 'pointer', fontSize: 13, fontWeight: 600, display: 'flex', alignItems: 'center', gap: 4 }}>
                    <FileDown size={14} /> 写入章节
                  </button>
                )}
              </div>

              <div style={{ display: 'grid', gap: 8, fontSize: 13, marginBottom: 16 }}>
                <p style={{ margin: 0 }}><b>模型：</b>{current.model || '自动调度'} {current.stop_requested ? '（已请求停止）' : ''}</p>
                <p style={{ margin: 0, color: '#999', fontSize: 12 }}>更新时间：{new Date(current.updated_at).toLocaleString('zh-CN')}</p>
              </div>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <button onClick={() => stop(current)} disabled={!streaming} style={{ padding: '7px 14px', borderRadius: 8, border: 'none', background: streaming ? '#dc2626' : '#e5e7eb', color: '#fff', cursor: streaming ? 'pointer' : 'not-allowed', fontSize: 13, display: 'flex', alignItems: 'center', gap: 4 }}>
                  <Square size={12} /> 停止生成
                </button>
                <button onClick={() => regen(current)} style={{ padding: '7px 14px', borderRadius: 8, border: '1px solid #ddd', background: '#fff', color: '#3730a3', cursor: 'pointer', fontSize: 13, display: 'flex', alignItems: 'center', gap: 4 }}>
                  <RotateCcw size={12} /> 重新生成
                </button>
                <button onClick={() => refreshStatus(current)} style={{ padding: '7px 12px', borderRadius: 8, border: '1px solid #ddd', background: '#fff', cursor: 'pointer', fontSize: 13, display: 'flex', alignItems: 'center', gap: 4 }}>
                  <RefreshCw size={12} /> 刷新
                </button>
                <button onClick={() => removeLocal(current.id)} style={{ padding: '7px 12px', borderRadius: 8, border: '1px solid #fca5a5', background: '#fff', color: '#dc2626', cursor: 'pointer', fontSize: 13, display: 'flex', alignItems: 'center', gap: 4, marginLeft: 'auto' }}>
                  <Trash2 size={12} /> 移除记录
                </button>
              </div>
            </>
          ) : (
            <p style={{ color: '#999', fontSize: 13 }}>从左侧选择会话查看状态与操作，或新建一个会话</p>
          )}
        </div>
      </div>

      <div style={{ border: '1px solid #e5e7eb', borderRadius: 14, padding: 20, background: '#fff', marginTop: 20 }}>
        <h3 style={{ fontSize: 15, margin: '0 0 10px', display: 'flex', alignItems: 'center', gap: 6 }}>
          <Sparkles size={15} color="#6366f1" /> 意图识别（半自动 · 识别后点确认才执行）
        </h3>
        <div style={{ display: 'flex', gap: 8 }}>
          <input value={intentText} onChange={(e) => setIntentText(e.target.value)} placeholder="输入一句话，如：帮我写第3章开头…"
            style={{ flex: 1, padding: '8px 12px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }} />
          <button onClick={recognize} style={{ padding: '8px 14px', borderRadius: 8, border: 'none', background: '#8b5cf6', color: '#fff', cursor: 'pointer', fontSize: 13, fontWeight: 600 }}>
            识别
          </button>
        </div>
        {intent && (
          <div style={{ marginTop: 12, fontSize: 13, background: '#faf5ff', padding: 12, borderRadius: 10, display: 'grid', gap: 6 }}>
            <p style={{ margin: 0 }}><b>意图：</b>{intent.intent}（置信度 {Math.round((intent.confidence || 0) * 100)}%）</p>
            <p style={{ margin: 0 }}><b>动作：</b>{intent.action} {intent.need_frontend_action ? '· 需前端确认后执行' : '· 可自动执行'}</p>
            {intent.params && Object.keys(intent.params).length > 0 && (
              <p style={{ margin: 0 }}><b>参数：</b>{JSON.stringify(intent.params)}</p>
            )}
            <p style={{ margin: 0, color: '#555' }}>{intent.reply}</p>
          </div>
        )}
      </div>
    </main>
  );
}
