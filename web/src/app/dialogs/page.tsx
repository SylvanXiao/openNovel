'use client';

import { useEffect, useState, useRef, type ReactElement } from 'react';
import { api } from '@/lib/api';
import { MessageSquare, Plus, Square, RotateCcw, Sparkles, Trash2, Send, History, X, HardDrive, ShieldCheck, Ellipsis, Cpu, Paperclip, Clock, Copy, Check, Feather, MoreHorizontal, BookOpen } from 'lucide-react';
import { useChat } from '@ai-sdk/react';
import ReactMarkdown from 'react-markdown';
import { getAuthToken } from '@/lib/api';

// 复制文本（代码块 / 全文共用）
const copyRaw = (t: string) => { try { navigator.clipboard?.writeText(t); } catch { /* 剪贴板不可用时忽略 */ } };

// react-markdown 排版（与正文气泡一致的紧凑样式）
const mdComponents: Record<string, (props: any) => ReactElement> = {
  p: (props: any) => <p style={{ margin: '0 0 6px' }} {...props} />,
  ul: (props: any) => <ul style={{ margin: '4px 0 8px', paddingLeft: 18 }} {...props} />,
  ol: (props: any) => <ol style={{ margin: '4px 0 8px', paddingLeft: 18 }} {...props} />,
  li: (props: any) => <li style={{ margin: '2px 0' }} {...props} />,
  h1: (props: any) => <h1 style={{ fontSize: 16, margin: '8px 0 4px' }} {...props} />,
  h2: (props: any) => <h2 style={{ fontSize: 15, margin: '8px 0 4px' }} {...props} />,
  h3: (props: any) => <h3 style={{ fontSize: 14, margin: '6px 0 4px' }} {...props} />,
  strong: (props: any) => <strong style={{ fontWeight: 700 }} {...props} />,
  pre: (props: any) => {
    const codeNode = (props.children as any)?.props?.children || '';
    const codeText = Array.isArray(codeNode) ? codeNode.join('') : String(codeNode);
    return (
      <div style={{ position: 'relative', margin: '4px 0 8px' }}>
        <pre style={{ background: '#f6f8fa', borderRadius: 8, padding: '26px 8px 8px', overflow: 'auto', fontSize: 12, lineHeight: 1.5 }} {...props} />
        <button onClick={() => copyRaw(codeText)} title="复制代码"
          style={{ position: 'absolute', top: 6, right: 6, border: 'none', background: '#e2e8f0', color: '#475569', borderRadius: 6, padding: '2px 8px', fontSize: 11, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 3 }}>
          <Copy size={10} /> 复制
        </button>
      </div>
    );
  },
  code: (props: any) => <code style={{ background: '#f1f5f9', borderRadius: 4, padding: '0 3px', fontSize: 12.5 }} {...props} />,
};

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
  partner?: string | null;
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

