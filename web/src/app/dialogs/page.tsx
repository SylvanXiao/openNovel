'use client';

import { useEffect, useState, useRef, type ReactElement } from 'react';
import { api } from '@/lib/api';
import Link from 'next/link';
import { MessageSquare, Plus, Square, RotateCcw, Sparkles, Trash2, Send, FileDown, History, X, HardDrive, Library, ShieldCheck, Ellipsis, Cpu, Paperclip, Clock, Copy, Check, Sparkle } from 'lucide-react';
// v1.63：全量迁移 Vercel AI SDK v5 useChat（交互层）；编排层在服务端 /api/chat 桥接 Python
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

export default function DialogsPage() {
  // 支持 ?project= 参数（平台侧栏「新对话」全局入口选项目后跳转）；?dialog= 用于创建后自动选中进入聊天
  const [projectId, setProjectId] = useState('34c603d4');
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

  const [showNew, setShowNew] = useState(false);
  const [form, setForm] = useState({ chapter_ref: '', title: '', partner: '' });

  const [intent, setIntent] = useState<any>(null);
  const [intentResult, setIntentResult] = useState<any>(null);
  const [intentBusy, setIntentBusy] = useState(false);
  // v1.64：复制反馈（AI 消息全文复制后短暂显示 ✓）
  const [copiedId, setCopiedId] = useState<number | null>(null);
  const copyMsg = (i: number, t: string) => {
    copyRaw(t);
    setCopiedId(i);
    setTimeout(() => setCopiedId((c) => (c === i ? null : c)), 1600);
  };
  // v1.64：建议问题（空会话时快捷提问，直接发起一轮对话；参考豆包：新建对话页居中欢迎语 + 快捷入口）
  const WELCOME_QUICK = ['写一章 2000 字左右的正文（接续当前章节）', '帮我设计主角人设与金手指', '查一下设定库里的人物关系', '生成下一章的大纲与冲突点', '检查上一章有没有敏感词和违禁内容', '卡文了，给我点剧情灵感', '帮我生成几个玄幻小说书名', '润色并优化上一条生成内容'];
  const quickAsk = async (sg: string) => {
    if (streaming) return;
    setIntent(null); setIntentResult(null); setError(null);
    let cur = current;
    if (!cur) {
      // 新建对话页：未选中对话时快捷提问 → 自动创建对话（默认主智能体·青鸾自动分配）
      try {
        const d = await api.openDialog({ project_id: projectId || undefined, title: sg.slice(0, 18) });
        persist([d, ...known.filter((k) => k.id !== d.id)]);
        setCurrent(d); setSelPartner('auto'); setMessages([]);
        cur = d;
      } catch (e: any) { setError(e.message || '创建对话失败'); return; }
    }
    if (!cur) return; // TS 收窄：创建失败已提前返回
    api.recognizeIntent({ user_input: sg, project_id: cur.project_id }).then((r: any) => setIntent(r)).catch(() => { /* 识别失败不阻塞对话 */ });
    append({ role: 'user', content: sg }, { body: buildBody(sg, cur) });
  };

  // v1.63：全量迁移 Vercel AI SDK v5 useChat（交互层：发送↔停止 / 重新生成 / 流式 / Markdown）
  // 编排层保留在服务端 /api/chat（桥接 Python chapter-chat/stream：上下文注入 → 伙伴 → 技能 → 模型调度）
  const { messages, input, handleInputChange, handleSubmit, append, setMessages, stop, isLoading, error: chatError } = useChat({
    api: '/api/chat',
    streamProtocol: 'text',
  });
  const streaming = isLoading;
  const [plusMenu, setPlusMenu] = useState(false);
  const [moreMenu, setMoreMenu] = useState(false);
  const [ctxScope, setCtxScope] = useState<'project' | 'all'>('project');
  const [policyLevel, setPolicyLevel] = useState<'auto' | 'balanced' | 'confirm'>('balanced');
  const [pendingConfirm, setPendingConfirm] = useState<any>(null);
  const fileRef = useRef<HTMLInputElement | null>(null);
  // v1.42.5：本地电脑资料作为独立 context 注入（不再拼进消息文本）
  const [attach, setAttach] = useState<{ name: string; text: string } | null>(null);
  // v1.42.5：定时任务执行结果推送到对话流
  const [feed, setFeed] = useState<Array<Record<string, any>>>([]);
  const [selFeed, setSelFeed] = useState<Record<string, any> | null>(null);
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
  // lastReply 派生自消息流（最后一条 AI 正文，排除「注入设定」行）
  const lastReply = [...messages].reverse().find((m) => m.role === 'assistant' && !m.content.startsWith('📎'))?.content || '';
  const msgEndRef = useRef<HTMLDivElement | null>(null);

  // 对话框内可操作：伙伴 / 能力（技能·插件·MCP）/ 模型（参考 AI 编码工具与豆包工作）
  // v1.56：伙伴来自平台级伙伴库（/partners，含本地新增伙伴），运行时注入人设；色盘固定映射 + 兜底循环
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
  // 能力面板默认启用项（场景 A：对话页 · 章节会话 · 创作编排组）
  // 创作编排组：写作/规划/管理/只读检索类能力默认开启；发布类（外部副作用）默认关闭，按需开启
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
  // 智能体显示适配：自动分配 → 主智能体·青鸾（名称 / 头像字符 / 主题色统一）
  const partnerDisplay = selPartner === 'auto' ? '青鸾·自动分配' : selPartner;
  const partnerGlyph = selPartner === 'auto' ? '青' : selPartner[0];
  const partnerTone = partnerColor(selPartner === 'auto' ? '青鸾' : selPartner);
  const [abilities, setAbilities] = useState<string[]>(ABILITIES.filter((a) => a.on).map((a) => a.id));
  const [showAbilities, setShowAbilities] = useState(false);

  // v1.42.9：能力市场安装并启用的能力动态并入对话面板（与内置场景组一起展示、可开关、随消息注入）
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
      .catch(() => { /* 已安装能力加载失败不阻塞（仅显示内置场景组） */ });
  }, []);

  // v1.56：伙伴下拉动态化——从平台级伙伴库加载（含本地新增伙伴），运行时注入该伙伴人设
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
      .catch(() => { /* 伙伴库加载失败不阻塞（保留默认 7 位） */ });
  }, []);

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
    // v1.65：从后端拉取全部对话历史（跨设备），与本地 localStorage 合并去重
    try { setKnown(JSON.parse(localStorage.getItem(LS_KEY) || '[]')); } catch { /* ignore */ }
    api
      .request('/dialogs')
      .then((r: any) => {
        const remote: Dialog[] = (r?.dialogs || []).map((d: any) => ({
          id: d.id, project_id: d.project_id, title: d.title,
          partner: d.partner, chapter_ref: d.chapter_ref,
          last_short: d.last_short, model: d.model, updated_at: d.updated_at,
        }));        if (remote.length) {
          setKnown((prev) => {
            const seen = new Set(remote.map((x) => x.id));
            const merged = [...remote, ...(prev || []).filter((x) => !seen.has(x.id))];
            localStorage.setItem(LS_KEY, JSON.stringify(merged));
            return merged;
          });
        }
      })
      .catch(() => { /* 后端对话历史拉取失败不阻塞（保留本地） */ });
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

  const create = async () => {
    try {
      const d = await api.openDialog({
        project_id: projectId,
        chapter_ref: form.chapter_ref || undefined,
        title: form.title || undefined,
      });
      persist([d, ...known.filter((k) => k.id !== d.id)]);
      setCurrent(d);
      // 新建对话：不绑定具体智能体，默认「自动分配」（由主智能体·青鸾按消息意图调配）
      setSelPartner('auto');
      setMessages([]);
      setShowNew(false);
      setForm({ chapter_ref: '', title: '', partner: '' });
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

  const removeLocal = (id: string) => {
    persist(known.filter((k) => k.id !== id));
    if (current?.id === id) { setCurrent(null); setMessages([]); }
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
      setPendingDialogId(null);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [known, pendingDialogId]);

  // 组装桥接请求体（参数与旧 SSE 编排一致：章节 / 伙伴 / 能力 / 本地资料 / 知识范围 / 模型）
  const buildBody = (msg: string, cur?: Dialog | null) => {
    const c = cur || current;
    const ref = parseChapterRef(c?.chapter_ref);
    return {
      project_id: c?.project_id,
      chapter_id: ref ? `${ref.vol}-${ref.ch}` : c?.id,
      model: selModel === '自动调度' ? undefined : selModel,
      partner: selPartner,
      abilities,
      context: attach?.text || undefined,   // v1.42.5：本地资料独立 context 注入
      scope: ctxScope,                       // v1.42.5：知识范围（当前项目 / 全平台）
      token: getAuthToken() || '',
    };
  };

  // v1.63：发送 → useChat（AI SDK v5）。意图识别仍在对话中并行进行
  // 新建对话页：未选中对话时也能直接发送——首条消息自动创建对话（默认主智能体·青鸾自动分配）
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
    if (!cur) return; // TS 收窄：创建失败已提前返回

    if (cur.project_id) {
      api.recognizeIntent({ user_input: msg, project_id: cur.project_id }).then((r: any) => {
        setIntent(r);
      }).catch(() => { /* 识别失败不阻塞对话 */ });
    }

    handleSubmit(undefined as any, { body: buildBody(msg, cur) });
  };

  // v1.63：重新生成 → 截断消息流后 append（按当前伙伴 / 模型重跑目标用户消息，其后消息移除）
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

  // v1.63：useChat 请求错误 → 并入现有 error 条
  useEffect(() => {
    if (chatError) setError((chatError as any)?.message || '对话请求失败');
  }, [chatError]);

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

  const [verDialog, setVerDialog] = useState<Dialog | null>(null);

  const openVersions = async (d: Dialog) => {
    const ref = parseChapterRef(d.chapter_ref);
    if (!ref) { setError('该会话未绑定章节引用（请新建会话时填 卷N-第N章）'); return; }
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
      // v1.62：后端按用户档位返回需确认预览 → 挂起确认卡片（同意后带 confirmed 重调）
      if (r?.requires_confirmation && !withConfirm) {
        setPendingConfirm(r);
        return;
      }
      setPendingConfirm(null);
      setIntentResult(r);
      setError(null);
      // v1.47：意图执行结果并入对话流——只读动作自动执行后在对话中直接可见（参考 AI 编码工具）
      if (r?.success) {
        const modeTag = r.policy === 'auto' ? '（已自动执行）' : r.policy === 'confirm' ? '（已确认执行）' : '';
        setMessages((m) => [...m, { role: 'assistant', content: `✅ 意图「${intent.intent}」${modeTag}\n${r.result_text || '执行完成'}` }] as any);
      } else {
        setMessages((m) => [...m, { role: 'assistant', content: `⚠️ 意图「${intent.intent}」未完成：${r.result_text || '请查看上方详情或重试'}` }] as any);
      }
    } catch (e: any) {
      setError('意图执行失败：' + (e.message || e));
      setIntentResult(null);
    } finally {
      setIntentBusy(false);
    }
  };

  // v1.62：确认卡片「同意执行」→ 带 confirmed 二次调用（后端放行）
  const approvePending = async () => {
    if (!pendingConfirm) return;
    setPendingConfirm(null);
    await confirmExecute(true);
  };

  // v1.62：对话自动调用三档——加载用户档位（默认 B）；切换时持久化到后端 + localStorage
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

  // v1.42.5：A 档（完全自动）下只读动作自动执行；B / C 档由后端按档位决定确认与否
  useEffect(() => {
    if (intent && policyLevel === 'auto' && !intent.need_frontend_action && !intentBusy && !intentResult) {
      confirmExecute();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [intent, policyLevel]);

  // v1.42.5：定时任务执行结果推送到对话流（左侧「定时任务产出」区块）
  const loadFeed = async () => {
    try {
      const items = await api.dialogFeed(projectId);
      setFeed(items || []);
    } catch { /* 拉取失败不阻塞对话 */ }
  };
  useEffect(() => { loadFeed(); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [projectId]);

  return (
    <main style={{ maxWidth: 1100, margin: '0 auto', padding: '32px 20px', fontFamily: 'system-ui, -apple-system, sans-serif' }}>
      <style>{`@keyframes onBlink{0%,100%{opacity:1}50%{opacity:0}}.stream-cursor{animation:onBlink 1s step-end infinite}@keyframes onDot{0%,80%,100%{opacity:.25;transform:scale(.85)}40%{opacity:1;transform:scale(1)}}.stream-dot{animation:onDot 1.2s ease-in-out infinite}.stream-dot:nth-child(2){animation-delay:.2s}.stream-dot:nth-child(3){animation-delay:.4s}`}</style>
      <header style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 20 }}>
        <MessageSquare size={26} color="#6366f1" />
        <div>
          <h1 style={{ fontSize: 22, fontWeight: 700, margin: 0 }}>对话控制 · 章节会话</h1>
          <p style={{ margin: '2px 0 0', color: '#666', fontSize: 13 }}>直接在对话中输入创作指令 → AI 流式回复并自动识别意图 · 伙伴 / 技能 / 插件 / MCP / 模型在对话框内操作</p>
        </div>
        <Link href={`/versions?project=${encodeURIComponent(projectId)}`} style={{ marginLeft: 'auto', fontSize: 13, color: '#6366f1', display: 'flex', alignItems: 'center', gap: 4, marginRight: 12 }}>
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
          <button onClick={create} style={{ padding: '8px 14px', borderRadius: 8, border: 'none', background: '#059669', color: '#fff', cursor: 'pointer', fontWeight: 600, fontSize: 13 }}>创建并开始对话</button>
          <p style={{ gridColumn: '1 / -1', margin: 0, fontSize: 12, color: '#6b7280' }}>
            智能体无需选择：由主智能体「青鸾」根据消息自动分配；也可在聊天输入框上方随时指定伙伴
          </p>
        </div>
      )}

      {error && <p style={{ color: '#dc2626', background: '#fee2e2', padding: 10, borderRadius: 8, fontSize: 13 }}>{error}</p>}
      {loading && <p style={{ color: '#666', fontSize: 13 }}>加载中…</p>}

      <div style={{ display: 'grid', gridTemplateColumns: '320px 1fr', gap: 16, alignItems: 'start' }}>
        <div style={{ display: 'grid', gap: 8 }}>
          {known.map((d) => (
            <div key={d.id} onClick={() => { setCurrent(d); setMessages([]); setSelPartner(d.partner || 'auto'); refreshStatus(d); }}
              style={{ border: current?.id === d.id ? '1px solid #6366f1' : '1px solid #e5e7eb', borderRadius: 10, padding: 10, background: '#fff', cursor: 'pointer' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6 }}>
                <strong style={{ fontSize: 13, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{d.title || d.id}</strong>
                {d.streaming && <span style={{ fontSize: 11, color: '#2563eb', background: '#eff6ff', padding: '1px 6px', borderRadius: 999, flexShrink: 0 }}>流式中</span>}
              </div>
              <p style={{ fontSize: 11, color: '#999', margin: '4px 0 6px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {d.project_id}{d.chapter_ref ? ` · ${d.chapter_ref}` : ''} · {new Date(d.updated_at).toLocaleString('zh-CN')}
              </p>
              <div style={{ display: 'flex', gap: 6 }}>
                <button onClick={(e) => { e.stopPropagation(); openVersions(d); }}
                  title="该会话章节的版本历史与回滚"
                  style={{ padding: '4px 8px', borderRadius: 6, border: '1px solid #e5e7eb', background: '#f9fafb', color: '#4b5563', cursor: 'pointer', fontSize: 11, display: 'flex', alignItems: 'center', gap: 3 }}>
                  <History size={11} /> 版本历史
                </button>
                <button onClick={(e) => { e.stopPropagation(); if (confirm(`确认移除会话「${d.title || d.id}」的记录？仅移除本地会话列表，不影响章节内容。`)) removeLocal(d.id); }}
                  title="移除本地会话记录"
                  style={{ padding: '4px 8px', borderRadius: 6, border: '1px solid #fecaca', background: '#fff', color: '#dc2626', cursor: 'pointer', fontSize: 11, display: 'flex', alignItems: 'center', gap: 3 }}>
                  <Trash2 size={11} /> 移除记录
                </button>
              </div>
            </div>
          ))}
          {known.length === 0 && <p style={{ color: '#999', fontSize: 12 }}>暂无会话记录（新建后自动保存于此浏览器）</p>}

          {/* v1.42.5：定时任务执行结果推送到对话流 */}
          <div style={{ marginTop: 8 }}>
            <p style={{ margin: '0 0 6px', fontSize: 12, fontWeight: 700, color: '#7c3aed', display: 'flex', alignItems: 'center', gap: 4 }}>
              <Clock size={13} /> 定时任务产出
              <button onClick={loadFeed} title="刷新" style={{ border: 'none', background: 'transparent', color: '#9ca3af', cursor: 'pointer', fontSize: 11 }}>刷新</button>
            </p>
            {feed.length === 0 && <p style={{ color: '#bbb', fontSize: 11, margin: 0 }}>暂无（定时任务执行后自动出现在这里）</p>}
            {feed.slice(0, 6).map((f) => (
              <div key={f.id} onClick={() => setSelFeed(selFeed?.id === f.id ? null : f)}
                style={{ border: selFeed?.id === f.id ? '1px solid #7c3aed' : '1px solid #e9d5ff', borderRadius: 10, padding: 8, background: '#faf5ff', cursor: 'pointer', marginBottom: 6 }}>
                <p style={{ margin: 0, fontSize: 12, fontWeight: 600, color: '#4c1d95', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {f.title || '定时任务'} {f.chapter_ref && <span style={{ color: '#92400e', fontSize: 11 }}>· {f.chapter_ref}</span>}
                </p>
                <p style={{ margin: '2px 0 0', fontSize: 11, color: '#9ca3af' }}>
                  {f.action} · {f.phase || '—'} · {new Date(f.at).toLocaleString('zh-CN')}
                </p>
              </div>
            ))}
          </div>
        </div>

        <div style={{ border: '1px solid #e5e7eb', borderRadius: 14, padding: 20, background: '#fff', minHeight: 300 }}>
          {current ? (
            <>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', marginBottom: 14 }}>
                <span style={{ width: 26, height: 26, borderRadius: '50%', display: 'inline-flex', alignItems: 'center', justifyContent: 'center', fontSize: 12, fontWeight: 700, color: '#fff',
                  background: partnerTone }} title={selPartner === 'auto' ? '主智能体·青鸾（自动分配）' : `当前对话伙伴：${selPartner}`}>
                  {partnerGlyph}
                </span>
                <h2 style={{ fontSize: 17, margin: 0 }}>{current.title || current.id}</h2>
                <span style={{ fontSize: 11, background: '#eef2ff', color: '#3730a3', padding: '2px 8px', borderRadius: 999 }}>{current.project_id}</span>
                {current.chapter_ref && <span style={{ fontSize: 11, background: '#fef3c7', color: '#92400e', padding: '2px 8px', borderRadius: 999 }}>{current.chapter_ref}</span>}
                <span style={{ fontSize: 11, color: streaming ? '#2563eb' : '#6b7280' }}>{streaming ? '● 生成中' : '○ 空闲'}</span>
              </div>

              <div style={{ minHeight: 140, maxHeight: 340, overflowY: 'auto', background: '#f9fafb', borderRadius: 10, padding: 12, marginBottom: 12, display: 'grid', gap: 10 }}>
                {messages.length === 0 && (
                  <div style={{ display: 'grid', gap: 14, alignSelf: 'center', justifyItems: 'center', textAlign: 'center', padding: '26px 0' }}>
                    <h3 style={{ margin: 0, fontSize: 22, fontWeight: 700, color: '#1f2937', letterSpacing: 0.5 }}>今天想写点什么？</h3>
                    <p style={{ color: '#6b7280', fontSize: 12.5, margin: 0, lineHeight: 1.7 }}>
                      直接输入创作指令，AI 自动理解并帮你完成——写章节 / 查设定 / 生成大纲 / 审校 / 发布…
                    </p>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, justifyContent: 'center', marginTop: 6, maxWidth: 600 }}>
                      {WELCOME_QUICK.map((sg) => (
                        <button key={sg} onClick={() => quickAsk(sg)}
                          style={{ padding: '8px 15px', borderRadius: 999, border: '1px solid #e5e7eb', background: '#fff', color: '#4b5563', cursor: 'pointer', fontSize: 12.5, display: 'flex', alignItems: 'center', gap: 5, boxShadow: '0 1px 2px rgba(0,0,0,.04)' }}>
                          <Sparkles size={12} color="#6366f1" /> {sg}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
                {messages.map((m, i) => {
                  // 每条 AI 生成内容下方提供「重新生成」（仅排除纯设定注入短行与失败占位；注入+回复的混合消息同样可重新生成；生成中仅隐藏正在流式的最后一条）
                  const isPureInject = m.content.startsWith('📎') && m.content.length < 120;
                  const showRegen = m.role === 'assistant' && !isPureInject && !m.content.startsWith('（生成失败') && !(streaming && i === messages.length - 1);
                  const isLastStreaming = streaming && i === messages.length - 1;
                  return (
                    <div key={i} style={{ alignSelf: m.role === 'user' ? 'flex-end' : 'flex-start', maxWidth: '92%', display: 'grid', gap: 4, justifyItems: m.role === 'user' ? 'end' : 'start' }}>
                      {m.role === 'user' ? (
                        <p style={{ margin: 0, fontSize: 13, lineHeight: 1.7, whiteSpace: 'pre-wrap', background: '#6366f1', color: '#fff', padding: '9px 13px', borderRadius: '12px 12px 4px 12px' }}>
                          {m.content}
                        </p>
                      ) : (
                        // v1.64：AI 消息 = 伙伴头像 + 名称 + Markdown（流式逐 token）+ 复制全文 + 流式光标
                        <div style={{ display: 'flex', gap: 8, maxWidth: '100%', alignItems: 'flex-start' }}>
                          <span style={{ width: 26, height: 26, borderRadius: '50%', display: 'inline-flex', alignItems: 'center', justifyContent: 'center', fontSize: 12, fontWeight: 700, color: '#fff', flexShrink: 0, background: partnerTone }}>
                            {partnerGlyph}
                          </span>
                          <div style={{ flex: 1, minWidth: 0 }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 3 }}>
                              <span style={{ fontSize: 11.5, fontWeight: 700, color: partnerTone }}>{partnerDisplay}</span>
                              <button onClick={() => copyMsg(i, m.content)} title="复制这条回复"
                                style={{ border: 'none', background: 'transparent', color: copiedId === i ? '#059669' : '#9ca3af', cursor: 'pointer', fontSize: 11, display: 'inline-flex', alignItems: 'center', gap: 3, padding: 0 }}>
                                {copiedId === i ? <Check size={11} /> : <Copy size={11} />} {copiedId === i ? '已复制' : '复制'}
                              </button>
                            </div>
                            <div style={{ background: '#fff', color: '#2d2d2d', padding: '8px 12px', borderRadius: 10, border: '1px solid #e5e7eb', fontSize: 13, lineHeight: 1.7, maxWidth: '100%', overflowWrap: 'break-word' }}>
                              <ReactMarkdown components={mdComponents as any}>{m.content}</ReactMarkdown>
                              {isLastStreaming && <span className="stream-cursor" style={{ color: '#6366f1' }}>▍</span>}
                            </div>
                          </div>
                        </div>
                      )}
                      {showRegen && (
                        <button onClick={() => regenAt(i)} title="按当前伙伴 / 模型重新生成这条回复（其后的消息会移除）"
                          style={{ padding: '4px 12px', borderRadius: 6, border: '1px solid #d1d5db', background: '#f9fafb', color: '#4b5563', cursor: 'pointer', fontSize: 11.5, display: 'inline-flex', alignItems: 'center', gap: 4, width: 'fit-content', boxShadow: '0 1px 2px rgba(0,0,0,.04)' }}>
                          <RotateCcw size={11} /> 重新生成
                        </button>
                      )}
                    </div>
                  );
                })}
                {streaming && messages.length > 0 && messages[messages.length - 1].role === 'user' && (
                  <div style={{ display: 'flex', gap: 8, alignItems: 'flex-start' }}>
                    <span style={{ width: 26, height: 26, borderRadius: '50%', display: 'inline-flex', alignItems: 'center', justifyContent: 'center', fontSize: 12, fontWeight: 700, color: '#fff', flexShrink: 0, background: partnerTone }}>
                      {partnerGlyph}
                    </span>
                    <div style={{ background: '#fff', border: '1px solid #e5e7eb', borderRadius: 10, padding: '10px 14px', display: 'flex', alignItems: 'center', gap: 4 }}>
                      {[0, 1, 2].map((d) => <span key={d} className="stream-dot" style={{ width: 6, height: 6, borderRadius: '50%', background: '#c7d2fe', display: 'inline-block' }} />)}
                      <span style={{ fontSize: 12, color: '#94a3b8', marginLeft: 4 }}>正在思考…</span>
                    </div>
                  </div>
                )}
                {intent && (
                  <div style={{ marginTop: 2, fontSize: 13, background: '#faf5ff', border: '1px solid #e9d5ff', padding: 12, borderRadius: 10, display: 'grid', gap: 6, alignSelf: 'flex-start', width: '92%' }}>
                    <p style={{ margin: 0 }}><b>意图：</b>{intent.intent}（置信度 {Math.round((intent.confidence || 0) * 100)}%）</p>
                    <p style={{ margin: 0 }}><b>动作：</b>{intent.action} {intent.need_frontend_action ? '· 需前端确认后执行' : '· 可自动执行'}</p>
                    {intent.params && Object.keys(intent.params).length > 0 && (
                      <p style={{ margin: 0 }}><b>参数：</b>{JSON.stringify(intent.params)}</p>
                    )}
                    <p style={{ margin: 0, color: '#555' }}>{intent.reply}</p>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginTop: 4 }}>
                      <button onClick={() => confirmExecute(false)} disabled={intentBusy}
                        style={{ padding: '7px 16px', borderRadius: 8, border: 'none', background: intent.need_frontend_action ? '#7c3aed' : '#059669', color: '#fff', cursor: intentBusy ? 'wait' : 'pointer', fontWeight: 600, fontSize: 13 }}>
                        {intentBusy ? '执行中…' : intent.need_frontend_action ? '执行（按当前档位）' : '执行'}
                      </button>
                      <span style={{ fontSize: 12, color: '#6b7280' }}>
                        {policyLevel === 'auto' && !intent.need_frontend_action ? 'A 档：只读动作已自动执行；' : policyLevel === 'confirm' ? 'C 档：全部动作需确认；' : ''}写入 / 外部副作用按档位确认
                      </span>
                    </div>
                    {pendingConfirm && (
                      <div style={{ marginTop: 8, background: '#fff', border: '1px solid #f59e0b', borderRadius: 10, padding: 10, display: 'grid', gap: 5 }}>
                        <p style={{ margin: 0 }}><b style={{ color: '#b45309' }}>⚠ 需确认后执行</b>
                          {pendingConfirm.capability && <span style={{ color: '#0f766e', fontSize: 12, marginLeft: 8 }}>能力：{pendingConfirm.capability}</span>}
                        </p>
                        <p style={{ margin: 0 }}>{pendingConfirm.result_text}</p>
                        {pendingConfirm.preview && <p style={{ margin: 0, color: '#6b7280', fontSize: 12 }}>{pendingConfirm.preview}</p>}
                        <div style={{ display: 'flex', gap: 8, marginTop: 4 }}>
                          <button onClick={approvePending} disabled={intentBusy} style={{ padding: '6px 14px', borderRadius: 8, border: 'none', background: '#059669', color: '#fff', cursor: 'pointer', fontSize: 12.5, fontWeight: 600 }}>
                            {intentBusy ? '执行中…' : '同意执行'}
                          </button>
                          <button onClick={() => setPendingConfirm(null)} style={{ padding: '6px 14px', borderRadius: 8, border: '1px solid #e5e7eb', background: '#fff', color: '#6b7280', cursor: 'pointer', fontSize: 12.5 }}>
                            取消
                          </button>
                        </div>
                      </div>
                    )}
                    {intentResult && (
                      <div style={{ marginTop: 8, background: '#fff', border: '1px solid #e9d5ff', borderRadius: 10, padding: 10, display: 'grid', gap: 5 }}>
                        <p style={{ margin: 0 }}><b style={{ color: intentResult.success ? '#059669' : '#dc2626' }}>{intentResult.success ? '✓ 执行成功' : '✗ 执行失败'}</b>
                          {intentResult.skill_used && <span style={{ color: '#7c3aed', fontSize: 12, marginLeft: 8 }}>技能：{intentResult.skill_used}</span>}
                          {intentResult.capability && <span style={{ color: '#0f766e', fontSize: 12, marginLeft: 8 }}>能力：{intentResult.capability}</span>}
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
                <div ref={msgEndRef} />
              </div>

              {/* 对话框工具条：智能体（默认主智能体自动分配）/ 能力（技能·插件·MCP）/ 模型 */}
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', marginBottom: 8 }}>
                <div style={{ position: 'relative', display: 'flex', alignItems: 'center', gap: 6 }}>
                  <select value={selPartner} onChange={(e) => setSelPartner(e.target.value)} disabled={streaming}
                    title="智能体：⚙ 自动分配 = 由主智能体·青鸾按消息意图自动调配；也可手动指定伙伴"
                    style={{ padding: '7px 8px', borderRadius: 8, border: '1px solid #ddd', fontSize: 12.5, background: '#fff', color: '#333', outline: 'none' }}>
                    <option value="auto">⚙ 自动分配（青鸾·主智能体）</option>
                    {partnerList.filter((p) => p.name !== '青鸾').map((p) => (
                      <option key={p.name} value={p.name}>{p.name} · {p.role}</option>
                    ))}
                  </select>
                  <span style={{ fontSize: 11.5, color: selPartner === 'auto' ? '#059669' : '#6366f1', fontWeight: 600, whiteSpace: 'nowrap' }}>
                    {selPartner === 'auto' ? '主智能体调配' : partnerList.find((p) => p.name === selPartner)?.role || '指定伙伴'}
                  </span>
                </div>
                <div style={{ position: 'relative' }}>
                  <button onClick={() => setShowAbilities(!showAbilities)} disabled={streaming}
                    style={{ padding: '7px 12px', borderRadius: 8, border: '1px solid #ddd', background: '#fff', color: '#3730a3', cursor: 'pointer', fontSize: 12.5, fontWeight: 600, display: 'flex', alignItems: 'center', gap: 4 }}>
                    <Sparkles size={13} /> 能力 {abilities.length > 0 ? `(${abilities.length})` : ''}
                  </button>
                  {showAbilities && (
                    <div style={{ position: 'absolute', top: 38, left: 0, zIndex: 30, background: '#fff', border: '1px solid #e5e7eb', borderRadius: 12, padding: 12, width: 300, boxShadow: '0 12px 32px rgba(0,0,0,.12)' }}>
                      <p style={{ margin: '0 0 6px', fontSize: 12, color: '#6b7280' }}>对话将自动调用启用的能力（技能 / 插件 / MCP）；外部副作用动作仍需逐次确认</p>
                      {(['技能', 'MCP', '插件'] as const).map((g) => (
                        <div key={g} style={{ marginBottom: 8 }}>
                          <p style={{ margin: '0 0 4px', fontSize: 11, fontWeight: 700, color: '#9ca3af' }}>{g}</p>
                          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                            {[...ABILITIES, ...installedAbilities].filter((a) => a.group === g).map((a) => {
                              const on = abilities.includes(a.id);
                              return (
                                <button key={a.id} onClick={() => setAbilities((prev) => on ? prev.filter((x) => x !== a.id) : [...prev, a.id])}
                                  style={{ padding: '4px 10px', borderRadius: 999, border: on ? '1px solid #6366f1' : '1px solid #d1d5db', background: on ? '#eef2ff' : '#fff', color: on ? '#3730a3' : '#6b7280', cursor: 'pointer', fontSize: 12 }}>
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
                <select value={selModel} onChange={(e) => setSelModel(e.target.value)} disabled={streaming}
                  title="模型切换：自动调度或指定模型"
                  style={{ padding: '7px 8px', borderRadius: 8, border: '1px solid #ddd', fontSize: 12.5, background: '#fff', color: '#333', outline: 'none' }}>
                  <option value="自动调度">⚙ 自动调度</option>
                  {modelList.map((m) => (
                    <option key={m} value={m}>{m}</option>
                  ))}
                </select>
                <span style={{ marginLeft: 'auto', fontSize: 12, color: '#9ca3af' }}>{selPartner === 'auto' ? '智能体 · 主智能体自动分配' : `伙伴 · ${partnerList.find((p) => p.name === selPartner)?.role}`}｜模型 · {selModel}</span>
              </div>

              <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                <input value={input} onChange={handleInputChange} onKeyDown={(e) => e.key === 'Enter' && !streaming && send()}
                  placeholder={streaming ? '正在思考…（点击右侧按钮停止）' : `向 ${selPartner === 'auto' ? '青鸾（自动分配）' : selPartner} 发消息或创建任务… ｜ 使用技能 @ 添加资料`} disabled={streaming}
                  style={{ flex: 1, padding: '11px 14px', borderRadius: 22, border: '1px solid #ddd', fontSize: 13, outline: 'none' }} />
                <button onClick={streaming ? () => stop() : send} disabled={!streaming && !input.trim()} title={streaming ? '停止生成' : '发送'}
                  style={{ width: 44, height: 44, borderRadius: '50%', border: 'none', background: streaming ? '#dc2626' : '#6366f1', color: '#fff', cursor: (!streaming && !input.trim()) ? 'not-allowed' : 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
                  {streaming ? <Square size={16} /> : <Send size={18} />}
                </button>
              </div>
              {attach && (
                <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginTop: 6, fontSize: 12, background: '#eff6ff', border: '1px solid #bfdbfe', color: '#1e40af', padding: '4px 10px', borderRadius: 999, alignSelf: 'flex-start' }}>
                  <Paperclip size={12} /> 已附加本地资料：{attach.name}（{attach.text.length} 字，随下一条消息注入）
                  <button onClick={() => setAttach(null)} title="移除资料" style={{ border: 'none', background: 'transparent', color: '#1e40af', cursor: 'pointer', fontSize: 12, padding: 0 }}>✕</button>
                </div>
              )}

              {/* 输入区功能栏（参考豆包工作：+ / 本地电脑 / 平台 / 按需确认 / … / 自动调度） */}
              <div style={{ display: 'flex', alignItems: 'center', gap: 4, marginTop: 8, padding: '5px 8px', border: '1px solid #eef0f4', borderRadius: 12, background: '#f8fafc', flexWrap: 'wrap' }}>
                <div style={{ position: 'relative' }}>
                  <button onClick={() => setPlusMenu(!plusMenu)} title="更多操作"
                    style={{ padding: '5px 8px', borderRadius: 8, border: 'none', background: 'transparent', color: '#4b5563', cursor: 'pointer', fontSize: 15, fontWeight: 700, display: 'flex', alignItems: 'center', gap: 2 }}>
                    <Plus size={15} /> 更多
                  </button>
                  {plusMenu && (
                    <div style={{ position: 'absolute', bottom: 30, left: 0, zIndex: 40, background: '#fff', border: '1px solid #e5e7eb', borderRadius: 10, padding: 6, width: 180, boxShadow: '0 10px 28px rgba(0,0,0,.12)', display: 'grid', gap: 2 }}>
                      <button onClick={() => { setPlusMenu(false); setShowNew(true); }} style={menuItem}>新建会话</button>
                      {lastReply && <button onClick={() => { setPlusMenu(false); writeChapter(); }} style={menuItem}>写入章节</button>}
                      <button onClick={() => { setPlusMenu(false); if (current) openVersions(current); }} style={menuItem}>版本历史</button>
                    </div>
                  )}
                </div>
                <input ref={fileRef} type="file" accept=".md,.txt,.docx" style={{ display: 'none' }} onChange={onFilePick} />
                <button onClick={() => fileRef.current?.click()} title="添加本地资料作为上下文"
                  style={{ padding: '5px 8px', borderRadius: 8, border: 'none', background: 'transparent', color: '#4b5563', cursor: 'pointer', fontSize: 12.5, display: 'flex', alignItems: 'center', gap: 4 }}>
                  <HardDrive size={13} /> 本地电脑
                </button>
                <button onClick={() => setCtxScope(ctxScope === 'project' ? 'all' : 'project')} title="上下文来源：OpenNovel 平台知识"
                  style={{ padding: '5px 8px', borderRadius: 8, border: '1px solid #e5e7eb', background: '#fff', color: '#3730a3', cursor: 'pointer', fontSize: 12.5, display: 'flex', alignItems: 'center', gap: 4 }}>
                  <Library size={13} /> OpenNovel · {ctxScope === 'project' ? '当前项目' : '全平台'}
                </button>
                <button onClick={cyclePolicy} title="对话自动调用档位：A 完全自动 / B 敏感才确认（默认）/ C 全部确认"
                  style={{ padding: '5px 8px', borderRadius: 8, border: '1px solid #e5e7eb', background: policyLevel === 'balanced' ? '#eef2ff' : policyLevel === 'confirm' ? '#fef3c7' : '#ecfdf5',
                    color: policyLevel === 'balanced' ? '#3730a3' : policyLevel === 'confirm' ? '#92400e' : '#065f46', cursor: 'pointer', fontSize: 12.5, display: 'flex', alignItems: 'center', gap: 4 }}>
                  <ShieldCheck size={13} /> 自动调用：{policyLevel === 'auto' ? 'A 完全自动' : policyLevel === 'balanced' ? 'B 敏感确认' : 'C 全部确认'}
                </button>
                <div style={{ position: 'relative' }}>
                  <button onClick={() => setMoreMenu(!moreMenu)} title="更多选项"
                    style={{ padding: '5px 8px', borderRadius: 8, border: 'none', background: 'transparent', color: '#4b5563', cursor: 'pointer', fontSize: 14, display: 'flex', alignItems: 'center', gap: 2 }}>
                    <Ellipsis size={14} />
                  </button>
                  {moreMenu && (
                    <div style={{ position: 'absolute', bottom: 30, left: 0, zIndex: 40, background: '#fff', border: '1px solid #e5e7eb', borderRadius: 10, padding: 6, width: 200, boxShadow: '0 10px 28px rgba(0,0,0,.12)', display: 'grid', gap: 2 }}>
                      <button onClick={() => { setMoreMenu(false); setShowAbilities(!showAbilities); }} style={menuItem}>能力面板（技能 / 插件 / MCP）</button>
                    </div>
                  )}
                </div>
                <button onClick={() => setSelModel(selModel === '自动调度' ? (modelList[0] || '自动调度') : '自动调度')} title="模型调度：点击切换自动调度 / 指定模型"
                  style={{ padding: '5px 8px', borderRadius: 8, border: 'none', background: 'transparent', color: '#6b7280', cursor: 'pointer', fontSize: 12.5, display: 'flex', alignItems: 'center', gap: 4, marginLeft: 'auto' }}>
                  <Cpu size={13} /> 自动 · {selModel}
                </button>
              </div>

              <div style={{ display: 'grid', gap: 8, fontSize: 13, marginBottom: 16 }}>
                <p style={{ margin: 0 }}><b>模型：</b>{current.model || '自动调度'} {current.stop_requested ? '（已请求停止）' : ''}</p>
                <p style={{ margin: 0, color: '#999', fontSize: 12 }}>更新时间：{new Date(current.updated_at).toLocaleString('zh-CN')}</p>
              </div>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                {lastReply && (
                  <button onClick={writeChapter}
                    style={{ padding: '7px 14px', borderRadius: 8, border: '1px solid #059669', background: '#ecfdf5', color: '#065f46', cursor: 'pointer', fontSize: 13, fontWeight: 600, display: 'flex', alignItems: 'center', gap: 4 }}>
                    <FileDown size={12} /> 写入章节
                  </button>
                )}
              </div>
            </>
          ) : selFeed ? (
            <div style={{ display: 'grid', gap: 10 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                <Clock size={15} color="#7c3aed" />
                <h2 style={{ fontSize: 16, margin: 0 }}>{selFeed.title || '定时任务产出'}</h2>
                {selFeed.chapter_ref && <span style={{ fontSize: 11, background: '#fef3c7', color: '#92400e', padding: '2px 8px', borderRadius: 999 }}>{selFeed.chapter_ref}</span>}
              </div>
              <p style={{ margin: 0, fontSize: 12, color: '#6b7280' }}>
                动作：{selFeed.action}｜阶段：{selFeed.phase || '—'}｜{selFeed.project_id ? `项目 ${selFeed.project_id}` : '平台级'}｜{new Date(selFeed.at).toLocaleString('zh-CN')}
              </p>
              {selFeed.note && <p style={{ margin: 0, fontSize: 13, color: '#374151', background: '#fff', border: '1px solid #e9d5ff', borderRadius: 10, padding: 10 }}>{selFeed.note}</p>}
              {selFeed.preview && (
                <div style={{ background: '#fff', border: '1px solid #e5e7eb', borderRadius: 10, padding: 12 }}>
                  <p style={{ margin: '0 0 6px', fontSize: 12, fontWeight: 700, color: '#6b7280' }}>产出预览</p>
                  <p style={{ margin: 0, fontSize: 13, lineHeight: 1.7, whiteSpace: 'pre-wrap', color: '#2d2d2d' }}>{selFeed.preview}</p>
                </div>
              )}
              {selFeed.chapter_ref && (
                <a href={`/workspace?project=${encodeURIComponent(selFeed.project_id || '')}`} style={{ fontSize: 13, color: '#6366f1', display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                  <FileDown size={13} /> 打开项目查看章节
                </a>
              )}
            </div>
          ) : (
            /* 新建对话页：未选中对话时的默认页（参考豆包：居中欢迎语 + 快捷入口 + 底部输入框，首条消息自动创建对话） */
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
                <span style={{ width: 26, height: 26, borderRadius: '50%', display: 'inline-flex', alignItems: 'center', justifyContent: 'center', fontSize: 12, fontWeight: 700, color: '#fff', background: '#6366f1' }}>
                  青
                </span>
                <h2 style={{ fontSize: 17, margin: 0 }}>新建对话 · 直接输入开聊</h2>
                <span style={{ fontSize: 11, color: '#6b7280' }}>○ 空闲</span>
              </div>

              <div style={{ minHeight: 260, maxHeight: 420, overflowY: 'auto', background: '#f9fafb', borderRadius: 10, padding: 12, marginBottom: 12, display: 'grid', gap: 10 }}>
                {messages.length === 0 ? (
                  <div style={{ display: 'grid', gap: 14, alignSelf: 'center', justifyItems: 'center', textAlign: 'center', padding: '30px 0' }}>
                    <h3 style={{ margin: 0, fontSize: 24, fontWeight: 700, color: '#1f2937', letterSpacing: 0.5 }}>有什么我能帮你的吗？</h3>
                    <p style={{ color: '#6b7280', fontSize: 12.5, margin: 0, lineHeight: 1.7 }}>
                      直接输入创作指令，AI 自动理解并帮你完成——写章节 / 查设定 / 生成大纲 / 审校 / 发布…<br/>
                      首条消息将自动创建为一段新对话（默认主智能体·青鸾自动分配）
                    </p>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, justifyContent: 'center', marginTop: 6, maxWidth: 640 }}>
                      {WELCOME_QUICK.map((sg) => (
                        <button key={sg} onClick={() => quickAsk(sg)}
                          style={{ padding: '8px 15px', borderRadius: 999, border: '1px solid #e5e7eb', background: '#fff', color: '#4b5563', cursor: 'pointer', fontSize: 12.5, display: 'flex', alignItems: 'center', gap: 5, boxShadow: '0 1px 2px rgba(0,0,0,.04)' }}>
                          <Sparkles size={12} color="#6366f1" /> {sg}
                        </button>
                      ))}
                    </div>
                  </div>
                ) : (
                  messages.map((m, i) => (
                    <div key={i} style={{ textAlign: m.role === 'user' ? 'right' : 'left' }}>
                      <div style={{ display: 'inline-block', maxWidth: '85%', padding: '8px 12px', borderRadius: 10, fontSize: 13, lineHeight: 1.6, background: m.role === 'user' ? '#6366f1' : '#fff', color: m.role === 'user' ? '#fff' : '#1f2937', border: m.role === 'user' ? 'none' : '1px solid #e5e7eb' }}>
                        <ReactMarkdown components={mdComponents}>{m.content}</ReactMarkdown>
                      </div>
                    </div>
                  ))
                )}
              </div>

              {/* 输入框 */}
              <div style={{ display: 'flex', gap: 8 }}>
                <input value={input} onChange={handleInputChange} onKeyDown={(e) => e.key === 'Enter' && !streaming && send()}
                  placeholder="向 青鸾（自动分配） 发消息或创建任务… ｜ 使用技能 @ 添加资料"
                  style={{ flex: 1, padding: '10px 14px', borderRadius: 10, border: '1px solid #ddd', fontSize: 13 }} />
                <button onClick={streaming ? () => stop() : send} disabled={!streaming && !input.trim()}
                  style={{ padding: '10px 18px', borderRadius: 10, border: 'none', background: '#6366f1', color: '#fff', cursor: 'pointer', fontWeight: 600, fontSize: 13 }}>
                  {streaming ? '停止' : '发送'}
                </button>
              </div>
            </div>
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
                <History size={16} color="#6366f1" /> 版本历史 · 卷{parseChapterRef(verDialog?.chapter_ref)?.vol} 第{parseChapterRef(verDialog?.chapter_ref)?.ch}章 · {verDialog?.title || verDialog?.id}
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

    </main>
  );
}
