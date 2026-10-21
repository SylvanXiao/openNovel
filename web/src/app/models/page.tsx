'use client';

import { useEffect, useState, useCallback } from 'react';
import { api } from '@/lib/api';
import { PlatformSidebar } from '@/components/layout/PlatformSidebar';
import { Cpu, KeyRound, Server, Plus, X, Check, Settings2, Activity, Loader2 } from 'lucide-react';

type VendorPreset = { provider: string; label: string; badge: string; color: string; desc: string; region: 'cn' | 'intl'; baseUrl: string; isDefault?: boolean };

const VENDOR_PRESETS: VendorPreset[] = [
  // 国际
  { provider: 'openai', label: 'OpenAI', badge: 'OA', color: '#3A4A63', desc: 'gpt-4o / gpt-4o-mini', region: 'intl', baseUrl: 'https://api.openai.com/v1' },
  { provider: 'anthropic', label: 'Anthropic', badge: 'CL', color: '#B77A16', desc: 'claude-3-5-sonnet-latest', region: 'intl', baseUrl: 'https://api.anthropic.com/v1' },
  { provider: 'gemini', label: 'Google', badge: 'GM', color: '#5B4BD1', desc: 'gemini-2.5-flash / gemini-2.0-flash', region: 'intl', baseUrl: 'https://generativelanguage.googleapis.com/v1beta/openai' },
  { provider: 'mistral', label: 'Mistral', badge: 'MS', color: '#D97706', desc: 'mistral-large-latest / mistral-medium', region: 'intl', baseUrl: 'https://api.mistral.ai/v1' },
  { provider: 'xai', label: 'xAI', badge: 'GR', color: '#1F2937', desc: 'grok-2-latest / grok-2-mini', region: 'intl', baseUrl: 'https://api.x.ai/v1' },
  { provider: 'perplexity', label: 'Perplexity', badge: 'PX', color: '#0E7490', desc: 'sonar-pro / sonar', region: 'intl', baseUrl: 'https://api.perplexity.ai' },
  { provider: 'nvidia', label: 'NVIDIA NIM', badge: 'NV', color: '#76B900', desc: 'nemotron / llama / qwen（免费额度）', region: 'intl', baseUrl: 'https://integrate.api.nvidia.com/v1' },
  // 国内
  { provider: 'deepseek', label: 'DeepSeek', badge: 'DS', color: '#2E6B63', desc: 'deepseek-chat / deepseek-reasoner', region: 'cn', baseUrl: 'https://api.deepseek.com/v1', isDefault: true },
  { provider: 'tencent', label: '腾讯云', badge: 'TC', color: '#1B6B8A', desc: 'deepseek-v4-pro / hunyuan-lite（TokenHub）', region: 'cn', baseUrl: 'https://tokenhub.tencentmaas.com/v1' },
  { provider: 'aliyun', label: '阿里云', badge: 'QY', color: '#C2410C', desc: 'qwen-plus / qwen-turbo（DashScope 兼容）', region: 'cn', baseUrl: 'https://dashscope.aliyuncs.com/compatible-mode/v1' },
  { provider: 'zhipu', label: '智谱', badge: 'GL', color: '#4D5AA8', desc: 'glm-4-plus / glm-4-flash', region: 'cn', baseUrl: 'https://open.bigmodel.cn/api/paas/v4' },
  { provider: 'moonshot', label: 'Kimi', badge: 'KM', color: '#7C3AED', desc: 'moonshot-v1-8k / kimi-k2', region: 'cn', baseUrl: 'https://api.moonshot.cn/v1' },
  { provider: 'baidu', label: '百度', badge: 'BD', color: '#1661B5', desc: 'ernie-4.0-8k / ernie-speed', region: 'cn', baseUrl: 'https://qianfan.baidubce.com/v2' },
  { provider: 'iflytek', label: '讯飞', badge: 'XF', color: '#B91C1C', desc: 'spark-pro / spark-lite', region: 'cn', baseUrl: 'https://spark-api-open.xf-yun.com/v1' },
  { provider: 'volcengine', label: '字节豆包', badge: 'DB', color: '#334155', desc: 'doubao-1.5-pro-32k', region: 'cn', baseUrl: 'https://ark.cn-beijing.volces.com/api/v3' },
  { provider: 'minimax', label: 'MiniMax', badge: 'MX', color: '#0F766E', desc: 'MiniMax-Text-01', region: 'cn', baseUrl: 'https://api.minimax.chat/v1' },
  { provider: '01ai', label: '零一万物', badge: 'YI', color: '#5F6B1F', desc: 'yi-lightning / yi-large', region: 'cn', baseUrl: 'https://api.lingyiwanwu.com/v1' },
];

type Cred = {
  provider: string;
  model_name: string;
  api_key?: string;
  base_url?: string;
  status?: string;
  proxy?: string;
  context_window?: number | null;
  max_output_tokens?: number | null;
  input_types?: string[] | null;
  capabilities?: string[] | null;
};

function maskKey(k?: string) {
  if (!k) return '';
  if (k.trim().startsWith('${')) return '未配置';
  return k.length > 10 ? `${k.slice(0, 8)}••••${k.slice(-4)}` : '••••••';
}

function hasRealKey(c: Cred) {
  return !!c.api_key && !c.api_key.trim().startsWith('${');
}

type RowModel = {
  model: string;
  enabled: boolean;
  hasKey: boolean;
  base: string;
  status?: string | null;
  context?: number | null;
  maxToken?: number | null;
  inputTypes?: string[] | null;
  caps?: string[] | null;
};