// 相对时间显示（豆包式：今天 HH:MM / 昨天 / MM-DD）
function relTime(iso: string): string {
  if (!iso) return '';
  try {
    const d = new Date(iso);
    const now = new Date();
    const sameDay = d.toDateString() === now.toDateString();
    const yest = new Date(now); yest.setDate(now.getDate() - 1);
    const isYest = d.toDateString() === yest.toDateString();
    const pad = (n: number) => String(n).padStart(2, '0');
    if (sameDay) return `${pad(d.getHours())}:${pad(d.getMinutes())}`;
    if (isYest) return '昨天';
    return `${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  } catch { return ''; }
}

export default function DialogsPage() {
  // v1.66：对话一级化（豆包式）——默认落在「新建对话」欢迎态；归属项目从侧栏选择记忆读取，未选即独立对话
  const [projectId, setProjectId] = useState<string>(() => {
    try { return localStorage.getItem('opennovel-selected-project') || ''; } catch { return ''; }
  });
  const [pendingDialogId, setPendingDialogId] = useState<string | null>(null);
  useEffect(() => {
    const q = new URLSearchParams(window.location.search);
    const p = q.get('project');
    if (p) setProjectId(p);
    const dd = q.get('dialog');
    if (dd) setPendingDialogId(dd);
  }, []);
  const [known, setKnown] = useState<Dialog[]>([]);
  const [current, setCurrent] = useState<Dialog | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [intent, setIntent] = useState<any>(null);
  const [intentResult, setIntentResult] = useState<any>(null);
  const [intentBusy, setIntentBusy] = useState(false);
  const [copiedId, setCopiedId] = useState<number | null>(null);
  const copyMsg = (i: number, t: string) => {
    copyRaw(t);
    setCopiedId(i);
    setTimeout(() => setCopiedId((c) => (c === i ? null : c)), 1600);
  };
  // 快捷提问（空会话欢迎态直接发起一轮对话；首条消息自动创建对话）
  const WELCOME_QUICK = ['写一章 2000 字左右的正文（接续当前章节）', '帮我设计主角人设与金手指', '查一下设定库里的人物关系', '生成下一章的大纲与冲突点', '检查上一章有没有敏感词和违禁内容', '卡文了，给我点剧情灵感', '帮我生成几个玄幻小说书名', '润色并优化上一条生成内容'];
  const quickAsk = async (sg: string) => {
    if (streaming) return;
    setIntent(null); setIntentResult(null); setError(null);
    let cur = current;
    if (!cur) {
      try {
        const d = await api.openDialog({ project_id: projectId || undefined, title: sg.slice(0, 18) });
        persist([d, ...known.filter((k) => k.id !== d.id)]);
        setCurrent(d); setSelPartner('auto'); setMessages([]);
        cur = d;
      } catch (e: any) { setError(e.message || '创建对话失败'); return; }
    }
    if (!cur) return;
    api.saveDialogMessage(cur.id, { role: 'user', content: sg }).catch(() => { /* 保存失败不阻塞 */ });
    api.recognizeIntent({ user_input: sg, project_id: cur.project_id }).then((r: any) => setIntent(r)).catch(() => { /* 识别失败不阻塞对话 */ });
    append({ role: 'user', content: sg }, { body: buildBody(sg, cur) });
  };

  // 交互层：Vercel AI SDK v5 useChat；编排层在服务端 /api/chat（上下文注入 → 伙伴 → 技能 → 模型调度）
  const currentIdRef = useRef<string | null>(null);
  currentIdRef.current = current?.id || null;
  // F3 修复：已落库的 assistant 消息指纹（did + 内容前缀 + 长度），防止 onFinish 与兜底 effect 双写
  const savedAssistantRef = useRef<Set<string>>(new Set());
  const trySaveAssistant = (did: string, content: string) => {
    if (!did || !content) return;
    const key = `${did}:${content.length}:${content.slice(0, 24)}`;
    if (savedAssistantRef.current.has(key)) return;
    savedAssistantRef.current.add(key);
    api.saveDialogMessage(did, { role: 'assistant', content }).catch(() => { savedAssistantRef.current.delete(key); /* 保存失败不阻塞，允许下次兜底重试 */ });
  };
  const { messages, input, handleInputChange, handleSubmit, append, setMessages, stop, isLoading, error: chatError } = useChat({
    api: '/api/chat',
    streamProtocol: 'text',
    onFinish: (msg) => {
      // P0 消息自动保存：流式完成（含降级 / 失败时已产出内容）后落盘 AI 回复
      const did = currentIdRef.current;
      if (!did) return;
      // v5 onFinish 的 msg.content 在长流式 / 异常结束时可能为空或残缺：优先用渲染 parts 聚合
      let content = (msg as any)?.content || '';
      if (!content && Array.isArray((msg as any)?.parts)) {
        content = (msg as any).parts.filter((p: any) => p?.type === 'text').map((p: any) => p?.text || '').join('');
      }
      trySaveAssistant(did, content);
    },
  });
  const streaming = isLoading;
  // F3 兜底：流结束后（onFinish 可能未触发 / content 为空 / 保存失败）仍以页面实际渲染的
  // 最后一条 assistant 消息补存，确保长耗时真实回复也可靠落库
  useEffect(() => {
    if (streaming) return;
    const lastMsg = messages[messages.length - 1];
    if (!lastMsg || lastMsg.role !== 'assistant') return;
    const did = currentIdRef.current;
    if (!did) return;
    trySaveAssistant(did, (lastMsg as any).content || '');
  }, [messages, streaming]);
  const [plusMenu, setPlusMenu] = useState(false);
  const [moreMenu, setMoreMenu] = useState(false);
  const [ctxScope, setCtxScope] = useState<'project' | 'all'>('project');
  const [policyLevel, setPolicyLevel] = useState<'auto' | 'balanced' | 'confirm'>('balanced');
  const [pendingConfirm, setPendingConfirm] = useState<any>(null);
  const fileRef = useRef<HTMLInputElement | null>(null);
  const [attach, setAttach] = useState<{ name: string; text: string } | null>(null);
  const [feed, setFeed] = useState<Array<Record<string, any>>>([]);
  const [selFeed, setSelFeed] = useState<Record<string, any> | null>(null);
  // P0：对话内管理定时任务（创建 / 暂停恢复 / 立即执行 / 删除）
  const [schedOpen, setSchedOpen] = useState(false);
  const [schedList, setSchedList] = useState<Array<Record<string, any>>>([]);
  const [schedForm, setSchedForm] = useState({ title: '', freq: '每日', action: '执行任务', phase: '章节' });
  const [schedBusy, setSchedBusy] = useState(false);
  const [schedMsg, setSchedMsg] = useState<string | null>(null);
  // P2 修复：项目创建入口（侧栏「新建项目」→ 弹窗表单 → 创建项目并自动进入创作会话）
  const [projOpen, setProjOpen] = useState(false);
  const [projForm, setProjForm] = useState({ name: '', genre: '玄幻', style: '', target_words: 1000000, protagonist: '', heroine: '' });
  const [projBusy, setProjBusy] = useState(false);
  const [projMsg, setProjMsg] = useState<string | null>(null);
  const menuItem: React.CSSProperties = { padding: '6px 10px', borderRadius: 7, border: 'none', background: 'transparent', color: '#374151', cursor: 'pointer', fontSize: 12.5, textAlign: 'left', display: 'flex', alignItems: 'center', gap: 6 };
  const onFilePick = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (!f) return;
    const rd = new FileReader();
    rd.onload = () => {
      const txt = String(rd.result || '').slice(0, 4000);
      setAttach({ name: f.name, text: txt });
      setError(null);
    };
    rd.readAsText(f);
    e.target.value = '';
  };
  const lastReply = [...messages].reverse().find((m) => m.role === 'assistant' && !m.content.startsWith('📎'))?.content || '';
  const msgEndRef = useRef<HTMLDivElement | null>(null);

  // 伙伴库（平台级 /partners，运行时注入人设）
  const DEFAULT_PARTNERS = [
    { name: '青鸾', role: '主笔' },
    { name: '墨渊', role: '设定' },
    { name: '拾光', role: '审校' },
    { name: '流萤', role: '文风' },
    { name: '夜枭', role: '伏笔' },
    { name: '白泽', role: '查重' },
    { name: '星尘', role: '灵感' },
  ];
  const PARTNER_COLORS: Record<string, string> = {
    青鸾: '#6366f1', 墨渊: '#0d9488', 拾光: '#b45309', 流萤: '#db2777',
    夜枭: '#4f46e5', 白泽: '#0891b2', 星尘: '#7c3aed',
  };
  const PARTNER_FALLBACK = ['#6366f1', '#0d9488', '#b45309', '#db2777', '#4f46e5', '#0891b2', '#7c3aed', '#ea580c', '#16a34a', '#9333ea'];
  const [partnerList, setPartnerList] = useState<Array<{ name: string; role: string }>>(DEFAULT_PARTNERS);
  const partnerColor = (name: string) => PARTNER_COLORS[name] || PARTNER_FALLBACK[Math.max(0, partnerList.findIndex((p) => p.name === name)) % PARTNER_FALLBACK.length] || '#6366f1';
  // 能力面板默认启用项（创作编排组：写作/规划/管理/只读检索默认开启；发布类默认关闭）
  const ABILITIES = [
    { id: 'skill:叙事引擎技能', label: '叙事引擎', group: '技能', on: true },
    { id: 'skill:书籍规划与润色技能', label: '书籍规划', group: '技能', on: true },
    { id: 'skill:章节管理技能', label: '章节管理', group: '技能', on: true },
    { id: 'skill:敏感词查重', label: '敏感词查重', group: '技能', on: true },
    { id: 'skill:伏笔管理', label: '伏笔管理', group: '技能', on: true },
    { id: 'skill:灵感策划', label: '灵感策划', group: '技能', on: true },
    { id: 'mcp:设定库查询', label: '设定库查询', group: 'MCP', on: true },
    { id: 'mcp:章节统计', label: '章节统计', group: 'MCP', on: true },
    { id: 'plugin:灵感宝库', label: '灵感宝库', group: '插件', on: true },
    { id: 'plugin:平台发布助手', label: '平台发布', group: '插件', on: false },
    { id: 'plugin:定时发布编排', label: '定时发布', group: '插件', on: false },
  ];
  const [installedAbilities, setInstalledAbilities] = useState<Array<{ id: string; label: string; group: '技能' | 'MCP' | '插件'; on: boolean }>>([]);
  const [selPartner, setSelPartner] = useState('auto');
  const partnerDisplay = selPartner === 'auto' ? '青鸾 · 自动分配' : selPartner;
  const partnerGlyph = selPartner === 'auto' ? '青' : selPartner[0];
  const partnerTone = partnerColor(selPartner === 'auto' ? '青鸾' : selPartner);
  const [abilities, setAbilities] = useState<string[]>(ABILITIES.filter((a) => a.on).map((a) => a.id));
  const [showAbilities, setShowAbilities] = useState(false);

  // 能力市场安装并启用的能力动态并入对话面板
  useEffect(() => {
    api
      .request('/abilities')
      .then((r: any) => {
        const map: Record<string, string> = { skill: '技能', plugin: '插件', mcp: 'MCP' };
        const rows: Array<{ id: string; label: string; group: '技能' | 'MCP' | '插件'; on: boolean }> = [];
        for (const t of ['skill', 'plugin', 'mcp']) {
          for (const a of (r?.[t] || [])) {
            if (!a?.id || !a?.enabled) continue;
            const id = `${t}:${a.id}`;
            if (ABILITIES.some((b) => b.id === id || b.label === (a.name || a.id))) continue;
            rows.push({ id, label: a.name || a.id, group: map[t] as '技能' | 'MCP' | '插件', on: false });
          }
        }
        setInstalledAbilities(rows);
      })
      .catch(() => { /* 已安装能力加载失败不阻塞 */ });
  }, []);

  // 伙伴下拉动态化——平台级伙伴库
  useEffect(() => {
    api
      .request('/partners')
      .then((r: any) => {
        const rows: Array<{ name: string; role: string }> = [];
        for (const [name, v] of Object.entries(r || {})) {
          rows.push({ name, role: (v as any)?.role || '创作伙伴' });
        }
        if (rows.length) setPartnerList(rows);
      })
      .catch(() => { /* 伙伴库加载失败不阻塞 */ });
  }, []);

  // 版本历史 / 回滚
  const [showVersions, setShowVersions] = useState(false);
  const [versions, setVersions] = useState<Array<Record<string, unknown>>>([]);
  const [vLoading, setVLoading] = useState(false);
  const [viewContent, setViewContent] = useState<string | null>(null);
  const [vMsg, setVMsg] = useState<string | null>(null);

  // 模型切换
  const [modelList, setModelList] = useState<string[]>([]);
  const [selModel, setSelModel] = useState('自动调度');

  // 对话历史：后端（跨设备）与本地 localStorage 合并去重
  useEffect(() => {
    try { setKnown(JSON.parse(localStorage.getItem(LS_KEY) || '[]')); } catch { /* ignore */ }
    api
      .request('/dialogs')
      .then((r: any) => {
        const remote: Dialog[] = (r?.dialogs || []).map((d: any) => ({
          id: d.id, project_id: d.project_id, title: d.title,
          partner: d.partner, chapter_ref: d.chapter_ref,
          last_short: d.last_short, model: d.model, updated_at: d.updated_at,
        }));
        if (remote.length) {
          setKnown((prev) => {
            const seen = new Set(remote.map((x) => x.id));
            const merged = [...remote, ...(prev || []).filter((x) => !seen.has(x.id))];
            localStorage.setItem(LS_KEY, JSON.stringify(merged));
            return merged;
          });
        }
      })
      .catch(() => { /* 后端对话历史拉取失败不阻塞 */ });
  }, []);

  useEffect(() => {
    // /models/config 含凭证映射、仅管理员可读；普通用户走只读的 /models/available。
    // 端点不可用时保留空列表，UI 仍有「自动调度」默认项，不阻塞对话。
    api
      .request('/models/available')
      .then((r: any) => {
        const list: string[] = (r?.available_models || []).filter(Boolean);
        if (list.length) setModelList(list);
      })
      .catch(() => { /* 模型列表加载失败不阻塞，保留自动调度 */ });
  }, []);

  useEffect(() => {
    msgEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // 菜单外部点击关闭（+ 更多 / …）
  useEffect(() => {
    if (!plusMenu && !moreMenu) return;
    const h = (e: MouseEvent) => {
      const t = e.target as HTMLElement;
      if (!t.closest?.('button')) { setPlusMenu(false); setMoreMenu(false); }
    };
    document.addEventListener('mousedown', h);
    return () => document.removeEventListener('mousedown', h);
  }, [plusMenu, moreMenu]);

  const persist = (list: Dialog[]) => {
    setKnown(list);
    localStorage.setItem(LS_KEY, JSON.stringify(list));
  };

  // 「新建对话」：直接进入欢迎态（首条消息自动创建对话）；若指定主题可先创建空会话
  const startNew = () => {
    setCurrent(null);
    setMessages([]);
    setSelPartner('auto');
    setIntent(null); setIntentResult(null); setPendingConfirm(null); setSelFeed(null);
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

  // P0 消息历史回显：打开对话时从后端加载该对话已保存的消息（刷新 / 重开不丢）
  const loadHistory = async (d: Dialog) => {
    if (!d?.id) return;
    try {
      const r = await api.getDialogMessages(d.id);
      const hist = (r?.messages || []).map((m: any, idx: number) => ({
        id: `${d.id}-h${idx}`,
        role: m.role === 'user' ? ('user' as const) : ('assistant' as const),
        content: m.content || '',
      }));
      setMessages(hist);
    } catch { /* 历史读取失败不阻塞，保持空会话 */ }
  };

  const removeLocal = (id: string) => {
    persist(known.filter((k) => k.id !== id));
    if (current?.id === id) { setCurrent(null); setMessages([]); }
    // F6 修复：同步删除后端会话及其消息（此前后端无删除接口，换设备/重登后旧会话仍会拉回）
    api.request(`/dialogs/${encodeURIComponent(id)}`, { method: 'DELETE' }).catch(() => { /* 后端删除失败不阻塞本地移除 */ });
  };

  // 跨页创建（平台侧栏「开始新对话」）：URL 携带 ?dialog=，加载完成后自动选中该对话并进入聊天
  useEffect(() => {
    if (!pendingDialogId || !known.length) return;
    const hit = known.find((k) => k.id === pendingDialogId);
    if (hit) {
      setCurrent(hit);
      setMessages([]);
      setSelPartner(hit.partner || 'auto');
      refreshStatus(hit);
      loadHistory(hit);
      setPendingDialogId(null);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [known, pendingDialogId]);

  // 组装桥接请求体（章节 / 伙伴 / 能力 / 本地资料 / 知识范围 / 模型）
  const buildBody = (msg: string, cur?: Dialog | null) => {
    const c = cur || current;
    const ref = parseChapterRef(c?.chapter_ref);
    return {
      project_id: c?.project_id,
      chapter_id: ref ? `${ref.vol}-${ref.ch}` : c?.id,
      model: selModel === '自动调度' ? undefined : selModel,
      partner: selPartner,
      abilities,
      context: attach?.text || undefined,
      scope: ctxScope,
      token: getAuthToken() || '',
    };
  };

  // 发送：未选中对话时首条消息自动创建对话（默认主智能体·青鸾自动分配）
  const send = async () => {
    if (!input.trim() || streaming) return;
    const msg = input.trim();
    setIntent(null); setIntentResult(null); setError(null);
    let cur = current;
    if (!cur) {
      try {
        const d = await api.openDialog({ project_id: projectId || undefined, title: msg.slice(0, 18) });
        persist([d, ...known.filter((k) => k.id !== d.id)]);
        setCurrent(d); setSelPartner('auto'); setMessages([]);
        cur = d;
      } catch (e: any) { setError(e.message || '创建对话失败'); return; }
    }
    if (!cur) return;

    api.saveDialogMessage(cur.id, { role: 'user', content: msg }).catch(() => { /* 保存失败不阻塞 */ });

    if (cur.project_id) {
      api.recognizeIntent({ user_input: msg, project_id: cur.project_id }).then((r: any) => {
        setIntent(r);
      }).catch(() => { /* 识别失败不阻塞对话 */ });
    }

    handleSubmit(undefined as any, { body: buildBody(msg, cur) });
  };

  // 重新生成：截断消息流后 append（按当前伙伴 / 模型重跑目标用户消息）
  const regenAt = (idx: number) => {
    if (!current || streaming) return;
    let userMsg: string | null = null;
    let cutIdx = 0;
    for (let i = idx - 1; i >= 0; i--) {
      if (messages[i].role === 'user') { userMsg = messages[i].content; cutIdx = i; break; }
    }
    if (!userMsg) return;
    setError(null);
    setMessages(messages.slice(0, cutIdx + 1));
    setIntent(null); setIntentResult(null);
    api.recognizeIntent({ user_input: userMsg, project_id: current.project_id }).then((r: any) => {
      setIntent(r);
    }).catch(() => { /* 识别失败不阻塞对话 */ });
    append({ role: 'user', content: userMsg }, { body: buildBody(userMsg) });
  };

  // useChat 请求错误 → 并入 error 条
  useEffect(() => {
    if (chatError) setError((chatError as any)?.message || '对话请求失败');
  }, [chatError]);

  const writeChapter = async () => {
    if (!current || !lastReply) return;
    const ref = parseChapterRef(current.chapter_ref);
    if (!ref) { setError('该会话未绑定章节引用，无法写入（请在更多中选择「绑定章节」）'); return; }
    if (!confirm(`将 AI 生成的正文整章覆写到 卷${ref.vol} 第${ref.ch} 章？原内容会先做版本备份。`)) return;
    try {
      const r = await api.rewriteChapter(current.project_id, ref.vol, ref.ch, lastReply, 'dialogs 生成链路');
      setError(r.message || null);
    } catch (e: any) {
      setError(e.message || '写入失败');
    }
  };

  const [verDialog, setVerDialog] = useState<Dialog | null>(null);

  const openVersions = async (d: Dialog) => {
    const ref = parseChapterRef(d.chapter_ref);
    if (!ref) { setError('该会话未绑定章节引用（无法查看版本）'); return; }
    setVerDialog(d);
    setVMsg(null); setViewContent(null); setVLoading(true); setShowVersions(true);
    try {
      const r = await api.listVersions(d.project_id, ref.vol, ref.ch);
      setVersions(r.versions || []);
    } catch (e: any) {
      setVMsg('版本列表读取失败：' + (e.message || e));
    } finally {
      setVLoading(false);
    }
  };

  const viewVersion = async (vid: string) => {
    if (!verDialog) return;
    const ref = parseChapterRef(verDialog.chapter_ref);
    if (!ref) return;
    setVMsg(null);
    try {
      const r = await api.getVersionContent(verDialog.project_id, ref.vol, ref.ch, vid);
      setViewContent(r.content || '（空内容）');
    } catch (e: any) {
      setVMsg('版本内容读取失败：' + (e.message || e));
    }
  };

  const restoreVer = async (vid: string) => {
    if (!verDialog) return;
    const ref = parseChapterRef(verDialog.chapter_ref);
    if (!ref) return;
    if (!confirm(`确认恢复到版本 ${vid}？当前正文会先自动备份为 *_backup 版本。`)) return;
    try {
      const r = await api.restoreVersion(verDialog.project_id, ref.vol, ref.ch, vid);
      setVMsg((r as any).message || `已恢复到版本 ${vid}`);
      setViewContent(null);
      const list = await api.listVersions(verDialog.project_id, ref.vol, ref.ch);
      setVersions(list.versions || []);
    } catch (e: any) {
      setVMsg('恢复失败：' + (e.message || e));
    }
  };

  const confirmExecute = async (withConfirm = false) => {
    if (!intent) return;
    setIntentBusy(true);
    setIntentResult(null);
    setError(null);
    try {
      const r = await api.executeIntent({ project_id: projectId, intent, confirmed: withConfirm });
      if (r?.requires_confirmation && !withConfirm) {
        setPendingConfirm(r);
        return;
      }
      setPendingConfirm(null);
      setIntentResult(r);
      setError(null);
      if (r?.success) {
        const modeTag = r.policy === 'auto' ? '（已自动执行）' : r.policy === 'confirm' ? '（已确认执行）' : '';
        const asContent = `✅ 意图「${intent.intent}」${modeTag}\n${r.result_text || '执行完成'}`;
        setMessages((m) => [...m, { role: 'assistant', content: asContent }] as any);
        if (current?.id) api.saveDialogMessage(current.id, { role: 'assistant', content: asContent }).catch(() => {});
      } else {
        const asContent = `⚠️ 意图「${intent.intent}」未完成：${r.result_text || '请查看上方详情或重试'}`;
        setMessages((m) => [...m, { role: 'assistant', content: asContent }] as any);
        if (current?.id) api.saveDialogMessage(current.id, { role: 'assistant', content: asContent }).catch(() => {});
      }
    } catch (e: any) {
      setError('意图执行失败：' + (e.message || e));
      setIntentResult(null);
    } finally {
      setIntentBusy(false);
    }
  };

  // 确认卡片「同意执行」→ 带 confirmed 二次调用
  const approvePending = async () => {
    if (!pendingConfirm) return;
    setPendingConfirm(null);
    await confirmExecute(true);
  };

  // 对话自动调用三档——加载用户档位（默认 B）
  useEffect(() => {
    api.getAgentPolicy().then((r: any) => {
      if (r?.policy) setPolicyLevel(r.policy);
    }).catch(() => {
      const local = localStorage.getItem('agent_policy') as 'auto' | 'balanced' | 'confirm' | null;
      if (local && ['auto', 'balanced', 'confirm'].includes(local)) setPolicyLevel(local);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const cyclePolicy = async () => {
    const next: 'auto' | 'balanced' | 'confirm' = policyLevel === 'auto' ? 'balanced' : policyLevel === 'balanced' ? 'confirm' : 'auto';
    setPolicyLevel(next);
    localStorage.setItem('agent_policy', next);
    try { await api.saveAgentPolicy(next); } catch { /* 离线时仅本地生效 */ }
  };

  // A 档（完全自动）下只读动作自动执行
  useEffect(() => {
    if (intent && policyLevel === 'auto' && !intent.need_frontend_action && !intentBusy && !intentResult) {
      confirmExecute();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [intent, policyLevel]);

  // 定时任务执行结果推送到对话流
  const loadFeed = async () => {
    try {
      const items = await api.dialogFeed(projectId);
      setFeed(items || []);
    } catch { /* 拉取失败不阻塞对话 */ }
  };
  useEffect(() => { loadFeed(); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [projectId]);

  // P0：对话内定时任务管理（创建 / 暂停恢复 / 立即执行 / 删除；也可直接在对话里自然语言创建）
  const loadSchedules = async () => {
    try {
      setSchedList(await api.listSchedules(projectId));
      setSchedMsg(null);
    } catch { setSchedMsg('定时任务列表读取失败'); }
  };
  const toggleSched = async (s: Record<string, any>) => {
    setSchedBusy(true);
    try {
      await api.updateSchedule(s.id, { enabled: !s.enabled });
      // P3 修复：乐观更新本地列表（暂停/恢复即时切换，不依赖列表重拉）
      setSchedList((prev) => prev.map((x) => (x.id === s.id ? { ...x, enabled: !s.enabled } : x)));
      await loadSchedules();
    } catch (e: any) { setSchedMsg(e.message || '操作失败'); }
    finally { setSchedBusy(false); }
  };
  const runSched = async (s: Record<string, any>) => {
    setSchedBusy(true);
    try {
      await api.runScheduleNow(s.id);
      setSchedMsg(`已触发「${s.title}」，执行结果稍后出现在「定时任务产出」`);
      await loadSchedules();
    } catch (e: any) { setSchedMsg(e.message || '触发失败'); }
    finally { setSchedBusy(false); }
  };
  const delSched = async (s: Record<string, any>) => {
    if (!confirm(`删除定时任务「${s.title}」？`)) return;
    setSchedBusy(true);
    try {
      await api.deleteSchedule(s.id);
      // P3 修复：乐观移除本地列表（删除后弹窗不再残留已删任务）
      setSchedList((prev) => prev.filter((x) => x.id !== s.id));
      await loadSchedules();
    } catch (e: any) { setSchedMsg(e.message || '删除失败'); }
    finally { setSchedBusy(false); }
  };
  const createSched = async () => {
    if (!schedForm.title.trim()) { setSchedMsg('请填写任务标题'); return; }
    setSchedBusy(true); setSchedMsg(null);
    try {
      await api.createSchedule({
        project_id: projectId || undefined,
        title: schedForm.title.trim(),
        freq: schedForm.freq as any,
        action: schedForm.action,
        phase: schedForm.phase,
      });
      setSchedForm({ title: '', freq: '每日', action: '执行任务', phase: '章节' });
      await loadSchedules();
      setSchedMsg('已创建。也可以直接在对话里说「每天早上 9 点写一章」等自然语言创建 / 管理');
    } catch (e: any) { setSchedMsg(e.message || '创建失败'); }
    finally { setSchedBusy(false); }
  };

  // P2 修复：创建项目 → 记忆为当前项目 → 自动创建项目会话并进入
  const createProject = async () => {
    if (!projForm.name.trim()) { setProjMsg('请填写书名'); return; }
    setProjBusy(true); setProjMsg(null);
    try {
      const r = await api.createProject({
        name: projForm.name.trim(),
        genre: projForm.genre,
        style: projForm.style,
        target_words: projForm.target_words,
        protagonist_name: projForm.protagonist || undefined,
        heroine_name: projForm.heroine || undefined,
      });
      const pid = (r as any)?.project?.project_id || (r as any)?.project_id;
      if (!pid) { setProjMsg('项目创建失败：未返回 project_id'); return; }
      localStorage.setItem('opennovel-selected-project', pid);
      setProjectId(pid);
      const d = await api.openDialog({ project_id: pid, title: `《${projForm.name.trim()}》创作会话` });
      persist([d, ...known.filter((k) => k.id !== d.id)]);
      setCurrent(d); setMessages([]); setSelPartner('auto');
      setProjOpen(false);
      setProjMsg(null);
      setProjForm({ name: '', genre: '玄幻', style: '', target_words: 1000000, protagonist: '', heroine: '' });
      setError(null);
    } catch (e: any) { setProjMsg(e.message || '创建失败'); }
    finally { setProjBusy(false); }
  };

  // 会话列表分组：独立对话 / 项目内对话
  const standalone = known.filter((d) => !d.project_id || d.project_id === 'standalone');
  const projectDialogs = known.filter((d) => d.project_id && d.project_id !== 'standalone');

  return (
    <div className="flex flex-col h-screen" style={{ backgroundColor: 'var(--background)', color: 'var(--foreground)' }}>
      <style>{`@keyframes onBlink{0%,100%{opacity:1}50%{opacity:0}}.stream-cursor{animation:onBlink 1s step-end infinite}@keyframes onDot{0%,80%,100%{opacity:.25;transform:scale(.85)}40%{opacity:1;transform:scale(1)}}.stream-dot{animation:onDot 1.2s ease-in-out infinite}.stream-dot:nth-child(2){animation-delay:.2s}.stream-dot:nth-child(3){animation-delay:.4s}`}</style>

      {/* ── 顶部极简栏：当前对话标题 + 智能体徽标（导航交给左侧菜单栏） ── */}
      <header className="flex items-center gap-3 px-5 h-14 shrink-0 border-b" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
        <span className="w-8 h-8 rounded-lg flex items-center justify-center text-sm font-bold" style={{ backgroundColor: 'color-mix(in srgb, var(--primary) 12%, transparent)', color: 'var(--primary)' }}>
          <Feather size={16} />
        </span>
        <div className="min-w-0 flex-1">
          {current ? (
            <>
              <h1 className="text-sm font-semibold truncate" style={{ fontFamily: 'var(--font-serif)' }}>{current.title || '新对话'}</h1>
              <p className="text-[11px] truncate" style={{ color: 'var(--muted-foreground)' }}>
                {partnerDisplay}
                {current.chapter_ref ? ` · ${current.chapter_ref}` : ''}
                {current.project_id && current.project_id !== 'standalone' ? ` · 项目 ${current.project_id}` : ' · 独立对话'}
              </p>
            </>
          ) : (
            <>
              <h1 className="text-sm font-semibold" style={{ fontFamily: 'var(--font-serif)' }}>对话</h1>
              <p className="text-[11px]" style={{ color: 'var(--muted-foreground)' }}>输入创作指令或任务，主智能体·青鸾自动分配</p>
            </>
          )}
        </div>
        <button onClick={startNew} title="新建对话"
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-colors"
          style={{ border: '1px solid var(--border)', color: 'var(--foreground)', backgroundColor: 'var(--card)' }}>
          <Plus size={14} /> 新建对话
        </button>
      </header>

      <div className="flex flex-1 overflow-hidden">
        {/* ── 左侧会话历史栏（豆包式窄栏） ── */}
        <aside className="w-72 shrink-0 border-r flex flex-col" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
          <div className="px-3 py-3 border-b" style={{ borderColor: 'var(--border)' }}>
            <button onClick={startNew}
              className="w-full flex items-center justify-center gap-2 py-2 rounded-lg text-sm font-semibold transition-colors"
              style={{ backgroundColor: 'var(--primary)', color: 'var(--primary-foreground)' }}>
              <Plus size={15} /> 开始新对话
            </button>
            <button onClick={() => setProjOpen(true)}
              className="w-full mt-1.5 flex items-center justify-center gap-2 py-1.5 rounded-lg text-xs font-medium transition-colors"
              style={{ border: '1px solid var(--border)', color: 'var(--foreground)', backgroundColor: 'var(--card)' }}>
              <BookOpen size={13} /> 新建项目
            </button>
          </div>
          <div className="flex-1 overflow-y-auto px-2 py-2 space-y-0.5">
            {known.length === 0 && (
              <p className="px-3 py-6 text-center text-xs" style={{ color: 'var(--muted-foreground)' }}>
                暂无对话记录<br />输入第一条消息将自动创建对话
              </p>
            )}

            {standalone.length > 0 && (
              <>
                <p className="px-3 pt-2 pb-1 text-[11px] font-medium" style={{ color: 'var(--muted-foreground)' }}>独立对话</p>
                {standalone.map((d) => <SessionItem key={d.id} d={d} active={current?.id === d.id} onClick={() => { setCurrent(d); setMessages([]); setSelPartner(d.partner || 'auto'); setSelFeed(null); refreshStatus(d); loadHistory(d); }} onRemove={removeLocal} onVersions={openVersions} partnerTone={partnerColor(d.partner || '青鸾')} />)}
              </>
            )}
            {projectDialogs.length > 0 && (
              <>
                <p className="px-3 pt-2 pb-1 text-[11px] font-medium" style={{ color: 'var(--muted-foreground)' }}>项目对话</p>
                {projectDialogs.map((d) => <SessionItem key={d.id} d={d} active={current?.id === d.id} onClick={() => { setCurrent(d); setMessages([]); setSelPartner(d.partner || 'auto'); setSelFeed(null); refreshStatus(d); loadHistory(d); }} onRemove={removeLocal} onVersions={openVersions} partnerTone={partnerColor(d.partner || '青鸾')} />)}
              </>
            )}
          </div>

          {/* 定时任务产出（会话流内嵌） */}
          <div className="shrink-0 border-t px-3 py-3" style={{ borderColor: 'var(--border)' }}>
            <p className="m-0 mb-2 text-[11px] font-semibold flex items-center gap-1.5" style={{ color: 'var(--muted-foreground)' }}>
              <Clock size={12} /> 定时任务产出
              <button onClick={loadFeed} title="刷新" className="ml-auto border-none bg-transparent cursor-pointer text-[11px]" style={{ color: 'var(--muted-foreground)' }}>刷新</button>
            </p>
            {feed.length === 0 ? (
              <p className="text-[11px] m-0" style={{ color: 'var(--muted-foreground)' }}>暂无（定时任务执行后自动出现在这里）</p>
            ) : (
              <div className="space-y-1.5 max-h-40 overflow-y-auto">
                {feed.slice(0, 8).map((f) => (
                  <div key={f.id} onClick={() => setSelFeed(selFeed?.id === f.id ? null : f)}
                    className="rounded-lg px-2.5 py-2 cursor-pointer"
                    style={{ border: selFeed?.id === f.id ? '1px solid var(--primary)' : '1px solid var(--border)', backgroundColor: selFeed?.id === f.id ? 'color-mix(in srgb, var(--primary) 8%, transparent)' : 'transparent' }}>
                    <p className="m-0 text-xs font-medium truncate" style={{ color: 'var(--foreground)' }}>{f.title || '定时任务'}{f.chapter_ref ? <span className="text-[10px]" style={{ color: 'var(--muted-foreground)' }}> · {f.chapter_ref}</span> : null}</p>
                    <p className="m-0 text-[10px] truncate" style={{ color: 'var(--muted-foreground)' }}>{f.action} · {f.phase || '—'} · {relTime(f.at)}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </aside>

        {/* ── 右侧聊天区 ── */}
        <main className="flex-1 flex flex-col min-w-0">
          {error && (
            <div className="mx-auto mt-3 px-4 py-2 rounded-lg text-xs" style={{ backgroundColor: 'color-mix(in srgb, #dc2626 10%, transparent)', color: '#dc2626', maxWidth: 720, width: '92%' }}>
              {error}
              <button onClick={() => setError(null)} className="ml-2 border-none bg-transparent cursor-pointer" style={{ color: '#dc2626' }}>✕</button>
            </div>
          )}
          {loading && <p className="text-center text-xs py-1" style={{ color: 'var(--muted-foreground)' }}>加载中…</p>}

          {/* 消息区 / 欢迎态 */}
          <div className="flex-1 overflow-y-auto">
            <div className="max-w-3xl mx-auto px-5 py-6 space-y-5" style={{ minHeight: '100%', display: 'flex', flexDirection: 'column' }}>
              {!current && messages.length === 0 && (
                <div className="flex-1 flex flex-col items-center justify-center text-center gap-3" style={{ paddingTop: 40 }}>
                  <div className="w-14 h-14 rounded-2xl flex items-center justify-center" style={{ backgroundColor: 'color-mix(in srgb, var(--primary) 12%, transparent)', color: 'var(--primary)' }}>
                    <MessageSquare size={26} />
                  </div>
                  <h2 className="text-2xl font-bold" style={{ fontFamily: 'var(--font-serif)' }}>今天想写点什么？</h2>
                  <p className="text-sm max-w-md mx-auto" style={{ color: 'var(--muted-foreground)' }}>
                    直接输入创作指令或工作任务，AI 自动理解并完成——写章节 / 查设定 / 生成大纲 / 审校 / 定时发布…<br />
                    首条消息将自动创建为一段新对话（主智能体·青鸾自动分配）
                  </p>
                  <div className="flex flex-wrap gap-2 justify-center mt-1 max-w-2xl">
                    {WELCOME_QUICK.map((sg) => (
                      <button key={sg} onClick={() => quickAsk(sg)}
                        className="flex items-center gap-1.5 px-3.5 py-2 rounded-full text-[12.5px] transition-colors hover:bg-[var(--muted)]"
                        style={{ border: '1px solid var(--border)', backgroundColor: 'var(--card)', color: 'var(--foreground)' }}>
                        <Sparkles size={12} style={{ color: 'var(--primary)' }} /> {sg}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {current && messages.length === 0 && (
                <div className="flex-1 flex flex-col items-center justify-center text-center gap-2">
                  <span className="w-10 h-10 rounded-full flex items-center justify-center text-sm font-bold" style={{ backgroundColor: partnerTone, color: '#fff' }}>{partnerGlyph}</span>
                  <p className="text-sm" style={{ color: 'var(--muted-foreground)' }}>开始和 {partnerDisplay} 对话吧</p>
                  <div className="flex flex-wrap gap-2 justify-center mt-1 max-w-2xl">
                    {WELCOME_QUICK.slice(0, 4).map((sg) => (
                      <button key={sg} onClick={() => quickAsk(sg)}
                        className="px-3.5 py-1.5 rounded-full text-[12.5px] transition-colors hover:bg-[var(--muted)]"
                        style={{ border: '1px solid var(--border)', backgroundColor: 'var(--card)', color: 'var(--foreground)' }}>
                        {sg}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {messages.map((m, i) => {
                const isPureInject = m.content.startsWith('📎') && m.content.length < 120;
                const showRegen = m.role === 'assistant' && !isPureInject && !m.content.startsWith('（生成失败') && !(streaming && i === messages.length - 1);
                const isLastStreaming = streaming && i === messages.length - 1;
                return (
                  <div key={i} className="flex gap-3" style={{ justifyContent: m.role === 'user' ? 'flex-end' : 'flex-start' }}>
                    {m.role === 'assistant' && (
                      <span className="w-8 h-8 rounded-lg flex items-center justify-center text-xs font-semibold shrink-0" style={{ backgroundColor: partnerTone, color: '#fff' }}>
                        {partnerGlyph}
                      </span>
                    )}
                    <div className="flex-1 min-w-0 max-w-[85%]">
                      {m.role === 'assistant' && (
                        <div className="flex items-center gap-2 mb-1">
                          <span className="text-xs font-semibold" style={{ color: partnerTone }}>{partnerDisplay}</span>
                          <button onClick={() => copyMsg(i, m.content)} title="复制这条回复"
                            className="border-none bg-transparent cursor-pointer text-[11px] flex items-center gap-1 p-0"
                            style={{ color: copiedId === i ? '#059669' : 'var(--muted-foreground)' }}>
                            {copiedId === i ? <Check size={11} /> : <Copy size={11} />} {copiedId === i ? '已复制' : '复制'}
                          </button>
                        </div>
                      )}
                      <div className="rounded-xl px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap"
                        style={{
                          backgroundColor: m.role === 'user' ? 'var(--primary)' : 'var(--card)',
                          color: m.role === 'user' ? 'var(--primary-foreground)' : 'var(--foreground)',
                          border: m.role === 'user' ? 'none' : '1px solid var(--border)',
                        }}>
                        {m.role === 'user' ? (
                          m.content
                        ) : (
                          <>
                            <ReactMarkdown components={mdComponents as any}>{m.content}</ReactMarkdown>
                            {isLastStreaming && <span className="stream-cursor" style={{ color: 'var(--primary)' }}>▍</span>}
                          </>
                        )}
                      </div>
                      {showRegen && (
                        <button onClick={() => regenAt(i)} title="按当前伙伴 / 模型重新生成这条回复"
                          className="mt-1 px-3 py-1 rounded-md text-[11.5px] inline-flex items-center gap-1 cursor-pointer"
                          style={{ border: '1px solid var(--border)', backgroundColor: 'var(--card)', color: 'var(--foreground)' }}>
                          <RotateCcw size={11} /> 重新生成
                        </button>
                      )}
                    </div>
                  </div>
                );
              })}

              {streaming && messages.length > 0 && messages[messages.length - 1].role === 'user' && (
                <div className="flex gap-3">
                  <span className="w-8 h-8 rounded-lg flex items-center justify-center text-xs font-semibold shrink-0" style={{ backgroundColor: partnerTone, color: '#fff' }}>{partnerGlyph}</span>
                  <div className="rounded-xl px-4 py-3 flex items-center gap-2" style={{ border: '1px solid var(--border)', backgroundColor: 'var(--card)' }}>
                    {[0, 1, 2].map((d) => <span key={d} className="stream-dot" style={{ width: 6, height: 6, borderRadius: '50%', backgroundColor: 'var(--primary)', display: 'inline-block' }} />)}
                    <span className="text-xs ml-1" style={{ color: 'var(--muted-foreground)' }}>正在思考…</span>
                  </div>
                </div>
              )}

              {/* 意图识别 / 执行卡片 */}
              {intent && (
                <div className="rounded-xl p-3.5 grid gap-2 text-[13px] self-start w-full max-w-[85%]"
                  style={{ backgroundColor: 'color-mix(in srgb, var(--primary) 6%, transparent)', border: '1px solid color-mix(in srgb, var(--primary) 30%, transparent)' }}>
                  <p className="m-0"><b>意图：</b>{intent.intent}（置信度 {Math.round((intent.confidence || 0) * 100)}%）</p>
                  <p className="m-0"><b>动作：</b>{intent.action} {intent.need_frontend_action ? '· 需前端确认后执行' : '· 可自动执行'}</p>
                  {intent.params && Object.keys(intent.params).length > 0 && (
                    <p className="m-0"><b>参数：</b>{JSON.stringify(intent.params)}</p>
                  )}
                  <p className="m-0" style={{ color: 'var(--muted-foreground)' }}>{intent.reply}</p>
                  <div className="flex items-center gap-2.5 mt-1">
                    <button onClick={() => confirmExecute(false)} disabled={intentBusy}
                      className="px-3.5 py-1.5 rounded-lg text-xs font-semibold border-none cursor-pointer text-white disabled:opacity-60"
                      style={{ backgroundColor: intent.need_frontend_action ? 'var(--primary)' : '#059669' }}>
                      {intentBusy ? '执行中…' : intent.need_frontend_action ? '执行（按当前档位）' : '执行'}
                    </button>
                    <span className="text-xs" style={{ color: 'var(--muted-foreground)' }}>
                      {policyLevel === 'auto' && !intent.need_frontend_action ? 'A 档：只读动作已自动执行；' : policyLevel === 'confirm' ? 'C 档：全部动作需确认；' : ''}写入 / 外部副作用按档位确认
                    </span>
                  </div>
                  {pendingConfirm && (
                    <div className="mt-2 rounded-lg p-2.5 grid gap-1.5" style={{ backgroundColor: 'var(--card)', border: '1px solid #f59e0b' }}>
                      <p className="m-0 text-xs"><b style={{ color: '#b45309' }}>⚠ 需确认后执行</b>
                        {pendingConfirm.capability && <span className="ml-2 text-xs" style={{ color: '#0f766e' }}>能力：{pendingConfirm.capability}</span>}
                      </p>
                      <p className="m-0 text-xs">{pendingConfirm.result_text}</p>
                      {pendingConfirm.preview && <p className="m-0 text-xs" style={{ color: 'var(--muted-foreground)' }}>{pendingConfirm.preview}</p>}
                      <div className="flex gap-2 mt-1">
                        <button onClick={approvePending} disabled={intentBusy} className="px-3 py-1 rounded-lg text-xs font-semibold border-none cursor-pointer text-white" style={{ backgroundColor: '#059669' }}>
                          {intentBusy ? '执行中…' : '同意执行'}
                        </button>
                        <button onClick={() => setPendingConfirm(null)} className="px-3 py-1 rounded-lg text-xs cursor-pointer" style={{ border: '1px solid var(--border)', backgroundColor: 'var(--card)', color: 'var(--foreground)' }}>取消</button>
                      </div>
                    </div>
                  )}
                  {intentResult && (
                    <div className="mt-2 rounded-lg p-2.5 grid gap-1.5" style={{ backgroundColor: 'var(--card)', border: '1px solid var(--border)' }}>
                      <p className="m-0 text-xs"><b style={{ color: intentResult.success ? '#059669' : '#dc2626' }}>{intentResult.success ? '✓ 执行成功' : '✗ 执行失败'}</b>
                        {intentResult.skill_used && <span className="ml-2" style={{ color: 'var(--primary)' }}>技能：{intentResult.skill_used}</span>}
                        {intentResult.capability && <span className="ml-2" style={{ color: '#0f766e' }}>能力：{intentResult.capability}</span>}
                      </p>
                      {intentResult.policy && (
                        <p className="m-0 text-xs">
                          <b style={{ color: intentResult.policy === 'auto' ? '#059669' : intentResult.policy === 'confirm' ? '#b45309' : '#dc2626' }}>
                            {intentResult.policy === 'auto' ? '● 自动执行（只读能力，无需确认）' : intentResult.policy === 'confirm' ? '● 需确认（外部副作用 / 写入）' : '● 已拒绝（高风险）'}
                          </b>
                        </p>
                      )}
                      <p className="m-0 text-xs">{intentResult.result_text}</p>
                      {intentResult.preview && <p className="m-0 text-xs" style={{ color: 'var(--muted-foreground)' }}>{intentResult.preview}</p>}
                      {intentResult.chapter_ref && <p className="m-0 text-xs" style={{ color: 'var(--muted-foreground)' }}>章节：{intentResult.chapter_ref}</p>}
                      {intentResult.task_id && <p className="m-0 text-xs" style={{ color: 'var(--muted-foreground)' }}>任务：{intentResult.task_id}</p>}
                      {intentResult.detail && (
                        <pre className="text-xs leading-relaxed m-0 rounded-lg p-2 overflow-auto max-h-44" style={{ whiteSpace: 'pre-wrap', fontFamily: 'inherit', color: 'var(--foreground)', backgroundColor: 'var(--muted)' }}>{intentResult.detail}</pre>
                      )}
                    </div>
                  )}
                </div>
              )}

              {/* 定时任务产出详情 */}
              {selFeed && !current && (
                <div className="rounded-xl p-4 grid gap-2 self-start w-full max-w-[85%]" style={{ backgroundColor: 'var(--card)', border: '1px solid var(--border)' }}>
                  <div className="flex items-center gap-2">
                    <Clock size={14} style={{ color: 'var(--primary)' }} />
                    <b className="text-sm">{selFeed.title || '定时任务产出'}</b>
                    {selFeed.chapter_ref && <span className="text-[10px] px-1.5 py-0.5 rounded-full" style={{ backgroundColor: 'color-mix(in srgb, #b45309 12%, transparent)', color: '#b45309' }}>{selFeed.chapter_ref}</span>}
                  </div>
                  <p className="m-0 text-xs" style={{ color: 'var(--muted-foreground)' }}>
                    动作：{selFeed.action}｜阶段：{selFeed.phase || '—'}｜{selFeed.project_id ? `项目 ${selFeed.project_id}` : '平台级'}｜{new Date(selFeed.at).toLocaleString('zh-CN')}
                  </p>
                  {selFeed.note && <p className="m-0 text-xs" style={{ color: 'var(--foreground)' }}>{selFeed.note}</p>}
                  {selFeed.preview && <p className="m-0 text-xs leading-relaxed whitespace-pre-wrap" style={{ color: 'var(--foreground)' }}>{selFeed.preview}</p>}
                  <button onClick={() => setSelFeed(null)} className="self-start px-3 py-1 rounded-lg text-xs cursor-pointer" style={{ border: '1px solid var(--border)', color: 'var(--foreground)' }}>收起</button>
                </div>
              )}
              <div ref={msgEndRef} />
            </div>
          </div>

          {/* ── 底部输入区（常驻；欢迎态也可直接输入） ── */}
          <div className="shrink-0 px-5 pb-4 pt-2 border-t" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
            {/* 对话框工具条：智能体（默认主智能体自动分配）/ 能力 / 模型 */}
            <div className="flex items-center gap-2 flex-wrap mb-2">
              <div className="relative flex items-center gap-1.5">
                <select value={selPartner} onChange={(e) => {
                  const v = e.target.value;
                  setSelPartner(v);
                  // F7 修复：切换智能体即持久化——更新当前会话 partner（本地 known + 后端），重开 / 换设备保持
                  const cid = current?.id;
                  if (cid) {
                    setCurrent((prev) => (prev ? { ...prev, partner: v } : prev));
                    setKnown((prev) => {
                      const next = prev.map((k) => (k.id === cid ? { ...k, partner: v } : k));
                      localStorage.setItem(LS_KEY, JSON.stringify(next));
                      return next;
                    });
                    api.request(`/dialogs/${encodeURIComponent(cid)}`, { method: 'PATCH', body: JSON.stringify({ partner: v }) }).catch(() => { /* 后端持久化失败不阻塞本地切换 */ });
                  }
                }} disabled={streaming}
                  title="智能体：⚙ 自动分配 = 由主智能体·青鸾按消息意图自动调配；也可手动指定伙伴"
                  className="px-2 py-1.5 rounded-lg text-xs outline-none cursor-pointer"
                  style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }}>
                  <option value="auto">⚙ 自动分配（青鸾·主智能体）</option>
                  {partnerList.filter((p) => p.name !== '青鸾').map((p) => (
                    <option key={p.name} value={p.name}>{p.name} · {p.role}</option>
                  ))}
                </select>
                <span className="text-[11px] font-semibold whitespace-nowrap" style={{ color: selPartner === 'auto' ? '#059669' : 'var(--primary)' }}>
                  {selPartner === 'auto' ? '主智能体调配' : partnerList.find((p) => p.name === selPartner)?.role || '指定伙伴'}
                </span>
              </div>
              <div className="relative">
                <button onClick={() => setShowAbilities(!showAbilities)} disabled={streaming}
                  className="px-2.5 py-1.5 rounded-lg text-xs font-semibold cursor-pointer flex items-center gap-1.5"
                  style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--primary)' }}>
                  <Sparkles size={12} /> 能力 {abilities.length > 0 ? `(${abilities.length})` : ''}
                </button>
                {showAbilities && (
                  <div className="absolute bottom-full left-0 mb-1 z-30 rounded-xl p-3 w-80 shadow-xl border" style={{ backgroundColor: 'var(--card)', borderColor: 'var(--border)' }}>
                    <p className="m-0 mb-1.5 text-[11px]" style={{ color: 'var(--muted-foreground)' }}>对话将自动调用启用的能力（技能 / 插件 / MCP）；外部副作用动作仍需逐次确认</p>
                    {(['技能', 'MCP', '插件'] as const).map((g) => (
                      <div key={g} className="mb-1.5">
                        <p className="m-0 mb-1 text-[10px] font-bold uppercase" style={{ color: 'var(--muted-foreground)' }}>{g}</p>
                        <div className="flex flex-wrap gap-1.5">
                          {[...ABILITIES, ...installedAbilities].filter((a) => a.group === g).map((a) => {
                            const on = abilities.includes(a.id);
                            return (
                              <button key={a.id} onClick={() => setAbilities((prev) => on ? prev.filter((x) => x !== a.id) : [...prev, a.id])}
                                className="px-2 py-1 rounded-full text-[11px] cursor-pointer"
                                style={{ border: on ? '1px solid var(--primary)' : '1px solid var(--border)', backgroundColor: on ? 'color-mix(in srgb, var(--primary) 12%, transparent)' : 'var(--input)', color: on ? 'var(--primary)' : 'var(--foreground)' }}>
                                {a.label}{on ? ' ✓' : ''}
                              </button>
                            );
                          })}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
              <button onClick={() => { setSchedOpen(!schedOpen); if (!schedOpen) loadSchedules(); }} disabled={streaming}
                title="定时任务：对话内创建 / 暂停恢复 / 立即执行 / 删除（也可直接在对话里自然语言创建）"
                className="px-2.5 py-1.5 rounded-lg text-xs font-semibold cursor-pointer flex items-center gap-1.5"
                style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: '#b45309' }}>
                <Clock size={12} /> 定时任务
              </button>
              <select value={selModel} onChange={(e) => setSelModel(e.target.value)} disabled={streaming}
                title="模型切换：自动调度或指定模型"
                className="px-2 py-1.5 rounded-lg text-xs outline-none cursor-pointer"
                style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }}>
                <option value="自动调度">⚙ 自动调度</option>
                {modelList.map((m) => (
                  <option key={m} value={m}>{m}</option>
                ))}
              </select>
              {current && lastReply && (
                <button onClick={writeChapter}
                  className="px-2.5 py-1.5 rounded-lg text-xs font-semibold cursor-pointer flex items-center gap-1.5"
                  style={{ border: '1px solid #059669', backgroundColor: 'color-mix(in srgb, #059669 10%, transparent)', color: '#065f46' }}>
                  写入章节
                </button>
              )}
            </div>

            {/* 输入框 + 发送 */}
            <div className="flex items-end gap-2">
              <div className="flex-1 rounded-2xl px-4 py-2.5" style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)' }}>
                <input value={input} onChange={handleInputChange} onKeyDown={(e) => e.key === 'Enter' && !streaming && send()}
                  placeholder={streaming ? '正在思考…（点击右侧按钮停止）' : `向 ${selPartner === 'auto' ? '青鸾（自动分配）' : selPartner} 发消息或创建任务…`}
                  className="w-full bg-transparent outline-none text-sm"
                  style={{ color: 'var(--foreground)', caretColor: 'var(--primary)' }} />
                {/* 输入区功能栏（参考豆包工作：更多 / 本地电脑 / 平台 / 按需确认 / ⋯ / 自动调度） */}
                <div className="flex items-center gap-1.5 mt-1.5 flex-wrap">
                  <div className="relative">
                    <button onClick={() => setPlusMenu(!plusMenu)} title="更多操作"
                      className="px-1.5 py-1 rounded-md cursor-pointer border-none bg-transparent text-[13px] font-bold flex items-center gap-1"
                      style={{ color: 'var(--muted-foreground)' }}>
                      <Plus size={13} /> 更多
                    </button>
                    {plusMenu && (
                      <div className="absolute bottom-7 left-0 z-40 rounded-lg p-1 w-44 shadow-xl border grid gap-0.5" style={{ backgroundColor: 'var(--card)', borderColor: 'var(--border)' }}>
                        <button onClick={() => { setPlusMenu(false); if (current) openVersions(current); }} style={menuItem}>版本历史</button>
                        <button onClick={() => { setPlusMenu(false); setShowAbilities(!showAbilities); }} style={menuItem}>能力面板（技能 / 插件 / MCP）</button>
                      </div>
                    )}
                  </div>
                  <input ref={fileRef} type="file" accept=".md,.txt,.docx" style={{ display: 'none' }} onChange={onFilePick} />
                  <button onClick={() => fileRef.current?.click()} title="添加本地资料作为上下文"
                    className="px-1.5 py-1 rounded-md cursor-pointer border-none bg-transparent text-xs flex items-center gap-1"
                    style={{ color: 'var(--muted-foreground)' }}>
                    <HardDrive size={12} /> 本地电脑
                  </button>
                  <button onClick={() => setCtxScope(ctxScope === 'project' ? 'all' : 'project')} title="上下文来源：OpenNovel 平台知识"
                    className="px-1.5 py-1 rounded-md cursor-pointer text-xs flex items-center gap-1"
                    style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--primary)' }}>
                    平台 · {ctxScope === 'project' ? '当前项目' : '全平台'}
                  </button>
                  <button onClick={cyclePolicy} title="对话自动调用档位：A 完全自动 / B 敏感才确认（默认）/ C 全部确认"
                    className="px-1.5 py-1 rounded-md cursor-pointer text-xs flex items-center gap-1"
                    style={{ border: '1px solid var(--border)', backgroundColor: policyLevel === 'balanced' ? 'color-mix(in srgb, var(--primary) 8%, transparent)' : policyLevel === 'confirm' ? '#fef3c7' : '#ecfdf5', color: policyLevel === 'balanced' ? 'var(--primary)' : policyLevel === 'confirm' ? '#92400e' : '#065f46' }}>
                    <ShieldCheck size={12} /> {policyLevel === 'auto' ? 'A 完全自动' : policyLevel === 'balanced' ? 'B 敏感确认' : 'C 全部确认'}
                  </button>
                  <div className="relative">
                    <button onClick={() => setMoreMenu(!moreMenu)} title="更多选项"
                      className="px-1.5 py-1 rounded-md cursor-pointer border-none bg-transparent"
                      style={{ color: 'var(--muted-foreground)' }}>
                      <Ellipsis size={13} />
                    </button>
                    {moreMenu && (
                      <div className="absolute bottom-7 left-0 z-40 rounded-lg p-1 w-52 shadow-xl border grid gap-0.5" style={{ backgroundColor: 'var(--card)', borderColor: 'var(--border)' }}>
                        <button onClick={() => { setMoreMenu(false); cyclePolicy(); }} style={menuItem}>自动调用档位：{policyLevel === 'auto' ? 'A 完全自动' : policyLevel === 'balanced' ? 'B 敏感确认' : 'C 全部确认'}</button>
                        <button onClick={() => { setMoreMenu(false); setSelModel(selModel === '自动调度' ? (modelList[0] || '自动调度') : '自动调度'); }} style={menuItem}>模型调度：{selModel}</button>
                      </div>
                    )}
                  </div>
                  <button onClick={() => setSelModel(selModel === '自动调度' ? (modelList[0] || '自动调度') : '自动调度')} title="模型调度：点击切换自动调度 / 指定模型"
                    className="px-1.5 py-1 rounded-md cursor-pointer border-none bg-transparent text-xs flex items-center gap-1 ml-auto"
                    style={{ color: 'var(--muted-foreground)' }}>
                    <Cpu size={12} /> 自动 · {selModel}
                  </button>
                </div>
              </div>
              <button onClick={streaming ? () => stop() : send} disabled={!streaming && !input.trim()} title={streaming ? '停止生成' : '发送'}
                className="w-11 h-11 rounded-full border-none flex items-center justify-center shrink-0"
                style={{ backgroundColor: streaming ? '#dc2626' : 'var(--primary)', color: '#fff', cursor: (!streaming && !input.trim()) ? 'not-allowed' : 'pointer', opacity: (!streaming && !input.trim()) ? 0.6 : 1 }}>
                {streaming ? <Square size={16} /> : <Send size={17} />}
              </button>
            </div>
            {attach && (
              <div className="mt-2 inline-flex items-center gap-2 text-[11px] px-2.5 py-1 rounded-full"
                style={{ backgroundColor: 'color-mix(in srgb, var(--primary) 8%, transparent)', border: '1px solid color-mix(in srgb, var(--primary) 30%, transparent)', color: 'var(--primary)' }}>
                <Paperclip size={11} /> 已附加本地资料：{attach.name}（{attach.text.length} 字，随下一条消息注入）
                <button onClick={() => setAttach(null)} title="移除资料" className="border-none bg-transparent cursor-pointer p-0" style={{ color: 'var(--primary)' }}>✕</button>
              </div>
            )}
          </div>
        </main>
      </div>

      {/* ── 版本历史 · 弹窗 ── */}
      {showVersions && (
        <div className="fixed inset-0 z-50 flex items-center justify-center" style={{ backgroundColor: 'rgba(15,23,42,.45)' }}
          onClick={() => setShowVersions(false)}>
          <div className="rounded-2xl max-w-2xl w-[94%] max-h-[82vh] overflow-auto p-5 shadow-2xl" style={{ backgroundColor: 'var(--card)' }}
            onClick={(e) => e.stopPropagation()}>
            <div className="flex justify-between items-center mb-3">
              <h3 className="m-0 text-base flex items-center gap-2">
                <History size={16} style={{ color: 'var(--primary)' }} /> 版本历史 · 卷{parseChapterRef(verDialog?.chapter_ref)?.vol} 第{parseChapterRef(verDialog?.chapter_ref)?.ch}章 · {verDialog?.title || verDialog?.id}
              </h3>
              <button onClick={() => setShowVersions(false)} className="border-none rounded-lg px-2.5 py-1.5 cursor-pointer flex items-center gap-1 text-xs" style={{ backgroundColor: 'var(--muted)', color: 'var(--foreground)' }}>
                <X size={13} /> 关闭
              </button>
            </div>
            {vMsg && <p className="text-xs rounded-lg p-2 mb-2" style={{ color: '#065f46', backgroundColor: 'color-mix(in srgb, #059669 10%, transparent)' }}>{vMsg}</p>}
            {vLoading ? (
              <p className="text-xs" style={{ color: 'var(--muted-foreground)' }}>加载中…</p>
            ) : versions.length === 0 ? (
              <p className="text-xs" style={{ color: 'var(--muted-foreground)' }}>暂无版本记录——每次「写入章节」或「恢复」都会自动生成一份版本备份。</p>
            ) : (
              versions.map((v: any) => (
                <div key={v.version_id} className="rounded-xl p-2.5 mb-2 flex justify-between items-center gap-2.5"
                  style={{ border: '1px solid var(--border)', backgroundColor: 'var(--background)' }}>
                  <div className="min-w-0">
                    <strong className="text-xs font-mono">{v.version_id}</strong>
                    {v.title && <span className="ml-2 text-xs" style={{ color: 'var(--foreground)' }}>{v.title}</span>}
                    <div className="text-[11px] mt-0.5" style={{ color: 'var(--muted-foreground)' }}>
                      {typeof v.word_count === 'number' ? `${v.word_count} 字` : ''}
                      {v.updated_at ? ` · ${new Date(v.updated_at).toLocaleString('zh-CN')}` : ''}
                      {String(v.version_id).includes('_backup') ? ' · 恢复前自动备份' : ''}
                    </div>
                  </div>
                  <div className="flex gap-1.5 shrink-0">
                    <button onClick={() => viewVersion(v.version_id)} className="px-2.5 py-1.5 rounded-lg text-xs cursor-pointer" style={{ border: '1px solid var(--border)', backgroundColor: 'var(--card)', color: 'var(--foreground)' }}>查看</button>
                    <button onClick={() => restoreVer(v.version_id)} className="px-2.5 py-1.5 rounded-lg text-xs font-semibold cursor-pointer" style={{ border: '1px solid #fca5a5', backgroundColor: 'var(--card)', color: '#dc2626' }}>恢复</button>
                  </div>
                </div>
              ))
            )}
            {viewContent && (
              <div className="mt-3 rounded-xl p-3 max-h-72 overflow-auto" style={{ backgroundColor: 'var(--background)', border: '1px solid var(--border)' }}>
                <p className="m-0 mb-1.5 text-xs font-semibold" style={{ color: 'var(--muted-foreground)' }}>版本内容预览（前 2000 字）</p>
                <pre className="text-xs leading-relaxed m-0 whitespace-pre-wrap" style={{ fontFamily: 'inherit', color: 'var(--foreground)' }}>{viewContent.slice(0, 2000)}</pre>
              </div>
            )}
          </div>
        </div>
      )}

      {/* P0：对话内定时任务管理弹窗（创建 / 暂停恢复 / 立即执行 / 删除；也可对话自然语言管理） */}
      {schedOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4" style={{ backgroundColor: 'rgba(0,0,0,.4)' }}
          onClick={(e) => { if (e.target === e.currentTarget) setSchedOpen(false); }}>
          <div className="rounded-2xl p-5 w-[520px] max-w-full max-h-[80vh] overflow-auto shadow-2xl"
            style={{ backgroundColor: 'var(--card)', border: '1px solid var(--border)' }}>
            <div className="flex items-center justify-between mb-3">
              <p className="m-0 text-sm font-semibold flex items-center gap-2" style={{ color: 'var(--foreground)' }}>
                <Clock size={14} style={{ color: '#b45309' }} /> 定时任务
              </p>
              <button onClick={() => setSchedOpen(false)} className="border-none bg-transparent cursor-pointer text-xs"
                style={{ color: 'var(--muted-foreground)' }}>关闭 ✕</button>
            </div>
            <p className="m-0 mb-3 text-[11.5px]" style={{ color: 'var(--muted-foreground)' }}>
              也可以直接在对话里自然语言创建 / 管理：如「每天早上 9 点检查违禁词」「停掉 xx 定时任务」
            </p>
            {/* 创建表单 */}
            <div className="rounded-xl p-3 mb-3 grid gap-2" style={{ border: '1px dashed var(--border)', backgroundColor: 'var(--background)' }}>
              <p className="m-0 text-xs font-semibold" style={{ color: 'var(--foreground)' }}>新建定时任务</p>
              <input value={schedForm.title} onChange={(e) => setSchedForm((f) => ({ ...f, title: e.target.value }))}
                placeholder="任务名称（如：每日检查违禁词）" className="px-2.5 py-1.5 rounded-lg text-xs outline-none"
                style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }} />
              <div className="flex gap-2 flex-wrap">
                <select value={schedForm.freq} onChange={(e) => setSchedForm((f) => ({ ...f, freq: e.target.value }))}
                  className="px-2 py-1.5 rounded-lg text-xs outline-none" style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }}>
                  <option value="每日">每日</option><option value="每周">每周</option><option value="仅执行一次">仅执行一次</option><option value="自定义周期">自定义周期</option>
                </select>
                <select value={schedForm.action} onChange={(e) => setSchedForm((f) => ({ ...f, action: e.target.value }))}
                  className="px-2 py-1.5 rounded-lg text-xs outline-none" style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }}>
                  <option value="执行任务">执行任务</option><option value="发布检查">发布检查</option><option value="生成灵感">生成灵感</option>
                </select>
                <select value={schedForm.phase} onChange={(e) => setSchedForm((f) => ({ ...f, phase: e.target.value }))}
                  className="px-2 py-1.5 rounded-lg text-xs outline-none" style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }}>
                  <option value="章节">章节</option><option value="大纲">大纲</option><option value="设定">设定</option><option value="人物">人物</option><option value="审校">审校</option>
                </select>
                <button onClick={createSched} disabled={schedBusy}
                  className="px-3 py-1.5 rounded-lg text-xs font-semibold border-none cursor-pointer text-white disabled:opacity-60"
                  style={{ backgroundColor: '#b45309' }}>{schedBusy ? '处理中…' : '创建'}</button>
              </div>
            </div>
            {schedMsg && <p className="m-0 mb-2 text-[11.5px]" style={{ color: '#0f766e' }}>{schedMsg}</p>}
            {/* 列表 */}
            {schedList.length === 0 ? (
              <p className="m-0 text-xs" style={{ color: 'var(--muted-foreground)' }}>暂无定时任务</p>
            ) : (
              <div className="grid gap-1.5">
                {schedList.map((s: any) => (
                  <div key={s.id} className="rounded-xl p-2.5 flex items-center gap-2"
                    style={{ border: '1px solid var(--border)', backgroundColor: 'var(--background)' }}>
                    <div className="min-w-0 flex-1">
                      <p className="m-0 text-xs font-medium truncate" style={{ color: 'var(--foreground)' }}>{s.title}</p>
                      <p className="m-0 text-[10.5px] truncate" style={{ color: 'var(--muted-foreground)' }}>
                        {s.freq} · {s.action} · {s.phase} · {s.enabled ? '运行中' : '已暂停'}
                        {s.next_run ? ` · 下次 ${new Date(s.next_run).toLocaleString('zh-CN')}` : ''}
                      </p>
                    </div>
                    <div className="flex gap-1 shrink-0">
                      <button onClick={() => toggleSched(s)} disabled={schedBusy}
                        className="px-2 py-1 rounded-md text-[11px] cursor-pointer"
                        style={{ border: '1px solid var(--border)', backgroundColor: 'var(--card)', color: s.enabled ? '#b45309' : '#059669' }}>
                        {s.enabled ? '暂停' : '恢复'}
                      </button>
                      <button onClick={() => runSched(s)} disabled={schedBusy} title="立即执行"
                        className="px-2 py-1 rounded-md text-[11px] cursor-pointer"
                        style={{ border: '1px solid var(--border)', backgroundColor: 'var(--card)', color: 'var(--foreground)' }}>执行</button>
                      <button onClick={() => delSched(s)} disabled={schedBusy}
                        className="px-2 py-1 rounded-md text-[11px] cursor-pointer"
                        style={{ border: '1px solid #fca5a5', backgroundColor: 'var(--card)', color: '#dc2626' }}>删除</button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* P2 修复：项目创建弹窗（侧栏「新建项目」→ 创建项目并自动进入创作会话） */}
      {projOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4" style={{ backgroundColor: 'rgba(0,0,0,.4)' }}
          onClick={(e) => { if (e.target === e.currentTarget) setProjOpen(false); }}>
          <div className="rounded-2xl p-5 w-[520px] max-w-full max-h-[80vh] overflow-auto shadow-2xl"
            style={{ backgroundColor: 'var(--card)', border: '1px solid var(--border)' }}>
            <div className="flex items-center justify-between mb-3">
              <p className="m-0 text-sm font-semibold flex items-center gap-2" style={{ color: 'var(--foreground)' }}>
                <BookOpen size={14} style={{ color: 'var(--primary)' }} /> 新建项目
              </p>
              <button onClick={() => setProjOpen(false)} className="border-none bg-transparent cursor-pointer text-xs"
                style={{ color: 'var(--muted-foreground)' }}>关闭 ✕</button>
            </div>
            <p className="m-0 mb-3 text-[11.5px]" style={{ color: 'var(--muted-foreground)' }}>
              创建书籍项目后自动生成世界观 / 角色档案，章节写入项目库并可绑定章节引用。也可直接在对话里说「写《书名》第一章」自动创建。
            </p>
            <div className="rounded-xl p-3 grid gap-2" style={{ border: '1px dashed var(--border)', backgroundColor: 'var(--background)' }}>
              <input value={projForm.name} onChange={(e) => setProjForm((f) => ({ ...f, name: e.target.value }))}
                placeholder="书名（必填，如：万古丹帝）" className="px-2.5 py-1.5 rounded-lg text-xs outline-none"
                style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }} />
              <div className="flex gap-2 flex-wrap">
                <select value={projForm.genre} onChange={(e) => setProjForm((f) => ({ ...f, genre: e.target.value }))}
                  className="px-2 py-1.5 rounded-lg text-xs outline-none" style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }}>
                  <option value="玄幻">玄幻</option><option value="都市">都市</option><option value="仙侠">仙侠</option><option value="科幻">科幻</option><option value="历史">历史</option><option value="悬疑">悬疑</option><option value="游戏">游戏</option><option value="言情">言情</option>
                </select>
                <input value={projForm.style} onChange={(e) => setProjForm((f) => ({ ...f, style: e.target.value }))}
                  placeholder="风格（如：热血爽文）" className="px-2.5 py-1.5 rounded-lg text-xs outline-none flex-1 min-w-[120px]"
                  style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }} />
              </div>
              <div className="flex gap-2 flex-wrap">
                <input value={projForm.protagonist} onChange={(e) => setProjForm((f) => ({ ...f, protagonist: e.target.value }))}
                  placeholder="主角名（可选）" className="px-2.5 py-1.5 rounded-lg text-xs outline-none flex-1 min-w-[100px]"
                  style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }} />
                <input value={projForm.heroine} onChange={(e) => setProjForm((f) => ({ ...f, heroine: e.target.value }))}
                  placeholder="女主名（可选）" className="px-2.5 py-1.5 rounded-lg text-xs outline-none flex-1 min-w-[100px]"
                  style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }} />
              </div>
              <div className="flex gap-2 flex-wrap items-center">
                <label className="text-[11px]" style={{ color: 'var(--muted-foreground)' }}>目标字数</label>
                <select value={projForm.target_words} onChange={(e) => setProjForm((f) => ({ ...f, target_words: Number(e.target.value) }))}
                  className="px-2 py-1.5 rounded-lg text-xs outline-none" style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }}>
                  <option value={200000}>20 万字</option><option value={500000}>50 万字</option><option value={1000000}>100 万字</option><option value={3000000}>300 万字</option>
                </select>
              </div>
              <button onClick={createProject} disabled={projBusy}
                className="px-3 py-2 rounded-lg text-xs font-semibold border-none cursor-pointer text-white disabled:opacity-60"
                style={{ backgroundColor: 'var(--primary)' }}>{projBusy ? '创建中…' : '创建项目并进入创作会话'}</button>
            </div>
            {projMsg && <p className="m-0 mt-2 text-[11.5px]" style={{ color: '#0f766e' }}>{projMsg}</p>}
          </div>
        </div>
      )}
    </div>
  );
}

// ── 会话列表项（豆包式紧凑行） ──
function SessionItem({ d, active, onClick, onRemove, onVersions, partnerTone }: {
  d: Dialog; active: boolean; onClick: () => void;
  onRemove: (id: string) => void; onVersions: (d: Dialog) => void; partnerTone: string;
}) {
  const [hover, setHover] = useState(false);
  const [menu, setMenu] = useState(false);
  return (
    <div
      onClick={onClick}
      onMouseEnter={() => setHover(true)}
      onMouseLeave={() => { setHover(false); setMenu(false); }}
      className="relative flex items-center gap-2 px-3 py-2.5 rounded-lg cursor-pointer transition-colors"
      style={{ backgroundColor: active ? 'color-mix(in srgb, var(--primary) 12%, transparent)' : 'transparent' }}
    >
      <span className="w-6 h-6 rounded-md flex items-center justify-center text-[11px] font-bold shrink-0" style={{ backgroundColor: partnerTone, color: '#fff' }}>
        {(d.partner || '青')[0]}
      </span>
      <div className="min-w-0 flex-1">
        <p className="m-0 text-[12.5px] font-medium truncate" style={{ color: active ? 'var(--primary)' : 'var(--foreground)' }}>
          {d.title || '新对话'}
        </p>
        <p className="m-0 text-[10.5px] truncate" style={{ color: 'var(--muted-foreground)' }}>
          {d.chapter_ref ? d.chapter_ref : (d.project_id && d.project_id !== 'standalone' ? `项目 ${d.project_id}` : '独立对话')} · {relTime(d.updated_at)}
        </p>
      </div>
      {(hover || menu) && (
        <div className="relative shrink-0">
          <button onClick={(e) => { e.stopPropagation(); setMenu((v) => !v); }}
            className="border-none bg-transparent rounded-md p-1 cursor-pointer"
            style={{ color: 'var(--muted-foreground)' }}>
            <MoreHorizontal size={14} />
          </button>
          {menu && (
            <div className="absolute right-0 top-6 z-40 rounded-lg p-1 w-40 shadow-xl border grid gap-0.5"
              style={{ backgroundColor: 'var(--card)', borderColor: 'var(--border)' }}>
              <button onClick={(e) => { e.stopPropagation(); onVersions(d); setMenu(false); }}
                className="w-full flex items-center gap-2 px-2.5 py-1.5 rounded-md text-xs cursor-pointer hover:bg-[var(--muted)]"
                style={{ color: 'var(--foreground)', textAlign: 'left', background: 'transparent', border: 'none' }}>
                <History size={12} /> 版本历史
              </button>
              <button onClick={(e) => { e.stopPropagation(); if (confirm(`确认移除会话「${d.title || d.id}」的记录？仅移除本地会话列表，不影响章节内容。`)) onRemove(d.id); setMenu(false); }}
                className="w-full flex items-center gap-2 px-2.5 py-1.5 rounded-md text-xs cursor-pointer hover:bg-[var(--muted)]"
                style={{ color: '#dc2626', textAlign: 'left', background: 'transparent', border: 'none' }}>
                <Trash2 size={12} /> 移除记录
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
