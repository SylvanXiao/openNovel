'use client';

import { useEffect, useState, useCallback } from 'react';
import { api } from '@/lib/api';
import { PlatformSidebar } from '@/components/layout/PlatformSidebar';
import { Cpu, Plus, RefreshCw, Check, Shield, AlertTriangle, KeyRound, Server, Gauge } from 'lucide-react';

type VendorPreset = { provider: string; label: string; badge: string; color: string; desc: string; region: 'cn' | 'intl'; baseUrl: string; isDefault?: boolean };

const VENDOR_PRESETS: VendorPreset[] = [
  // 国际
  { provider: 'openai', label: 'OpenAI', badge: 'OA', color: '#3A4A63', desc: 'gpt-4o / gpt-4o-mini', region: 'intl', baseUrl: 'https://api.openai.com/v1' },
  { provider: 'anthropic', label: 'Anthropic Claude', badge: 'CL', color: '#B77A16', desc: 'claude-3-5-sonnet-latest', region: 'intl', baseUrl: 'https://api.anthropic.com/v1' },
  { provider: 'gemini', label: 'Google Gemini', badge: 'GM', color: '#5B4BD1', desc: 'gemini-2.5-flash / gemini-2.0-flash', region: 'intl', baseUrl: 'https://generativelanguage.googleapis.com/v1beta/openai' },
  { provider: 'mistral', label: 'Mistral', badge: 'MS', color: '#D97706', desc: 'mistral-large-latest / mistral-medium', region: 'intl', baseUrl: 'https://api.mistral.ai/v1' },
  { provider: 'xai', label: 'xAI Grok', badge: 'GR', color: '#1F2937', desc: 'grok-2-latest / grok-2-mini', region: 'intl', baseUrl: 'https://api.x.ai/v1' },
  { provider: 'perplexity', label: 'Perplexity', badge: 'PX', color: '#0E7490', desc: 'sonar-pro / sonar', region: 'intl', baseUrl: 'https://api.perplexity.ai' },
  // 国内
  { provider: 'deepseek', label: 'DeepSeek', badge: 'DS', color: '#2E6B63', desc: 'deepseek-chat / deepseek-reasoner', region: 'cn', baseUrl: 'https://api.deepseek.com/v1', isDefault: true },
  { provider: 'tencent', label: '腾讯云 · 混元 / DeepSeek', badge: 'TC', color: '#1B6B8A', desc: 'deepseek-v4-pro / hunyuan-lite（TokenHub）', region: 'cn', baseUrl: 'https://tokenhub.tencentmaas.com/v1' },
  { provider: 'aliyun', label: '阿里云 · 通义千问', badge: 'QY', color: '#C2410C', desc: 'qwen-plus / qwen-turbo（DashScope 兼容）', region: 'cn', baseUrl: 'https://dashscope.aliyuncs.com/compatible-mode/v1' },
  { provider: 'zhipu', label: '智谱 GLM', badge: 'GL', color: '#4D5AA8', desc: 'glm-4-plus / glm-4-flash', region: 'cn', baseUrl: 'https://open.bigmodel.cn/api/paas/v4' },
  { provider: 'moonshot', label: '月之暗面 Kimi', badge: 'KM', color: '#7C3AED', desc: 'moonshot-v1-8k / kimi-k2', region: 'cn', baseUrl: 'https://api.moonshot.cn/v1' },
  { provider: 'baidu', label: '百度 · 文心 ERNIE', badge: 'BD', color: '#1661B5', desc: 'ernie-4.0-8k / ernie-speed', region: 'cn', baseUrl: 'https://qianfan.baidubce.com/v2' },
  { provider: 'iflytek', label: '讯飞星火', badge: 'XF', color: '#B91C1C', desc: 'spark-pro / spark-lite', region: 'cn', baseUrl: 'https://spark-api-open.xf-yun.com/v1' },
  { provider: 'volcengine', label: '字节豆包 · 火山方舟', badge: 'DB', color: '#334155', desc: 'doubao-1.5-pro-32k', region: 'cn', baseUrl: 'https://ark.cn-beijing.volces.com/api/v3' },
  { provider: 'minimax', label: 'MiniMax 海螺', badge: 'MX', color: '#0F766E', desc: 'MiniMax-Text-01', region: 'cn', baseUrl: 'https://api.minimax.chat/v1' },
  { provider: '01ai', label: '零一万物 Yi', badge: 'YI', color: '#5F6B1F', desc: 'yi-lightning / yi-large', region: 'cn', baseUrl: 'https://api.lingyiwanwu.com/v1' },
];