export default function ModelsPage() {
  const [creds, setCreds] = useState<Cred[]>([]);
  const [roleMap, setRoleMap] = useState<Record<string, string>>({});
  const [avail, setAvail] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  // 详情面板
  const [sel, setSel] = useState<string | null>(null);
  const [selBase, setSelBase] = useState('');
  const [selKey, setSelKey] = useState('');
  const [savedKeyMask, setSavedKeyMask] = useState('');
  const [showKey, setShowKey] = useState(false);
  const [isEditingKey, setIsEditingKey] = useState(false);
  const [selModels, setSelModels] = useState<RowModel[]>([]);
  const [addModel, setAddModel] = useState('');
  // 获取可用模型列表
  const [fetching, setFetching] = useState(false);
  const [fetchedModels, setFetchedModels] = useState<string[]>([]);
  const [showFetched, setShowFetched] = useState(false);
  const [selectedFetched, setSelectedFetched] = useState<Set<string>>(new Set());
  const [searchQuery, setSearchQuery] = useState('');
  const [textOnlyFilter, setTextOnlyFilter] = useState(true);
  // 添加供应商面板
  const [addOpen, setAddOpen] = useState(false);
  const [cOpen, setCOpen] = useState(false);
  const [cProvider, setCProvider] = useState('');
  const [cBase, setCBase] = useState('');
  // 编辑弹窗 / 连通性测试
  const [editModel, setEditModel] = useState<string | null>(null);
  const [editDraft, setEditDraft] = useState<RowModel | null>(null);
  const [testing, setTesting] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<{ model: string; ok: boolean; msg: string } | null>(null);
  // 重命名 / 删除供应商
  const [renameOpen, setRenameOpen] = useState(false);
  const [renameVal, setRenameVal] = useState('');
  const [delOpen, setDelOpen] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const r = await api.getModelConfig();
      if (!r.success) { setError(r.error || '加载失败'); return []; }
      setCreds(r.credentials || []);
      setRoleMap(r.role_mapping || {});
      setAvail(r.available_models || []);
      return r.credentials || [];
    } catch (e: any) {
      setError(e.message || '加载失败（请确认后端 8003 已启动并已登录）');
      return [];
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const openProvider = useCallback((p: string, baseUrl: string, credsOverride?: Cred[]) => {
    const source = credsOverride || creds;
    const items = source.filter((c) => c.provider === p);
    setSel(p);
    setSelBase(baseUrl);
    setIsEditingKey(false);
    setShowKey(false);
    // 存真实 key（不掩码）
    const anyReal = items.find((c) => hasRealKey(c));
    const realKey = anyReal?.api_key || '';
    setSavedKeyMask(realKey ? maskKey(realKey) : '');
    setSelKey(realKey);
    // 模型列表：仅显示该供应商已配置的模型（未配置的不展示）
    setSelModels(items.map((c) => ({ model: c.model_name, enabled: c.status === 'active', hasKey: hasRealKey(c), base: c.base_url || baseUrl, status: c.status, context: c.context_window, maxToken: c.max_output_tokens, inputTypes: c.input_types, caps: c.capabilities })));
    setAddOpen(false);
    setCOpen(false);
  }, [creds]);

  // 默认选中第一个已配置供应商（按左列表展示顺序：国内预设 → 国际预设 → 自定义）
  useEffect(() => {
    if (!sel && creds.length > 0) {
      const configured = [...new Set(creds.map((c) => c.provider))];
      const ordered = [
        ...VENDOR_PRESETS.filter((v) => v.region === 'cn' && configured.includes(v.provider)).map((v) => v.provider),
        ...VENDOR_PRESETS.filter((v) => v.region === 'intl' && configured.includes(v.provider)).map((v) => v.provider),
        ...configured.filter((p) => !VENDOR_PRESETS.some((v) => v.provider === p)),
      ];
      const first = ordered[0];
      if (first) {
        const preset = VENDOR_PRESETS.find((v) => v.provider === first);
        openProvider(first, preset?.baseUrl || '');
      }
    }
  }, [creds, sel, openProvider]);

  const toggleModel = (m: string) => setSelModels((prev) => prev.map((x) => (x.model === m ? { ...x, enabled: !x.enabled } : x)));
  const removeModel = (m: string) => setSelModels((prev) => prev.filter((x) => x.model !== m));
  const addModelRow = () => {
    const m = addModel.trim();
    if (!m) return;
    setSelModels((prev) => prev.some((x) => x.model === m) ? prev : [...prev, { model: m, enabled: true, hasKey: false, base: selBase }]);
    setAddModel('');
  };

  const fetchModels = async () => {
    if (!sel) return;
    // 优先用输入框里的，没有就从已保存配置里取
    const saved = creds.find((c) => c.provider === sel);
    const base = selBase || saved?.base_url || '';
    const key = selKey || saved?.api_key || '';
    if (!base || !key) {
      setError('请先填写 Base URL 和 API Key');
      return;
    }
    setFetching(true);
    setError(null);
    try {
      const r = await api.fetchAvailableModels({ provider: sel, base_url: base, api_key: key });
      if (r.success && r.models) {
        setFetchedModels(r.models);
        setSelectedFetched(new Set());
        setSearchQuery('');
        setShowFetched(true);
      } else {
        setError(r.message || '获取模型列表失败');
      }
    } catch (e: any) {
      setError(e.message || '获取失败');
    } finally {
      setFetching(false);
    }
  };

  const addSelectedFetched = () => {
    const toAdd = Array.from(selectedFetched);
    if (toAdd.length === 0) return;
    setSelModels((prev) => {
      const existing = new Set(prev.map((x) => x.model));
      const newOnes = toAdd.filter((m) => !existing.has(m));
      return [...prev, ...newOnes.map((m) => ({ model: m, enabled: true, hasKey: false, base: selBase }))];
    });
    setShowFetched(false);
    setFetchedModels([]);
    setSelectedFetched(new Set());
    setSearchQuery('');
  };

  const testModel = async (m: RowModel) => {
    if (!sel) return;
    setTesting(m.model);
    setTestResult(null);
    try {
      const old = creds.find((c) => c.provider === sel && c.model_name === m.model);
      const r = await api.testModelConfig({ provider: sel, model_name: m.model, base_url: selBase || m.base, api_key: selKey || old?.api_key || '' });
      setTestResult({ model: m.model, ok: !!r.success, msg: r.message || (r.success ? '连接成功' : '连接失败') });
    } catch (e: any) {
      setTestResult({ model: m.model, ok: false, msg: e.message || '测试失败' });
    } finally {
      setTesting(null);
    }
  };

  const openEdit = (m: RowModel) => { setEditModel(m.model); setEditDraft({ ...m }); };
  const saveEdit = () => {
    if (!editDraft) return;
    setSelModels((prev) => prev.map((x) => (x.model === editModel ? { ...editDraft } : x)));
    setEditModel(null);
    setEditDraft(null);
  };

  // 重命名供应商（自定义供应商）：更新该 provider 下所有凭据的 provider 标识
  const renameProvider = async () => {
    if (!sel || !renameVal.trim()) return;
    const newName = renameVal.trim().replace(/\s+/g, '-');
    if (!newName) { setError('供应商标识不能为空'); return; }
    if ((creds.some((c) => c.provider === newName) || VENDOR_PRESETS.some((v) => v.provider === newName)) && newName !== sel) {
      setError(`供应商「${newName}」已存在，请换一个标识`);
      return;
    }
    try {
      const next = creds.map((c) => (c.provider === sel ? { ...c, provider: newName } : c));
      const r = await api.updateModelConfig(next, roleMap);
      if (!r.success) { setError(r.error || '重命名失败'); return; }
      setMsg(`供应商已重命名为「${newName}」`);
      setRenameOpen(false);
      setRenameVal('');
      await load();
      openProvider(newName, selBase);
    } catch (e: any) { setError(e.message || '重命名失败'); }
  };

  // 删除整个供应商：移除该 provider 下所有凭据，并清理角色映射中的悬空引用
  const deleteProvider = async () => {
    if (!sel) return;
    try {
      const next = creds.filter((c) => c.provider !== sel);
      const newRoleMap = { ...roleMap };
      Object.keys(newRoleMap).forEach((k) => {
        const v = newRoleMap[k];
        if (v && creds.some((c) => c.provider === sel && c.model_name === v)) newRoleMap[k] = '自动调度';
      });
      const r = await api.updateModelConfig(next, newRoleMap);
      if (!r.success) { setError(r.error || '删除失败'); return; }
      setMsg(`供应商「${sel}」已删除`);
      setDelOpen(false);
      setSel(null);
      setSelModels([]);
      await load();
    } catch (e: any) { setError(e.message || '删除失败'); }
  };

  const saveDetail = async () => {
    if (!sel) return;
    const enabled = selModels.filter((m) => m.enabled);
    if (!enabled.length) { setError('至少启用一个模型'); return; }
    const others = creds.filter((c) => c.provider !== sel);
    const next = [...others];
    enabled.forEach((m) => {
      const old = creds.find((c) => c.provider === sel && c.model_name === m.model);
      next.push({ provider: sel, model_name: m.model, api_key: selKey || old?.api_key || '', base_url: selBase || m.base || '', status: 'active', context_window: m.context, max_output_tokens: m.maxToken, input_types: m.inputTypes, capabilities: m.caps });
    });
    // 已存在但未勾选/移除的模型：置为 inactive 保留（不删除数据）
    creds.filter((c) => c.provider === sel && !selModels.some((m) => m.model === c.model_name)).forEach((c) => {
      next.push({ ...c, status: 'inactive' });
    });
    try {
      const r = await api.updateModelConfig(next, roleMap);
      if (!r.success) { setError(r.error || '保存失败'); return; }
      setMsg('配置已保存，模型管理器已重载');
      const newCreds = await load();
      openProvider(sel, selBase, newCreds);
    } catch (e: any) { setError(e.message || '保存失败'); }
  };

  const providers = [...new Set(creds.map((c) => c.provider))];
  const activeCount = creds.filter((c) => (c.status === 'active') && hasRealKey(c)).length;
  const customProviders = [...new Set(creds.filter((c) => !VENDOR_PRESETS.some((v) => v.provider === c.provider)).map((c) => c.provider))];
  // 仅显示已配置的预设供应商（未配置的不展示，通过「添加供应商」面板添加）
  const cnShown = VENDOR_PRESETS.filter((v) => v.region === 'cn' && providers.includes(v.provider));
  const intlShown = VENDOR_PRESETS.filter((v) => v.region === 'intl' && providers.includes(v.provider));

  const rowState = (p: string) => {
    const items = creds.filter((c) => c.provider === p);
    const on = items.filter((c) => c.status === 'active' && hasRealKey(c));
    const anyCfg = items.length > 0;
    if (on.length) return { text: `${on.length} 已启用`, color: '#22c55e', bg: 'color-mix(in srgb, #22c55e 14%, transparent)' };
    if (anyCfg) return { text: '未启用', color: '#f59e0b', bg: 'color-mix(in srgb, #f59e0b 14%, transparent)' };
    return { text: '未配置', color: 'var(--muted-foreground)', bg: 'color-mix(in srgb, var(--muted-foreground) 12%, transparent)' };
  };

  const presetItem = (v: VendorPreset) => {
    const st = rowState(v.provider);
    return (
      <div key={v.provider} onClick={() => openProvider(v.provider, v.baseUrl)} className="flex items-center gap-2.5 px-3 py-2 rounded-lg cursor-pointer" style={{ background: sel === v.provider ? 'color-mix(in srgb, var(--primary) 10%, transparent)' : 'transparent', border: sel === v.provider ? '1px solid var(--ring)' : '1px solid transparent' }}>
        <span className="w-6 h-6 rounded flex items-center justify-center text-white text-[11px] font-bold shrink-0" style={{ backgroundColor: v.color }}>{v.badge}</span>
        <span className="flex-1 min-w-0" style={{ fontSize: 13, color: 'var(--foreground)' }}>{v.label}{v.isDefault ? <span className="ml-1.5 text-[10px] px-1 py-px rounded" style={{ background: 'color-mix(in srgb, var(--primary) 14%, transparent)', color: 'var(--primary)' }}>默认</span> : null}</span>
        <span className="text-[10.5px] px-1.5 py-0.5 rounded shrink-0" style={{ background: st.bg, color: st.color }}>{st.text}</span>
      </div>
    );
  };

  const customItem = (p: string) => {
    const st = rowState(p);
    return (
      <div key={p} onClick={() => openProvider(p, '')} className="flex items-center gap-2.5 px-3 py-2 rounded-lg cursor-pointer" style={{ background: sel === p ? 'color-mix(in srgb, var(--primary) 10%, transparent)' : 'transparent', border: sel === p ? '1px solid var(--ring)' : '1px solid transparent' }}>
        <span className="w-6 h-6 rounded flex items-center justify-center text-white text-[11px] font-bold shrink-0" style={{ backgroundColor: '#7C7262' }}>＋</span>
        <span className="flex-1 min-w-0" style={{ fontSize: 13, color: 'var(--foreground)' }}>{p}</span>
        <span className="text-[10.5px] px-1.5 py-0.5 rounded shrink-0" style={{ background: st.bg, color: st.color }}>{st.text}</span>
      </div>
    );
  };

  const addPreset = (v: VendorPreset) => { openProvider(v.provider, v.baseUrl); };

  return (
    <div className="flex" style={{ backgroundColor: 'var(--background)', color: 'var(--foreground)', minHeight: '100vh' }}>
      <PlatformSidebar />
      <main className="flex-1 min-w-0" style={{ maxWidth: 1180, margin: '0 auto', padding: '24px 20px 48px' }}>
        <header style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 18 }}>
          <Cpu size={24} style={{ color: 'var(--primary)' }} />
          <div className="flex-1">
            <h1 style={{ fontSize: 20, fontWeight: 700, margin: 0 }}>模型设置</h1>
            <p style={{ margin: '2px 0 0', color: 'var(--muted-foreground)', fontSize: 12.5 }}>
              管理模型供应商，配置后可在对话与任务中按场景选择使用
            </p>
          </div>
          <button onClick={() => setAddOpen(true)} className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[13px] font-medium" style={{ background: 'var(--primary)', color: 'var(--primary-foreground)' }}><Plus size={14} />添加供应商</button>
        </header>

        {error && (
          <div style={{ position: 'fixed', top: 20, right: 20, zIndex: 1000, background: '#fff', border: '1px solid #fecaca', borderLeft: '4px solid #ef4444', borderRadius: 8, padding: '12px 16px', boxShadow: '0 4px 12px rgba(0,0,0,0.1)', maxWidth: 360, display: 'flex', alignItems: 'flex-start', gap: 10 }}>
            <span style={{ color: '#ef4444', fontWeight: 700, fontSize: 16, flexShrink: 0 }}>✕</span>
            <span style={{ color: '#991b1b', fontSize: 13, lineHeight: 1.5 }}>{error}</span>
          </div>
        )}
        {msg && (
          <div style={{ position: 'fixed', top: 20, right: 20, zIndex: 1000, background: '#fff', border: '1px solid #bbf7d0', borderLeft: '4px solid #22c55e', borderRadius: 8, padding: '12px 16px', boxShadow: '0 4px 12px rgba(0,0,0,0.1)', maxWidth: 360, display: 'flex', alignItems: 'flex-start', gap: 10 }}>
            <span style={{ color: '#22c55e', fontWeight: 700, fontSize: 16, flexShrink: 0 }}>✓</span>
            <span style={{ color: '#166534', fontSize: 13, lineHeight: 1.5 }}>{msg}</span>
          </div>
        )}
        {loading && <p style={{ color: 'var(--muted-foreground)', fontSize: 13 }}>加载中…</p>}

        <div style={{ display: 'flex', gap: 18, alignItems: 'flex-start' }}>
          {/* 左：供应商列表 */}
          <div style={{ width: 264, flexShrink: 0 }}>
            <div className="rounded-xl border" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)', padding: 10 }}>
              {cnShown.length > 0 && (
                <>
                  <p style={{ margin: '0 0 6px', fontSize: 11, color: 'var(--muted-foreground)', letterSpacing: '.08em' }}>国内供应商</p>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>{cnShown.map(presetItem)}</div>
                </>
              )}
              {intlShown.length > 0 && (
                <>
                  <p style={{ margin: '14px 0 6px', fontSize: 11, color: 'var(--muted-foreground)', letterSpacing: '.08em' }}>国际供应商</p>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>{intlShown.map(presetItem)}</div>
                </>
              )}
              {customProviders.length > 0 && (
                <>
                  <p style={{ margin: '14px 0 6px', fontSize: 11, color: 'var(--muted-foreground)', letterSpacing: '.08em' }}>自定义供应商</p>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>{customProviders.map(customItem)}</div>
                </>
              )}
              <div style={{ display: 'flex', flexDirection: 'column', gap: 2, marginTop: customProviders.length > 0 ? 6 : 0 }}>
                <div onClick={() => { setCOpen(true); setAddOpen(true); }} className="flex items-center gap-2.5 px-3 py-2 rounded-lg cursor-pointer" style={{ border: '1px dashed var(--border)' }}>
                  <Plus size={13} style={{ color: 'var(--muted-foreground)' }} />
                  <span style={{ fontSize: 13, color: 'var(--muted-foreground)' }}>创建自定义供应商</span>
                </div>
              </div>
            </div>
            <p className="mt-3" style={{ fontSize: 11.5, color: 'var(--muted-foreground)', lineHeight: 1.7 }}>
              已启用 {activeCount} 个模型 · 池内 {avail.length} 个<br/>伙伴模型默认「自动调配」：按 token 费用从低到高 + 角色能力匹配度
            </p>
          </div>

          {/* 右：详情面板 */}
          <div style={{ flex: 1, minWidth: 0 }}>
            {sel ? (
              <div className="rounded-xl border" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)', padding: 18 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 14 }}>
                  <KeyRound size={18} style={{ color: 'var(--primary)' }} />
                  <h2 style={{ fontSize: 16, fontWeight: 600, margin: 0 }}>{sel}</h2>
                  <span className="text-[11px] px-2 py-0.5 rounded" style={{ background: rowState(sel).bg, color: rowState(sel).color }}>{rowState(sel).text}</span>
                  <span style={{ marginLeft: 'auto', display: 'flex', gap: 8 }}>
                    {customProviders.includes(sel) && (
                      <button onClick={() => { setRenameVal(sel); setRenameOpen(true); }} className="px-2 py-1 rounded-md text-[12px]" style={{ border: '1px solid var(--border)', color: 'var(--foreground)', background: 'transparent', cursor: 'pointer' }}>重命名</button>
                    )}
                    <button onClick={() => setDelOpen(true)} className="px-2 py-1 rounded-md text-[12px]" style={{ border: '1px solid color-mix(in srgb, #ef4444 40%, transparent)', color: '#ef4444', background: 'transparent', cursor: 'pointer' }}>删除</button>
                  </span>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 16 }}>
                  <div>
                    <label className="block text-[12px] mb-1" style={{ color: 'var(--muted-foreground)' }}>Base URL</label>
                    <input value={selBase} onChange={(e) => setSelBase(e.target.value)} placeholder="https://api.example.com/v1" className="w-full rounded-lg px-3 py-2 text-[13px]" style={{ border: '1px solid var(--border)', background: 'var(--background)', color: 'var(--foreground)', outline: 'none' }} />
                  </div>
                  <div>
                    <label className="block text-[12px] mb-1" style={{ color: 'var(--muted-foreground)' }}>API Key <span style={{ opacity: .7 }}>（新增/覆盖，已配置模型保留原 Key）</span></label>
                    <div className="relative">
                      <input
                        value={isEditingKey ? selKey : (showKey ? selKey : (savedKeyMask || ''))}
                        onChange={(e) => setSelKey(e.target.value)}
                        onFocus={() => { if (!isEditingKey && savedKeyMask) { setIsEditingKey(true); setShowKey(true); } }}
                        type="text"
                        title={(!isEditingKey && !showKey && selKey) ? `完整 Key: ${selKey}` : ''}
                        placeholder="sk-… 或 ${环境变量名}"
                        className="w-full rounded-lg px-3 py-2 pr-16 text-[13px]"
                        style={{ border: '1px solid var(--border)', background: 'var(--background)', color: 'var(--foreground)', outline: 'none', fontFamily: isEditingKey || showKey ? 'monospace' : 'inherit' }}
                      />
                      <div style={{ position: 'absolute', right: 6, top: '50%', transform: 'translateY(-50%)', display: 'flex', gap: 2 }}>
                        {savedKeyMask && !isEditingKey && (
                          <button
                            type="button"
                            onClick={() => setShowKey(!showKey)}
                            title={showKey ? '隐藏' : '查看'}
                            style={{ border: 'none', background: 'transparent', color: 'var(--muted-foreground)', cursor: 'pointer', padding: 3 }}
                          >
                            {showKey ? '🙈' : '👁'}
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                </div>

                <p className="mb-2" style={{ fontSize: 12.5, color: 'var(--muted-foreground)' }}><b style={{ color: 'var(--foreground)' }}>模型列表</b> <span style={{ opacity: .75 }}>· 勾选启用的模型随保存写入配置，未勾选保留为停用</span></p>
                <div className="rounded-lg" style={{ border: '1px solid var(--border)', overflow: 'hidden', marginBottom: 10 }}>
                  {selModels.length === 0 && <p style={{ margin: 0, padding: 12, fontSize: 12.5, color: 'var(--muted-foreground)' }}>暂无模型，使用下方「添加模型」加入。</p>}
                  {selModels.map((m) => (
                    <div key={m.model} className="flex items-center gap-2.5 px-3 py-2" style={{ borderBottom: '1px solid color-mix(in srgb, var(--border) 55%, transparent)', fontSize: 13 }}>
                      {/* 开关 */}
                      <button onClick={() => toggleModel(m.model)} title={m.enabled ? '停用' : '启用'} style={{ width: 34, height: 18, borderRadius: 9, border: 'none', cursor: 'pointer', position: 'relative', background: m.enabled ? 'var(--primary)' : 'color-mix(in srgb, var(--muted-foreground) 35%, transparent)', flexShrink: 0, transition: 'background .15s' }}>
                        <span style={{ position: 'absolute', top: 2, left: m.enabled ? 18 : 2, width: 14, height: 14, borderRadius: 7, background: '#fff', transition: 'left .15s' }} />
                      </button>
                      <code style={{ flex: 1, color: 'var(--foreground)', fontSize: 12.5 }}>{m.model}</code>
                      {!!m.context && (
                        <span style={{ fontSize: 10, color: 'var(--primary)', background: 'color-mix(in srgb, var(--primary) 10%, transparent)', padding: '2px 6px', borderRadius: 4, flexShrink: 0, fontWeight: 600, letterSpacing: 0.3 }}>
                          {m.context >= 1000 ? `${Math.round(m.context / 1000)}K` : m.context}
                        </span>
                      )}
                      {/* 连通性测试 */}
                      <button onClick={() => testModel(m)} disabled={testing === m.model} title="连通性测试" className="flex items-center shrink-0" style={{ border: '1px solid var(--border)', background: 'transparent', color: 'var(--muted-foreground)', cursor: 'pointer', borderRadius: 5, padding: 3 }}>
                        {testing === m.model ? <Loader2 size={12} className="animate-spin" /> : <Activity size={12} />}
                      </button>
                      {testResult?.model === m.model && (
                        <span className="shrink-0" title={testResult.msg} style={{ fontSize: 13, color: testResult.ok ? '#22c55e' : '#ef4444', cursor: 'help', fontWeight: 700 }}>{testResult.ok ? '✓' : '✗'}</span>
                      )}
                      {/* 编辑 */}
                      <button onClick={() => openEdit(m)} title="编辑模型配置" className="shrink-0" style={{ border: 'none', background: 'transparent', color: 'var(--muted-foreground)', cursor: 'pointer', padding: 2 }}><Settings2 size={13} /></button>
                      {/* 移除 */}
                      <button onClick={() => removeModel(m.model)} title="移除（保存后置为停用）" className="shrink-0" style={{ border: 'none', background: 'transparent', color: 'var(--muted-foreground)', cursor: 'pointer', padding: 2 }}><X size={13} /></button>
                    </div>
                  ))}
                </div>

                <div className="flex items-center gap-2 mb-5">
                  <input value={addModel} onChange={(e) => setAddModel(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && addModelRow()} placeholder="添加模型名，如 gpt-4-turbo" className="flex-1 rounded-lg px-3 py-2 text-[13px]" style={{ border: '1px solid var(--border)', background: 'var(--background)', color: 'var(--foreground)', outline: 'none' }} />
                  <button onClick={addModelRow} className="px-3 py-2 rounded-lg text-[13px]" style={{ border: '1px solid var(--border)', color: 'var(--foreground)' }}>添加模型</button>
                  <button onClick={fetchModels} disabled={fetching} className="px-3 py-2 rounded-lg text-[13px]" style={{ border: '1px solid var(--primary)', color: 'var(--primary)', background: 'transparent', cursor: fetching ? 'not-allowed' : 'pointer', opacity: fetching ? .6 : 1 }}>
                    {fetching ? '获取中…' : '获取模型列表'}
                  </button>
                </div>

                <div className="flex justify-end gap-2">
                  <button onClick={saveDetail} className="px-4 py-2 rounded-lg text-sm font-medium" style={{ background: 'var(--primary)', color: 'var(--primary-foreground)' }}>保存配置</button>
                </div>
              </div>
            ) : (
              <div className="rounded-xl border" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)', padding: 40, textAlign: 'center' }}>
                <KeyRound size={28} style={{ color: 'var(--muted-foreground)', marginBottom: 10, opacity: .6 }} />
                <p style={{ margin: 0, fontSize: 14, color: 'var(--muted-foreground)' }}>点击左侧供应商，配置 Base URL / API Key 并勾选要启用的模型</p>
              </div>
            )}
          </div>
        </div>

        {/* 添加供应商面板 */}
        {addOpen && (
          <div onClick={() => { setAddOpen(false); setCOpen(false); }} className="fixed inset-0 z-50 flex items-center justify-center" style={{ backgroundColor: 'rgba(0,0,0,.45)', backdropFilter: 'blur(2px)' }}>
            <div onClick={(e) => e.stopPropagation()} className="rounded-xl shadow-2xl border p-5 w-[520px] max-h-[80vh] overflow-auto" style={{ backgroundColor: 'var(--card)', borderColor: 'var(--border)' }}>
              <div className="flex items-center mb-4">
                <h3 className="text-base font-semibold m-0" style={{ color: 'var(--foreground)' }}>添加供应商</h3>
                <button onClick={() => { setAddOpen(false); setCOpen(false); }} className="ml-auto" style={{ border: 'none', background: 'transparent', color: 'var(--muted-foreground)', cursor: 'pointer' }}><X size={16} /></button>
              </div>
              {!cOpen ? (
                <>
                  <p className="mb-2 text-[12px]" style={{ color: 'var(--muted-foreground)' }}>选择预设供应商（点击即进入配置），或创建自定义供应商</p>
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6, marginBottom: 12 }}>
                    {VENDOR_PRESETS.map((v) => (
                      <div key={v.provider} onClick={() => addPreset(v)} className="flex items-center gap-2 px-3 py-2 rounded-lg cursor-pointer" style={{ border: '1px solid var(--border)' }}>
                        <span className="w-6 h-6 rounded flex items-center justify-center text-white text-[11px] font-bold shrink-0" style={{ backgroundColor: v.color }}>{v.badge}</span>
                        <span style={{ fontSize: 12.5, color: 'var(--foreground)' }}>{v.label}</span>
                      </div>
                    ))}
                  </div>
                  <button onClick={() => setCOpen(true)} className="w-full py-2 rounded-lg text-[13px] font-medium" style={{ border: '1px dashed var(--border)', color: 'var(--primary)' }}>＋ 创建自定义供应商</button>
                </>
              ) : (
                <div>
                  <p className="mb-3 text-[12px]" style={{ color: 'var(--muted-foreground)' }}>创建自定义供应商（OpenAI 兼容接口，支持 GLM / 通义 / Moonshot 等）</p>
                  <div className="mb-3">
                    <label className="block text-[12px] mb-1" style={{ color: 'var(--muted-foreground)' }}>供应商标识</label>
                    <input value={cProvider} onChange={(e) => setCProvider(e.target.value)} placeholder="如 my-vendor / agnes" className="w-full rounded-lg px-3 py-2 text-[13px]" style={{ border: '1px solid var(--border)', background: 'var(--background)', color: 'var(--foreground)', outline: 'none' }} />
                  </div>
                  <div className="mb-4">
                    <label className="block text-[12px] mb-1" style={{ color: 'var(--muted-foreground)' }}>Base URL</label>
                    <input value={cBase} onChange={(e) => setCBase(e.target.value)} placeholder="https://api.example.com/v1" className="w-full rounded-lg px-3 py-2 text-[13px]" style={{ border: '1px solid var(--border)', background: 'var(--background)', color: 'var(--foreground)', outline: 'none' }} />
                  </div>
                  <div className="flex justify-end gap-2">
                    <button onClick={() => setCOpen(false)} className="px-3 py-1.5 rounded-lg text-[13px]" style={{ border: '1px solid var(--border)', color: 'var(--foreground)' }}>返回</button>
                    <button onClick={() => {
                      const name = cProvider.trim().replace(/\s+/g, '-');
                      if (!name) { setError('供应商标识必填'); return; }
                      if (creds.some((c) => c.provider === name) || VENDOR_PRESETS.some((v) => v.provider === name)) { setError(`供应商「${name}」已存在，请换一个标识`); return; }
                      openProvider(name, cBase.trim());
                    }} className="px-3 py-1.5 rounded-lg text-[13px] font-medium" style={{ background: 'var(--primary)', color: 'var(--primary-foreground)' }}>创建并配置</button>
                  </div>
                </div>
              )}
            </div>
          </div>
        )}

        {/* 编辑模型配置弹窗 */}
        {editModel && editDraft && (
          <div onClick={() => { setEditModel(null); setEditDraft(null); }} className="fixed inset-0 z-50 flex items-center justify-center" style={{ backgroundColor: 'rgba(0,0,0,.45)', backdropFilter: 'blur(2px)' }}>
            <div onClick={(e) => e.stopPropagation()} className="rounded-xl shadow-2xl border p-5 w-[480px] max-h-[85vh] overflow-auto" style={{ backgroundColor: 'var(--card)', borderColor: 'var(--border)' }}>
              <div className="flex items-center mb-4">
                <h3 className="text-base font-semibold m-0" style={{ color: 'var(--foreground)' }}>编辑模型配置</h3>
                <button onClick={() => { setEditModel(null); setEditDraft(null); }} className="ml-auto" style={{ border: 'none', background: 'transparent', color: 'var(--muted-foreground)', cursor: 'pointer' }}><X size={16} /></button>
              </div>
              <div className="mb-3">
                <label className="block text-[12px] mb-1" style={{ color: 'var(--muted-foreground)' }}>模型名</label>
                <input value={editDraft.model} onChange={(e) => setEditDraft({ ...editDraft, model: e.target.value })} className="w-full rounded-lg px-3 py-2 text-[13px]" style={{ border: '1px solid var(--border)', background: 'var(--background)', color: 'var(--foreground)', outline: 'none' }} />
              </div>
              <div className="mb-3">
                <label className="block text-[12px] mb-1" style={{ color: 'var(--muted-foreground)' }}>Base URL</label>
                <input value={editDraft.base} onChange={(e) => setEditDraft({ ...editDraft, base: e.target.value })} className="w-full rounded-lg px-3 py-2 text-[13px]" style={{ border: '1px solid var(--border)', background: 'var(--background)', color: 'var(--foreground)', outline: 'none' }} />
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }} className="mb-3">
                <div>
                  <label className="block text-[12px] mb-1" style={{ color: 'var(--muted-foreground)' }}>上下文窗口</label>
                  <input type="number" value={editDraft.context ?? ''} onChange={(e) => setEditDraft({ ...editDraft, context: e.target.value ? Number(e.target.value) : undefined })} placeholder="如 128000" className="w-full rounded-lg px-3 py-2 text-[13px]" style={{ border: '1px solid var(--border)', background: 'var(--background)', color: 'var(--foreground)', outline: 'none' }} />
                </div>
                <div>
                  <label className="block text-[12px] mb-1" style={{ color: 'var(--muted-foreground)' }}>最大输出 Token</label>
                  <input type="number" value={editDraft.maxToken ?? ''} onChange={(e) => setEditDraft({ ...editDraft, maxToken: e.target.value ? Number(e.target.value) : undefined })} placeholder="如 4096" className="w-full rounded-lg px-3 py-2 text-[13px]" style={{ border: '1px solid var(--border)', background: 'var(--background)', color: 'var(--foreground)', outline: 'none' }} />
                </div>
              </div>
              <div className="mb-3">
                <label className="block text-[12px] mb-1" style={{ color: 'var(--muted-foreground)' }}>输入类型</label>
                <div style={{ display: 'flex', gap: 16, fontSize: 13 }}>
                  {[['文本', 'text'], ['图片', 'image'], ['视频', 'video'], ['PDF', 'pdf']].map(([t, k]) => {
                    const list = editDraft.inputTypes || [];
                    const on = list.includes(k);
                    return (
                      <label key={k} className="flex items-center gap-1.5" style={{ color: 'var(--foreground)' }}>
                        <input type="checkbox" checked={on} onChange={() => setEditDraft({ ...editDraft, inputTypes: on ? list.filter((x) => x !== k) : [...list, k] })} />
                        {t}
                      </label>
                    );
                  })}
                </div>
              </div>
              <div className="mb-4">
                <label className="block text-[12px] mb-1" style={{ color: 'var(--muted-foreground)' }}>模型能力</label>
                <div style={{ display: 'flex', gap: 16, fontSize: 13 }}>
                  {[['结构化输出', 'structured'], ['原生联网搜索', 'web'], ['对话中系统消息', 'system']].map(([t, k]) => {
                    const list = editDraft.caps || [];
                    const on = list.includes(k);
                    return (
                      <label key={k} className="flex items-center gap-1.5" style={{ color: 'var(--foreground)' }}>
                        <input type="checkbox" checked={on} onChange={() => setEditDraft({ ...editDraft, caps: on ? list.filter((x) => x !== k) : [...list, k] })} />
                        {t}
                      </label>
                    );
                  })}
                </div>
              </div>
              <div className="flex justify-end gap-2">
                <button onClick={() => { setEditModel(null); setEditDraft(null); }} className="px-4 py-2 rounded-lg text-sm" style={{ border: '1px solid var(--border)', color: 'var(--foreground)' }}>取消</button>
                <button onClick={saveEdit} className="px-4 py-2 rounded-lg text-sm font-medium" style={{ background: 'var(--primary)', color: 'var(--primary-foreground)' }}>保存</button>
              </div>
            </div>
          </div>
        )}

        {/* 重命名供应商弹窗 */}
        {renameOpen && sel && (
          <div onClick={() => setRenameOpen(false)} className="fixed inset-0 z-50 flex items-center justify-center" style={{ backgroundColor: 'rgba(0,0,0,.45)', backdropFilter: 'blur(2px)' }}>
            <div onClick={(e) => e.stopPropagation()} className="rounded-xl shadow-2xl border p-5 w-[380px]" style={{ backgroundColor: 'var(--card)', borderColor: 'var(--border)' }}>
              <h3 className="text-base font-semibold m-0 mb-4" style={{ color: 'var(--foreground)' }}>重命名供应商</h3>
              <div className="mb-4">
                <label className="block text-[12px] mb-1" style={{ color: 'var(--muted-foreground)' }}>新的供应商标识</label>
                <input value={renameVal} onChange={(e) => setRenameVal(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && renameProvider()} placeholder="如 my-vendor" className="w-full rounded-lg px-3 py-2 text-[13px]" style={{ border: '1px solid var(--border)', background: 'var(--background)', color: 'var(--foreground)', outline: 'none' }} />
              </div>
              <div className="flex justify-end gap-2">
                <button onClick={() => setRenameOpen(false)} className="px-4 py-2 rounded-lg text-sm" style={{ border: '1px solid var(--border)', color: 'var(--foreground)' }}>取消</button>
                <button onClick={renameProvider} className="px-4 py-2 rounded-lg text-sm font-medium" style={{ background: 'var(--primary)', color: 'var(--primary-foreground)' }}>确认重命名</button>
              </div>
            </div>
          </div>
        )}

        {/* 删除供应商确认弹窗 */}
        {delOpen && sel && (
          <div onClick={() => setDelOpen(false)} className="fixed inset-0 z-50 flex items-center justify-center" style={{ backgroundColor: 'rgba(0,0,0,.45)', backdropFilter: 'blur(2px)' }}>
            <div onClick={(e) => e.stopPropagation()} className="rounded-xl shadow-2xl border p-5 w-[400px]" style={{ backgroundColor: 'var(--card)', borderColor: 'var(--border)' }}>
              <h3 className="text-base font-semibold m-0 mb-2" style={{ color: 'var(--foreground)' }}>删除供应商</h3>
              <p className="mb-4 text-[13px]" style={{ color: 'var(--muted-foreground)', lineHeight: 1.7 }}>
                确定删除供应商「{sel}」？该供应商下 {creds.filter((c) => c.provider === sel).length} 个模型配置将被移除，角色映射中的相关引用将重置为「自动调度」。
              </p>
              <div className="flex justify-end gap-2">
                <button onClick={() => setDelOpen(false)} className="px-4 py-2 rounded-lg text-sm" style={{ border: '1px solid var(--border)', color: 'var(--foreground)' }}>取消</button>
                <button onClick={deleteProvider} className="px-4 py-2 rounded-lg text-sm font-medium" style={{ background: '#ef4444', color: '#fff' }}>确认删除</button>
              </div>
            </div>
          </div>
        )}

        {/* 获取模型列表弹窗 */}
        {showFetched && (
          <div onClick={() => setShowFetched(false)} className="fixed inset-0 z-50 flex items-center justify-center" style={{ backgroundColor: 'rgba(0,0,0,.45)', backdropFilter: 'blur(2px)' }}>
            <div onClick={(e) => e.stopPropagation()} className="rounded-xl shadow-2xl border w-[520px] max-h-[70vh] flex flex-col" style={{ backgroundColor: 'var(--card)', borderColor: 'var(--border)' }}>
              <div className="p-4 border-b" style={{ borderColor: 'var(--border)' }}>
                <h3 className="text-base font-semibold m-0" style={{ color: 'var(--foreground)' }}>可用模型（{fetchedModels.length}）</h3>
                <p className="text-[12px] m-1 mt-1" style={{ color: 'var(--muted-foreground)' }}>勾选要添加的模型，已自动过滤嵌入/审核类</p>
                <div className="flex gap-2 mt-2">
                  <input
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="搜索模型名…"
                    className="flex-1 rounded-lg px-3 py-2 text-[13px]"
                    style={{ border: '1px solid var(--border)', background: 'var(--background)', color: 'var(--foreground)', outline: 'none' }}
                  />
                  <label className="flex items-center gap-1.5 text-[12px] cursor-pointer whitespace-nowrap" style={{ color: 'var(--muted-foreground)' }}>
                    <input type="checkbox" checked={textOnlyFilter} onChange={(e) => setTextOnlyFilter(e.target.checked)} />
                    仅文本生成
                  </label>
                </div>
              </div>
              <div className="flex-1 overflow-y-auto p-2">
                {fetchedModels
                  .filter((m) => textOnlyFilter && /embed|guard|moderation|rerank|image|vision|vl|audio|tts|whisper/i.test(m) ? false : true)
                  .filter((m) => m.toLowerCase().includes(searchQuery.toLowerCase()))
                  .map((m) => (
                  <label key={m} className="flex items-center gap-2 px-3 py-2 cursor-pointer rounded" style={{ fontSize: 13, color: 'var(--foreground)' }}>
                    <input type="checkbox" checked={selectedFetched.has(m)} onChange={() => {
                      const next = new Set(selectedFetched);
                      if (next.has(m)) next.delete(m); else next.add(m);
                      setSelectedFetched(next);
                    }} />
                    <code style={{ fontSize: 12.5 }}>{m}</code>
                  </label>
                ))}
                {fetchedModels
                  .filter((m) => textOnlyFilter && /embed|guard|moderation|rerank|image|vision|vl|audio|tts|whisper/i.test(m) ? false : true)
                  .filter((m) => m.toLowerCase().includes(searchQuery.toLowerCase())).length === 0 && (
                  <p style={{ padding: 20, textAlign: 'center', color: 'var(--muted-foreground)', fontSize: 13 }}>
                    {searchQuery ? '未找到匹配的模型' : '未获取到模型'}
                  </p>
                )}
              </div>
              <div className="p-3 border-t flex justify-end gap-2" style={{ borderColor: 'var(--border)' }}>
                <button onClick={() => setShowFetched(false)} className="px-4 py-2 rounded-lg text-sm" style={{ border: '1px solid var(--border)', color: 'var(--foreground)' }}>取消</button>
                <button onClick={addSelectedFetched} disabled={selectedFetched.size === 0} className="px-4 py-2 rounded-lg text-sm font-medium" style={{ background: 'var(--primary)', color: 'var(--primary-foreground)', opacity: selectedFetched.size === 0 ? .6 : 1 }}>
                  添加选中（{selectedFetched.size}）
                </button>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
