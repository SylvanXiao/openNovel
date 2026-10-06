'use client';

import { useEffect, useState, useRef } from 'react';
import { api } from '@/lib/api';
import Link from 'next/link';
import { MessageSquare, Plus, RefreshCw, Square, RotateCcw, Sparkles, Trash2, Send, FileDown, History, X } from 'lucide-react';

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
  // 支持 ?project= 参数（平台侧栏「新对话」全局入口选项目后跳转）
  const [projectId, setProjectId] = useState('34c603d4');
  useEffect(() => {
    const p = new URLSearchParams(window.location.search).get('project');
    if (p) setProjectId(p);
  }, []);
  const [known, setKnown] = useState<Dialog[]>([]);
  const [current, setCurrent] = useState<Dialog | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [showNew, setShowNew] = useState(false);
  const [form, setForm] = useState({ chapter_ref: '', title: '' });

  const [intentText, setIntentText] = useState('');
  const [intent, setIntent] = useState<any>(null);
  const [intentResult, setIntentResult] = useState<any>(null);
  const [intentBusy, setIntentBusy] = useState(false);

  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState('');
  const [streaming, setStreaming] = useState(false);
  const [lastReply, setLastReply] = useState('');
  const msgEndRef = useRef<HTMLDivElement | null>(null);

  // 版本历史 / 回滚
  const [showVersions, setShowVersions] = useState(false);
  const [versions, setVersions] = useState<Array<Record<string, unknown>>>([]);
  const [vLoading, setVLoading] = useState(false);
  const [viewContent, setViewContent] = useState<string | null>(null);
  const [vMsg, setVMsg] = useState<string | null>(null);

  // 模型切换（输入框内，参考豆包）
  const [modelList, setModelList] = useState<string[]>([]);
  const [selModel, setSelModel] = useState('自动调度');

  useEffect(() => {
    try { setKnown(JSON.parse(localStorage.getItem(LS_KEY) || '[]')); } catch { /* ignore */ }
  }, []);

  useEffect(() => {
    api
      .request('/models/config')
      .then((r: any) => {
        const list: string[] = (r?.available_models || []).filter(Boolean);
        if (list.length) setModelList(list);
      })
      .catch(() => { /* 模型列表加载失败不阻塞 */ });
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
        { chapter_id: chapterId, message: msg, model: selModel === '自动调度' ? undefined : selModel },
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
        const r = await api.chapterChat(current.project_id, { chapter_id: chapterId, message: msg, model: selModel === '自动调度' ? undefined : selModel });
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

  const openVersions = async () => {
    if (!current) return;
    const ref = parseChapterRef(current.chapter_ref);
    if (!ref) { setError('该会话未绑定章节引用（请新建会话时填 卷N-第N章）'); return; }
    setVMsg(null); setViewContent(null); setVLoading(true); setShowVersions(true);
    try {
      const r = await api.listVersions(current.project_id, ref.vol, ref.ch);
      setVersions(r.versions || []);
    } catch (e: any) {
      setVMsg('版本列表读取失败：' + (e.message || e));
    } finally {
      setVLoading(false);
    }
  };

  const viewVersion = async (vid: string) => {
    if (!current) return;
    const ref = parseChapterRef(current.chapter_ref);
    if (!ref) return;
    setVMsg(null);
    try {
      const r = await api.getVersionContent(current.project_id, ref.vol, ref.ch, vid);
      setViewContent(r.content || '（空内容）');
    } catch (e: any) {
      setVMsg('版本内容读取失败：' + (e.message || e));
    }
  };

  const restoreVer = async (vid: string) => {
    if (!current) return;
    const ref = parseChapterRef(current.chapter_ref);
    if (!ref) return;
    if (!confirm(`确认恢复到版本 ${vid}？当前正文会先自动备份为 *_backup 版本。`)) return;
    try {
      const r = await api.restoreVersion(current.project_id, ref.vol, ref.ch, vid);
      setVMsg((r as any).message || `已恢复到版本 ${vid}`);
      setViewContent(null);
      const list = await api.listVersions(current.project_id, ref.vol, ref.ch);
      setVersions(list.versions || []);
    } catch (e: any) {
      setVMsg('恢复失败：' + (e.message || e));
    }
  };

  const recognize = async () => {
    if (!intentText.trim()) return;
    try {
      setIntent(await api.recognizeIntent({ user_input: intentText, project_id: projectId }));
      setIntentResult(null);
      setIntentBusy(false);
    } catch (e: any) {
      setError(e.message || '意图识别失败');
    }
  };

  const confirmExecute = async () => {
    if (!intent) return;
    setIntentBusy(true);
    setIntentResult(null);
    try {
      const r = await api.executeIntent({ project_id: projectId, intent: intent });
      setIntentResult(r);
      setError(null);
    } catch (e: any) {
      setError(e.message || '意图执行失败');
    } finally {
      setIntentBusy(false);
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
        <Link href={`/versions?project=${encodeURIComponent(projectId)}`} style={{ marginLeft: 'auto', fontSize: 13, color: '#6366f1', display: 'flex', alignItems: 'center', gap: 4 }}>
          <History size={13} /> 项目版本
        </Link>
        <Link href="/workspace" style={{ fontSize: 13, color: '#6366f1' }}>← 返回工作台</Link>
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
                <select value={selModel} onChange={(e) => setSelModel(e.target.value)} disabled={streaming}
                  title="模型切换：自动调度或指定模型"
                  style={{ padding: '9px 8px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13, background: '#fff', color: '#333', outline: 'none' }}>
                  <option value="自动调度">⚙ 自动调度</option>
                  {modelList.map((m) => (
                    <option key={m} value={m}>{m}</option>
                  ))}
                </select>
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
                <button onClick={openVersions}
                  style={{ padding: '9px 14px', borderRadius: 8, border: '1px solid #d1d5db', background: '#fff', color: '#374151', cursor: 'pointer', fontSize: 13, fontWeight: 600, display: 'flex', alignItems: 'center', gap: 4 }}>
                  <History size={14} /> 版本历史
                </button>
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

      {showVersions && (
        <div style={{ position: 'fixed', inset: 0, background: 'rgba(15,23,42,.45)', zIndex: 50, display: 'flex', alignItems: 'center', justifyContent: 'center' }}
          onClick={() => setShowVersions(false)}>
          <div style={{ background: '#fff', borderRadius: 14, maxWidth: 680, width: '94%', maxHeight: '82vh', overflow: 'auto', padding: 20, boxShadow: '0 20px 50px rgba(0,0,0,.2)' }}
            onClick={(e) => e.stopPropagation()}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
              <h3 style={{ margin: 0, fontSize: 16, display: 'flex', alignItems: 'center', gap: 6 }}>
                <History size={16} color="#6366f1" /> 版本历史 · 卷{parseChapterRef(current?.chapter_ref)?.vol} 第{parseChapterRef(current?.chapter_ref)?.ch}章
              </h3>
              <button onClick={() => setShowVersions(false)} style={{ border: 'none', background: '#f3f4f6', borderRadius: 8, padding: '6px 10px', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 4, fontSize: 13 }}>
                <X size={13} /> 关闭
              </button>
            </div>
            {vMsg && <p style={{ color: '#065f46', background: '#ecfdf5', padding: 8, borderRadius: 8, fontSize: 13, margin: '0 0 10px' }}>{vMsg}</p>}
            {vLoading ? (
              <p style={{ color: '#666', fontSize: 13 }}>加载中…</p>
            ) : versions.length === 0 ? (
              <p style={{ color: '#999', fontSize: 13 }}>暂无版本记录——每次「写入章节」或「恢复」都会自动生成一份版本备份。</p>
            ) : (
              versions.map((v: any) => (
                <div key={v.version_id} style={{ border: '1px solid #e5e7eb', borderRadius: 10, padding: '10px 12px', marginBottom: 8, display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, background: '#fafafa' }}>
                  <div style={{ minWidth: 0 }}>
                    <strong style={{ fontSize: 13, fontFamily: 'monospace' }}>{v.version_id}</strong>
                    {v.title && <span style={{ marginLeft: 8, fontSize: 12, color: '#555' }}>{v.title}</span>}
                    <div style={{ fontSize: 12, color: '#999', marginTop: 2 }}>
                      {typeof v.word_count === 'number' ? `${v.word_count} 字` : ''}
                      {v.updated_at ? ` · ${new Date(v.updated_at).toLocaleString('zh-CN')}` : ''}
                      {String(v.version_id).includes('_backup') ? ' · 恢复前自动备份' : ''}
                    </div>
                  </div>
                  <div style={{ display: 'flex', gap: 6, flexShrink: 0 }}>
                    <button onClick={() => viewVersion(v.version_id)} style={{ padding: '6px 12px', borderRadius: 8, border: '1px solid #d1d5db', background: '#fff', color: '#374151', cursor: 'pointer', fontSize: 12 }}>
                      查看
                    </button>
                    <button onClick={() => restoreVer(v.version_id)} style={{ padding: '6px 12px', borderRadius: 8, border: '1px solid #fca5a5', background: '#fff', color: '#dc2626', cursor: 'pointer', fontSize: 12, fontWeight: 600 }}>
                      恢复
                    </button>
                  </div>
                </div>
              ))
            )}
            {viewContent && (
              <div style={{ marginTop: 12, background: '#f9fafb', border: '1px solid #e5e7eb', borderRadius: 10, padding: 12, maxHeight: 300, overflow: 'auto' }}>
                <p style={{ margin: '0 0 6px', fontSize: 12, color: '#6b7280', fontWeight: 600 }}>版本内容预览（前 2000 字）</p>
                <pre style={{ whiteSpace: 'pre-wrap', fontSize: 12.5, margin: 0, lineHeight: 1.7, fontFamily: 'inherit' }}>{viewContent.slice(0, 2000)}</pre>
              </div>
            )}
          </div>
        </div>
      )}

      <div style={{ border: '1px solid #e5e7eb', borderRadius: 14, padding: 20, background: '#fff', marginTop: 20 }}>
        <h3 style={{ fontSize: 15, margin: '0 0 10px', display: 'flex', alignItems: 'center', gap: 6 }}>
          <Sparkles size={15} color="#6366f1" /> 意图识别（半自动 · 只读自动执行 / 写入与外部副作用需确认）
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
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginTop: 4 }}>
              <button onClick={confirmExecute} disabled={intentBusy}
                style={{ padding: '7px 16px', borderRadius: 8, border: 'none', background: intent.need_frontend_action ? '#7c3aed' : '#059669', color: '#fff', cursor: intentBusy ? 'wait' : 'pointer', fontWeight: 600, fontSize: 13 }}>
                {intentBusy ? '执行中…' : intent.need_frontend_action ? '确认执行' : '自动执行（只读）'}
              </button>
              <span style={{ fontSize: 12, color: '#6b7280' }}>执行将按动作自动调用匹配能力（写入 / 修订 / 审校 / 建任务 / 插件 / MCP）；只读自动执行，外部副作用逐次确认</span>
            </div>
            {intentResult && (
              <div style={{ marginTop: 8, background: '#fff', border: '1px solid #e9d5ff', borderRadius: 10, padding: 10, display: 'grid', gap: 5 }}>
                <p style={{ margin: 0 }}><b style={{ color: intentResult.success ? '#059669' : '#dc2626' }}>{intentResult.success ? '✓ 执行成功' : '✗ 执行失败'}</b>
                  {intentResult.skill_used && <span className="ml-2" style={{ color: '#7c3aed', fontSize: 12 }}>技能：{intentResult.skill_used}</span>}
                  {intentResult.capability && <span className="ml-2" style={{ color: '#0f766e', fontSize: 12 }}>能力：{intentResult.capability}</span>}
                </p>
                {intentResult.policy && (
                  <p style={{ margin: 0, fontSize: 12 }}>
                    <b style={{ color: intentResult.policy === 'auto' ? '#059669' : intentResult.policy === 'confirm' ? '#b45309' : '#dc2626' }}>
                      {intentResult.policy === 'auto' ? '● 自动执行（只读能力，无需确认）' : intentResult.policy === 'confirm' ? '● 需确认（外部副作用 / 写入）' : '● 已拒绝（高风险）'}
                    </b>
                  </p>
                )}
                <p style={{ margin: 0 }}>{intentResult.result_text}</p>
                {intentResult.preview && <p style={{ margin: 0, color: '#6b7280', fontSize: 12 }}>{intentResult.preview}</p>}
                {intentResult.chapter_ref && <p style={{ margin: 0, color: '#6b7280', fontSize: 12 }}>章节：{intentResult.chapter_ref}</p>}
                {intentResult.task_id && <p style={{ margin: 0, color: '#6b7280', fontSize: 12 }}>任务：{intentResult.task_id}</p>}
                {intentResult.detail && (
                  <pre style={{ whiteSpace: 'pre-wrap', margin: 0, fontSize: 12, lineHeight: 1.6, color: '#374151', maxHeight: 180, overflow: 'auto', fontFamily: 'inherit', background: '#fafafa', padding: 8, borderRadius: 8 }}>{intentResult.detail}</pre>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </main>
  );
}