const ROLES = ['世建', '情策', '人设', '笔墨', '校审', '科渊', '史料'];
const ROLE_DESC: Record<string, string> = {
  世建: '世界观架构师', 情策: '剧情策划师', 人设: '角色设计师', 笔墨: '主笔作家',
  校审: '编辑校对', 科渊: '科学顾问', 史料: '历史顾问',
};

type Cred = { provider: string; model_name: string; api_key?: string; base_url?: string; status?: string; proxy?: string };

function maskKey(k?: string) {
  if (!k) return '';
  if (k.trim().startsWith('${')) return '环境变量注入';
  return k.length > 10 ? `${k.slice(0, 8)}••••${k.slice(-4)}` : '••••••';
}

// 真实 Key：非空且不以 ${ 开头（环境变量注入不算界面已配置）
function hasRealKey(c: Cred) {
  return !!c.api_key && !c.api_key.trim().startsWith('${');
}

export default function ModelsPage() {
  const [creds, setCreds] = useState<Cred[]>([]);
  const [roleMap, setRoleMap] = useState<Record<string, string>>({});
  const [avail, setAvail] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [addOpen, setAddOpen] = useState(false);
  const [savingRole, setSavingRole] = useState<string | null>(null);

  // 添加供应商表单
  const [fProvider, setFProvider] = useState('openai');
  const [fName, setFName] = useState('');
  const [fBase, setFBase] = useState('');
  const [fKey, setFKey] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const r = await api.getModelConfig();
      if (!r.success) { setError(r.error || '加载失败'); return; }
      setCreds(r.credentials || []);
      setRoleMap(r.role_mapping || {});
      setAvail(r.available_models || []);
    } catch (e: any) {
      setError(e.message || '加载失败（请确认后端 8003 已启动并已登录）');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const providers = [...new Set(creds.map((c) => c.provider))];
  const activeCount = creds.filter((c) => (c.status === 'active') && hasRealKey(c)).length;
  const customCount = creds.filter((c) => !VENDOR_PRESETS.some((o) => o.provider === c.provider)).length;

  const saveCred = async () => {
    if (!fName.trim() || !fKey.trim()) { setError('模型名称与 API Key 必填'); return; }
    const next: Cred[] = [...creds.filter((c) => !(c.provider === fProvider && c.model_name === fName.trim())),
      { provider: fProvider, model_name: fName.trim(), api_key: fKey.trim(), base_url: fBase.trim() || undefined, status: 'active' }];
    try {
      const r = await api.updateModelConfig(next, roleMap);
      if (!r.success) { setError(r.error || '保存失败'); return; }
      setMsg('配置已保存，模型管理器已重载');
      setAddOpen(false);
      setFName(''); setFBase(''); setFKey('');
      await load();
    } catch (e: any) { setError(e.message || '保存失败'); }
  };

  const saveRole = async (role: string, model: string) => {
    setSavingRole(role);
    setError(null);
    try {
      const r = await api.setAgentModel(role, model);
      if (!r.success) { setError(r.error || '更新失败'); return; }
      setRoleMap((m) => ({ ...m, [role]: model }));
      setMsg(`角色「${role}」已切换至 ${model}`);
    } catch (e: any) { setError(e.message || '更新失败'); } finally {
      setSavingRole(null);
    }
  };

  const vendorCard = (p: VendorPreset) => {
    const { provider, label, badge, color, desc, isDefault } = p;
    const items = creds.filter((c) => c.provider === provider);
    const enabled = items.some((c) => c.status === 'active' && hasRealKey(c));
    return (
      <div className="rounded-xl border p-4" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <span className="w-9 h-9 rounded-lg flex items-center justify-center text-white font-bold" style={{ backgroundColor: color }}>{badge}</span>
          <div className="flex-1 min-w-0">
            <b style={{ fontSize: 14 }}>{label}</b>
            <p style={{ margin: 0, fontSize: 11.5, color: 'var(--muted-foreground)' }}>{desc}</p>
          </div>
          {enabled ? (
            <span className="text-[11px] px-2 py-0.5 rounded" style={{ background: 'color-mix(in srgb, #22c55e 14%, transparent)', color: '#22c55e' }}>已启用</span>
          ) : isDefault ? (
            <span className="text-[11px] px-2 py-0.5 rounded" style={{ background: 'color-mix(in srgb, var(--primary) 14%, transparent)', color: 'var(--primary)' }}>官方默认</span>
          ) : (
            <span className="text-[11px] px-2 py-0.5 rounded" style={{ background: 'color-mix(in srgb, #f59e0b 14%, transparent)', color: '#f59e0b' }}>未启用</span>
          )}
        </div>
        <div className="mt-3 space-y-1.5">
          {items.length === 0 && <p style={{ fontSize: 12, color: 'var(--muted-foreground)' }}>未启用 · 不可直接编辑，需在「添加供应商」中填入 API Key</p>}
          {items.map((c) => (
            <div key={c.model_name} style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12.5 }}>
              <i className="w-2 h-2 rounded-full shrink-0" style={{ background: c.status === 'active' && hasRealKey(c) ? '#22c55e' : '#d1d5db' }} />
              <code style={{ flex: 1, color: 'var(--foreground)', fontSize: 12 }}>{c.model_name}</code>
              <span
                className="flex items-center gap-1"
                title={!hasRealKey(c) && c.api_key?.trim().startsWith('${') ? 'Key 为环境变量引用（${变量名}），运行时从环境变量 / 后端 .env 读取，不落盘配置文件。若想在模型配置界面直接输入真实 Key：删除 ${} 占位符，在「添加供应商」中重新填真实 Key 保存。' : ''}
                style={{ color: 'var(--muted-foreground)', fontSize: 11 }}
              ><KeyRound size={11} />{maskKey(c.api_key)}</span>
              <span style={{ color: 'var(--muted-foreground)', fontSize: 10.5, maxWidth: 130, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{c.base_url || ''}</span>
            </div>
          ))}
        </div>
      </div>
    );
  };

  return (
    <div className="flex" style={{ backgroundColor: 'var(--background)', color: 'var(--foreground)', minHeight: '100vh' }}>
      <PlatformSidebar />
      <main className="flex-1 min-w-0" style={{ maxWidth: 1100, margin: '0 auto', padding: '24px 20px 48px' }}>
        <header style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 18 }}>
          <Cpu size={24} style={{ color: 'var(--primary)' }} />
          <div>
            <h1 style={{ fontSize: 20, fontWeight: 700, margin: 0 }}>模型设置</h1>
            <p style={{ margin: '2px 0 0', color: 'var(--muted-foreground)', fontSize: 12.5 }}>
              管理模型供应商，配置后可在对话与任务中按场景选择使用 · 纯模型管理，不含其他功能
            </p>
          </div>
          <button onClick={() => setAddOpen(true)} className="ml-auto flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-[13px] font-medium text-[var(--primary-foreground)]" style={{ backgroundColor: 'var(--primary)' }}>
            <Plus size={14} /> 添加供应商
          </button>
        </header>

        {error && <p style={{ color: '#ef4444', background: 'color-mix(in srgb, #ef4444 10%, transparent)', padding: 10, borderRadius: 8, fontSize: 13, marginBottom: 14 }}>{error}</p>}
        {msg && <p style={{ color: '#22c55e', background: 'color-mix(in srgb, #22c55e 10%, transparent)', padding: 10, borderRadius: 8, fontSize: 13, marginBottom: 14 }}>{msg}</p>}
        {loading && <p style={{ color: 'var(--muted-foreground)', fontSize: 13 }}>加载中…</p>}

        {/* KPI */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12, marginBottom: 20 }}>
          {[
            { k: '池内模型', v: `${avail.length}`, foot: `${providers.length} 家供应商` },
            { k: '已启用', v: `${activeCount}`, foot: 'Key 有效 · 状态 active' },
            { k: '角色映射', v: `${Object.keys(roleMap).length}/7`, foot: '伙伴角色均已指定模型' },
            { k: '自定义接入', v: `${customCount}`, foot: 'OpenAI 兼容接口' },
          ].map((x) => (
            <div key={x.k} className="rounded-xl border p-4" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
              <p style={{ margin: 0, fontSize: 12, color: 'var(--muted-foreground)' }}>{x.k}</p>
              <p style={{ margin: '6px 0 2px', fontSize: 26, fontWeight: 700, color: 'var(--primary)' }}>{x.v}</p>
              <p style={{ margin: 0, fontSize: 11, color: 'var(--muted-foreground)' }}>{x.foot}</p>
            </div>
          ))}
        </div>

        {/* 预设供应商 */}
        <p className="mb-2 text-[13px]" style={{ color: 'var(--muted-foreground)' }}><b style={{ color: 'var(--foreground)' }}>国内供应商</b><span className="ml-2">平台预置 · 填入 API Key 即启用（Base URL 已预填，可改）</span></p>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: 12, marginBottom: 16 }}>
          {VENDOR_PRESETS.filter((o) => o.region === 'cn').map((o) => <div key={o.provider}>{vendorCard(o)}</div>)}
        </div>
        <p className="mb-2 text-[13px]" style={{ color: 'var(--muted-foreground)' }}><b style={{ color: 'var(--foreground)' }}>国际供应商</b><span className="ml-2">需可直连 / 代理访问对应 API</span></p>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: 12, marginBottom: 20 }}>
          {VENDOR_PRESETS.filter((o) => o.region === 'intl').map((o) => <div key={o.provider}>{vendorCard(o)}</div>)}
        </div>

        {/* 自定义供应商 */}
        <p className="mb-2 text-[13px]" style={{ color: 'var(--muted-foreground)' }}><b style={{ color: 'var(--foreground)' }}>自定义供应商</b><span className="ml-2">OpenAI 兼容接口 · 支持 GLM / 通义 / Moonshot 等</span></p>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: 12, marginBottom: 24 }}>
          {creds.filter((c) => !VENDOR_PRESETS.some((o) => o.provider === c.provider)).length === 0 && (
            <div className="rounded-xl border p-4" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <span className="w-9 h-9 rounded-lg flex items-center justify-center text-white font-bold" style={{ backgroundColor: '#7C7262' }}>＋</span>
                <div className="flex-1">
                  <b style={{ fontSize: 14 }}>自定义接入</b>
                  <p style={{ margin: 0, fontSize: 11.5, color: 'var(--muted-foreground)' }}>OpenAI 兼容接口 · 手动指定 Base URL</p>
                </div>
                <button onClick={() => setAddOpen(true)} className="px-3 py-1.5 rounded-lg text-[12.5px]" style={{ border: '1px solid var(--border)' }}>添加</button>
              </div>
            </div>
          )}
          {creds.filter((c) => !VENDOR_PRESETS.some((o) => o.provider === c.provider)).map((c) => (
            <div key={c.model_name} className="rounded-xl border p-4" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <span className="w-9 h-9 rounded-lg flex items-center justify-center text-white font-bold" style={{ backgroundColor: '#7C7262' }}>＋</span>
                <div className="flex-1 min-w-0">
                  <b style={{ fontSize: 14 }}>{c.provider}</b>
                  <code style={{ fontSize: 11.5, color: 'var(--muted-foreground)' }}>{c.model_name}</code>
                </div>
                <span className="text-[11px] px-2 py-0.5 rounded" style={{ background: c.status === 'active' && c.api_key ? 'color-mix(in srgb, #22c55e 14%, transparent)' : 'color-mix(in srgb, #f59e0b 14%, transparent)', color: c.status === 'active' && c.api_key ? '#22c55e' : '#f59e0b' }}>{c.status === 'active' && c.api_key ? '已启用' : '未启用'}</span>
              </div>
              <p className="mt-2 flex items-center gap-1.5" style={{ fontSize: 11, color: 'var(--muted-foreground)' }}>
                <KeyRound size={11} />{maskKey(c.api_key)} <Server size={11} style={{ marginLeft: 8 }} />{c.base_url || '—'}
              </p>
            </div>
          ))}
        </div>

        {/* 角色模型映射 */}
        <div className="rounded-xl border p-4 mb-6" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
          <div style={{ display: 'flex', alignItems: 'center', marginBottom: 12 }}>
            <p style={{ margin: 0, fontSize: 13 }}><b>伙伴角色 → 模型</b><span className="ml-2" style={{ color: 'var(--muted-foreground)' }}>指定后任务按角色调用对应模型；留「自动调度」由平台按场景选择</span></p>
            <span className="ml-auto flex items-center gap-1 text-[11px]" style={{ color: 'var(--muted-foreground)' }}><Gauge size={12} /> 调度：手动指定 → 项目级覆盖 → 场景模型 → 任务类型映射 → 池优先级</span>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: 10 }}>
            {ROLES.map((role) => (
              <div key={role} className="rounded-lg px-3 py-2.5" style={{ border: '1px solid var(--border)' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <span className="w-6 h-6 rounded-full flex items-center justify-center text-[11px] font-semibold text-white" style={{ backgroundColor: 'var(--primary)' }}>{role.slice(0, 1)}</span>
                  <div className="flex-1 min-w-0">
                    <b style={{ fontSize: 13 }}>{role}</b>
                    <span className="block text-[11px]" style={{ color: 'var(--muted-foreground)' }}>{ROLE_DESC[role]}</span>
                  </div>
                  <select
                    value={roleMap[role] || '自动调度'}
                    disabled={savingRole === role}
                    onChange={(e) => saveRole(role, e.target.value)}
                    className="rounded-md px-2 py-1 text-[12px]"
                    style={{ border: '1px solid var(--border)', background: 'var(--background)', color: 'var(--foreground)', outline: 'none', maxWidth: 150 }}
                  >
                    <option value="自动调度">⚙ 自动调度</option>
                    {avail.map((m) => <option key={m} value={m}>{m}</option>)}
                  </select>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* 自动调度策略 + 优先级链 */}
        <div className="rounded-xl border p-4 mb-6" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
          <h3 className="text-[14px] font-semibold mb-3 flex items-center gap-2"><Shield size={15} style={{ color: 'var(--primary)' }} />自动调度策略</h3>
          <div className="space-y-2 text-[13px]" style={{ color: 'var(--muted-foreground)' }}>
            <p style={{ margin: 0 }}><b style={{ color: 'var(--foreground)' }}>回退链：</b>DeepSeek-R1 → GPT-4o → Gemini-2.5 Flash → DeepSeek-V3（按场景权重排序）</p>
            <p style={{ margin: 0 }}><b style={{ color: 'var(--foreground)' }}>健康降权：</b>成功率 &lt; 99.5% 自动降权并提示停用 · 连续失败 3 次熔断 60s</p>
            <p style={{ margin: 0 }}><b style={{ color: 'var(--foreground)' }}>快照固化：</b>任务创建时固化模型快照；执行中仅「模型停用 / Key 吊销」触发回退</p>
            <p style={{ margin: 0, display: 'flex', alignItems: 'center', gap: 6 }}><AlertTriangle size={13} style={{ color: '#f59e0b' }} />当前仅 deepseek/deepseek-flash（TokenHub）可用；DeepSeek 直连余额不足、agnes 域名解析失败、OPENAI/Anthropic/Gemini 未配 Key——补 Key 后自动进入调度池</p>
          </div>
        </div>

        {/* 添加供应商弹窗 */}
        {addOpen && (
          <div onClick={() => setAddOpen(false)} className="fixed inset-0 z-50 flex items-center justify-center" style={{ backgroundColor: 'rgba(0,0,0,.45)', backdropFilter: 'blur(2px)' }}>
            <div onClick={(e) => e.stopPropagation()} className="rounded-xl shadow-2xl border p-5 w-[420px]" style={{ backgroundColor: 'var(--card)', borderColor: 'var(--border)' }}>
              <h3 className="text-base font-semibold mb-1" style={{ color: 'var(--foreground)' }}>添加供应商</h3>
              <p className="text-xs mb-4" style={{ color: 'var(--muted-foreground)' }}>OpenAI 兼容接口 · 保存后模型管理器自动重载（Key 仅存于本地配置）</p>
              <div className="space-y-3">
                <div>
                  <label className="block text-[12px] mb-1" style={{ color: 'var(--muted-foreground)' }}>供应商类型</label>
                  <select value={fProvider} onChange={(e) => { setFProvider(e.target.value); const p = VENDOR_PRESETS.find((v) => v.provider === e.target.value); setFBase(p ? p.baseUrl : ''); }} className="w-full rounded-lg px-3 py-2 text-[13px]" style={{ border: '1px solid var(--border)', background: 'var(--background)', color: 'var(--foreground)', outline: 'none' }}>
                    <option value="openai">OpenAI 兼容（自定义 Base URL）</option>
                    <optgroup label="国内供应商">
                      {VENDOR_PRESETS.filter((v) => v.region === 'cn').map((v) => <option key={v.provider} value={v.provider}>{v.label} · {v.desc}</option>)}
                    </optgroup>
                    <optgroup label="国际供应商">
                      {VENDOR_PRESETS.filter((v) => v.region === 'intl').map((v) => <option key={v.provider} value={v.provider}>{v.label} · {v.desc}</option>)}
                    </optgroup>
                  </select>
                </div>
                <div>
                  <label className="block text-[12px] mb-1" style={{ color: 'var(--muted-foreground)' }}>模型名称（如 deepseek-chat / glm-4-flash）</label>
                  <input value={fName} onChange={(e) => setFName(e.target.value)} placeholder={VENDOR_PRESETS.find((v) => v.provider === fProvider)?.desc.split(' / ')[0] || '模型标识'} className="w-full rounded-lg px-3 py-2 text-[13px]" style={{ border: '1px solid var(--border)', background: 'var(--background)', color: 'var(--foreground)', outline: 'none' }} />
                </div>
                <div>
                  <label className="block text-[12px] mb-1" style={{ color: 'var(--muted-foreground)' }}>Base URL（OpenAI 兼容端点，已按供应商预填，可改）</label>
                  <input value={fBase} onChange={(e) => setFBase(e.target.value)} placeholder="https://api.example.com/v1" className="w-full rounded-lg px-3 py-2 text-[13px]" style={{ border: '1px solid var(--border)', background: 'var(--background)', color: 'var(--foreground)', outline: 'none' }} />
                </div>
                <div>
                  <label className="block text-[12px] mb-1" style={{ color: 'var(--muted-foreground)' }}>API Key</label>
                  <input value={fKey} onChange={(e) => setFKey(e.target.value)} type="password" placeholder="sk-…" className="w-full rounded-lg px-3 py-2 text-[13px]" style={{ border: '1px solid var(--border)', background: 'var(--background)', color: 'var(--foreground)', outline: 'none' }} />
                </div>
              </div>
              <div className="flex justify-end gap-2 mt-5">
                <button onClick={() => setAddOpen(false)} className="px-4 py-2 rounded-lg text-sm" style={{ border: '1px solid var(--border)', color: 'var(--foreground)' }}>取消</button>
                <button onClick={saveCred} className="px-4 py-2 rounded-lg text-sm font-medium text-[var(--primary-foreground)]" style={{ backgroundColor: 'var(--primary)' }}>保存并重载</button>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
