'use client';

import { useEffect, useState, useCallback } from 'react';
import { api } from '@/lib/api';
import Link from 'next/link';
import { PlatformSidebar } from '@/components/layout/PlatformSidebar';
import { Feather, RefreshCw, Check, Plus, Shield, Users, Wrench, Plug, Puzzle, Trash2, GitBranch, Pause, Play } from 'lucide-react';

type Ability = {
  id: string;
  name: string;
  type: 'skill' | 'plugin' | 'mcp';
  source: string;
  stars: number;
  description: string;
  permissions?: { read?: string; write?: string; external?: string };
  runtime?: string;
  enabled?: boolean;
  installed?: boolean;
};

const TYPE_LABEL: Record<string, string> = { skill: '技能', plugin: '插件', mcp: 'MCP' };

// 伙伴头像配色（按名称取色，新增伙伴自动获得）
const AVATAR_COLORS = ['#C4633F', '#2E6B63', '#5B4BD1', '#B77A16', '#7C7262', '#B4485E', '#176C6B', '#8B5CF6', '#0E7490', '#B45309'];
const avatarColor = (name: string) => AVATAR_COLORS[[...name].reduce((s, c) => s + c.charCodeAt(0), 0) % AVATAR_COLORS.length];

// 伙伴角色 → 职责描述（新增伙伴默认按 role 派生）
const ROLE_DESC: Record<string, string> = {
  '主笔': '章节写作与结构把控', '设定': '世界观 / 人物卡 / 大纲', '审校': '一致性 / 逻辑 / 连贯',
  '文风': '风格仿写与语感一致', '伏笔': '埋设 / 回收 / 图谱', '查重': '内容去重与雷同检测', '灵感': '卡片生成 / 金句收藏',
};

export default function AbilitiesPage() {
  const [tab, setTab] = useState<'skill' | 'plugin' | 'mcp' | 'team'>('skill');
  // 支持 ?tab=team 直达伙伴 Tab（工作台「配置伙伴」入口）
  useEffect(() => {
    const t = new URLSearchParams(window.location.search).get('tab');
    if (t === 'skill' || t === 'plugin' || t === 'mcp' || t === 'team') setTab(t);
  }, []);
  const [q, setQ] = useState('');
  const [market, setMarket] = useState<Ability[]>([]);
  const [installed, setInstalled] = useState<{ skill: Ability[]; plugin: Ability[]; mcp: Ability[] }>({ skill: [], plugin: [], mcp: [] });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // ── 伙伴 / 小队（平台级，API 驱动） ──
  const [partners, setPartners] = useState<Record<string, { role: string; model: string; tier: string }>>({});
  const [squads, setSquads] = useState<Record<string, { captain: string; members: string[]; org: string[] }>>({});
  const [avail, setAvail] = useState<string[]>([]);
  const [showPartnerModal, setShowPartnerModal] = useState(false);
  const [showSquadModal, setShowSquadModal] = useState(false);
  const [orgSquad, setOrgSquad] = useState<string | null>(null);

  const loadTeam = useCallback(async () => {
    try {
      const [p, s, mc] = await Promise.all([api.listPartners(), api.listSquads(), api.getModelConfig()]);
      setPartners(p);
      setSquads(s);
      setAvail((mc.available_models || []).filter(Boolean));
    } catch (e: any) {
      setError(e.message || '伙伴库加载失败');
    }
  }, []);

  // 伙伴模型：默认自动调配（按 token 费用从低到高 + 角色能力匹配度自动选择）
  const savePartnerModel = async (name: string, model: string) => {
    try {
      await api.updatePartner(name, model);
      setPartners((prev) => ({ ...prev, [name]: { ...prev[name], model } }));
    } catch (e: any) { setError(e.message || '模型更新失败'); }
  };

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [m, i] = await Promise.all([api.marketAbilities(undefined, q || undefined), api.listInstalledAbilities()]);
      setMarket(m);
      setInstalled(i);
    } catch (e: any) {
      setError(e.message || '加载失败（请确认后端 8003 已启动并已登录）');
    } finally {
      setLoading(false);
    }
  }, [q]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => { loadTeam(); }, [loadTeam]);

  const install = async (id: string) => {
    try {
      await api.installAbility(id);
      await load();
    } catch (e: any) {
      setError(e.message || '安装失败');
    }
  };

  const uninstall = async (id: string) => {
    if (!confirm('确认卸载该能力？卸载后配置不保留，产物保留。')) return;
    try {
      await api.uninstallAbility(id);
      await load();
    } catch (e: any) {
      setError(e.message || '卸载失败');
    }
  };

  const toggleEnable = async (a: Ability) => {
    try {
      await api.enableAbility(a.id, !a.enabled);
      await load();
    } catch (e: any) {
      setError(e.message || '启停失败');
    }
  };

  const installedIds = new Set([...installed.skill, ...installed.plugin, ...installed.mcp].map((a) => a.id));
  const byType = (t: 'skill' | 'plugin' | 'mcp') => market.filter((a) => a.type === t);

  // WorkBuddy 插件登录状态（OAuth）：登录后自动作为模型备选
  const [wbStatus, setWbStatus] = useState<{ logged_in?: boolean; login_url?: string; hint?: string; vault_available?: boolean; vault_account?: { nickname?: string; uid?: string } } | null>(null);
  const [wbBusy, setWbBusy] = useState(false);
  useEffect(() => {
    api.request('/abilities/workbuddy/status').then((r: any) => setWbStatus(r)).catch(() => { /* 后端未就绪忽略 */ });
  }, []);

  // WorkBuddy 一键导入本机登录态：从 ~/.dsh/workbuddy-vault 直接读取凭据（无需网页授权）
  const workbuddyImportLocal = async () => {
    if (wbBusy) return;
    setWbBusy(true);
    setError('');
    try {
      const r: any = await api.request('/abilities/workbuddy/import-local', { method: 'POST', body: '{}', headers: { 'Content-Type': 'application/json' } });
      if (r?.logged_in) {
        const st: any = await api.request('/abilities/workbuddy/status');
        setWbStatus(st);
        await load();
        alert('✅ WorkBuddy 已通过本机登录态导入！免费模型 deepseek-v4.1-flash 已启用。');
      }
    } catch (e: any) {
      setError(e?.message || 'WorkBuddy 本机导入失败');
    } finally {
      setWbBusy(false);
    }
  };

  // WorkBuddy 授权：创建授权会话 → 打开授权页 → 轮询 complete 直到令牌落环
  const workbuddyAuthorize = async () => {
    if (wbBusy) return;
    setWbBusy(true);
    setError('');
    try {
      const sess: any = await api.request('/abilities/workbuddy/authorize', { method: 'POST' });
      const authUrl = sess?.auth_url;
      if (!authUrl) throw new Error('授权地址获取失败');
      window.open(authUrl, '_blank', 'noopener,noreferrer');
      // 轮询完成授权（最长 10 分钟）
      const deadline = Date.now() + 10 * 60 * 1000;
      for (;;) {
        await new Promise((r) => setTimeout(r, 3000));
        if (Date.now() > deadline) break;
        try {
          const r: any = await api.request('/abilities/workbuddy/complete', {
            method: 'POST',
            body: JSON.stringify({ state: sess.state }),
            headers: { 'Content-Type': 'application/json' },
          });
          if (r?.logged_in) {
            const st: any = await api.request('/abilities/workbuddy/status');
            setWbStatus(st);
            await load();
            alert('✅ WorkBuddy 授权成功！免费模型 deepseek-v4.1-flash 已启用。');
            break;
          }
        } catch (e: any) {
          // 未授权完成时静默重试
          if ((e?.message || '').includes('授权尚未完成')) continue;
          // 其他错误也继续轮询，直到超时
        }
      }
      if (Date.now() >= deadline && !wbStatus?.logged_in) {
        setError('授权等待超时，请重试「去授权 →」');
      }
    } catch (e: any) {
      setError(e?.message || 'WorkBuddy 授权失败');
    } finally {
      setWbBusy(false);
    }
  };

  // WorkBuddy 退出登录
  const workbuddyLogout = async () => {
    try {
      await api.request('/abilities/workbuddy/logout', { method: 'POST', body: '{}', headers: { 'Content-Type': 'application/json' } });
      setWbStatus({ ...(wbStatus as any), logged_in: false });
      await load();
    } catch (e: any) {
      setError(e?.message || '退出登录失败');
    }
  };

  const tabs = [
    { key: 'skill', label: '技能', icon: <Puzzle size={15} />, count: installed.skill.length },
    { key: 'plugin', label: '插件', icon: <Wrench size={15} />, count: installed.plugin.length },
    { key: 'mcp', label: 'MCP', icon: <Plug size={15} />, count: installed.mcp.length },
    { key: 'team', label: '伙伴', icon: <Users size={15} />, count: Object.keys(partners).length },
  ] as const;

  // ── 新增伙伴 / 新增小队 / 组织架构 弹窗逻辑 ──
  const [np, setNp] = useState({ name: '', role: '', model: '', tier: '均衡' });
  const [ns, setNs] = useState({ name: '', captain: '', members: [] as string[] });
  const [os, setOs] = useState({ captain: '', members: [] as string[], org: '' });

  // ── 新增能力（技能 / 插件 / MCP 本地登记） ──
  const [showAbilityModal, setShowAbilityModal] = useState(false);
  const [na, setNa] = useState({ name: '', type: 'skill' as 'skill' | 'plugin' | 'mcp', description: '', source: '', runtime: '' });

  const createAbility = async () => {
    if (!na.name.trim()) { setError('能力名称必填'); return; }
    try {
      await api.addAbility({
        name: na.name.trim(),
        type: na.type,
        description: na.description.trim(),
        source: na.source.trim() || undefined,
        runtime: na.runtime.trim() || undefined,
      });
      setShowAbilityModal(false);
      setNa({ name: '', type: 'skill', description: '', source: '', runtime: '' });
      await load();
    } catch (e: any) { setError(e.message || '新增能力失败'); }
  };

  const createPartner = async () => {
    if (!np.name.trim() || !np.role.trim()) { setError('伙伴名称与角色必填'); return; }
    try {
      await api.createPartner(np.name.trim(), np.role.trim(), np.model.trim() || undefined, np.tier);
      setShowPartnerModal(false); setNp({ name: '', role: '', model: '', tier: '均衡' });
      await loadTeam();
    } catch (e: any) { setError(e.message || '新增伙伴失败'); }
  };

  const removePartner = async (name: string) => {
    if (!confirm(`确认删除伙伴「${name}」？任务/小队引用时将被拦截。`)) return;
    try { await api.deletePartner(name); await loadTeam(); }
    catch (e: any) { setError(e.message || '删除失败'); }
  };

  const openSquadModal = () => { setNs({ name: '', captain: Object.keys(partners)[0] || '', members: [] }); setShowSquadModal(true); };
  const createSquad = async () => {
    if (!ns.name.trim() || !ns.captain) { setError('小队名称与队长必填'); return; }
    try {
      await api.createSquad(ns.name.trim(), ns.captain, ns.members);
      setShowSquadModal(false); setNs({ name: '', captain: '', members: [] });
      await loadTeam();
    } catch (e: any) { setError(e.message || '新增小队失败'); }
  };

  const openOrg = (name: string) => {
    const s = squads[name];
    setOs({ captain: s.captain, members: [...s.members], org: s.org.join('，') });
    setOrgSquad(name);
  };
  const saveOrg = async () => {
    if (!orgSquad) return;
    try {
      await api.patchSquad(orgSquad, {
        captain: os.captain,
        members: os.members,
        org: os.org.split(/[，,]/).map((x) => x.trim()).filter(Boolean),
      });
      setOrgSquad(null);
      await loadTeam();
    } catch (e: any) { setError(e.message || '组织架构保存失败'); }
  };

  const removeSquad = async (name: string) => {
    if (!confirm(`确认删除小队「${name}」？`)) return;
    try { await api.deleteSquad(name); await loadTeam(); }
    catch (e: any) { setError(e.message || '删除失败'); }
  };

  // 弹窗通用样式
  const modalWrap: React.CSSProperties = { position: 'fixed', inset: 0, background: 'rgba(0,0,0,.45)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 60 };
  const modalBox: React.CSSProperties = { background: 'var(--card)', border: '1px solid var(--border)', borderRadius: 14, padding: 22, width: 420, maxWidth: '92vw', maxHeight: '82vh', overflow: 'auto' };
  const field: React.CSSProperties = { width: '100%', padding: '8px 10px', borderRadius: 8, border: '1px solid var(--border)', fontSize: 13, background: 'var(--background)', color: 'var(--foreground)', outline: 'none', boxSizing: 'border-box' };
  const modalBtn: React.CSSProperties = { padding: '8px 16px', borderRadius: 8, border: 'none', background: 'var(--primary)', color: 'var(--primary-foreground)', fontWeight: 600, fontSize: 13, cursor: 'pointer' };

  const AbilityCard = ({ a }: { a: Ability }) => (
    <div className="rounded-xl border p-4" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
        <div>
          <strong style={{ fontSize: 14 }}>{a.name}</strong>
          <span className="ml-2 text-[11px] px-1.5 py-0.5 rounded" style={{ background: 'color-mix(in srgb, var(--primary) 12%, transparent)', color: 'var(--primary)' }}>{TYPE_LABEL[a.type]}</span>
        </div>
        <span style={{ fontSize: 11, color: 'var(--muted-foreground)' }}>{a.stars}★</span>
      </div>
      <p style={{ fontSize: 12, color: 'var(--muted-foreground)', margin: '8px 0' }}>{a.description}</p>
      <p style={{ fontSize: 11, color: 'var(--muted-foreground)', margin: '0 0 10px', opacity: .8 }}>
        {a.source}{a.runtime ? ` · ${a.runtime}` : ''}
      </p>
      {a.id === 'pl-workbuddy' && (
        <div style={{ fontSize: 12, margin: '0 0 10px', padding: '8px 10px', borderRadius: 8, border: wbStatus?.logged_in ? '1px solid color-mix(in srgb, #10b981 40%, transparent)' : '1px solid color-mix(in srgb, #f59e0b 40%, transparent)', background: wbStatus?.logged_in ? 'color-mix(in srgb, #10b981 8%, transparent)' : 'color-mix(in srgb, #f59e0b 8%, transparent)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <span style={{ fontWeight: 700, color: wbStatus?.logged_in ? '#059669' : '#b45309' }}>
              {wbStatus?.logged_in ? '✓ 已登录' : '○ 未登录'}
            </span>
            {!wbStatus?.logged_in && (
              wbStatus?.vault_available ? (
                <button onClick={workbuddyImportLocal} disabled={wbBusy}
                  style={{ marginLeft: 'auto', fontSize: 12, fontWeight: 600, color: '#fff', background: '#10b981', padding: '4px 10px', borderRadius: 6, cursor: wbBusy ? 'wait' : 'pointer', border: 'none' }}>
                  {wbBusy ? '导入中…' : '一键导入 →'}
                </button>
              ) : (
                <button onClick={workbuddyAuthorize} disabled={wbBusy}
                  style={{ marginLeft: 'auto', fontSize: 12, fontWeight: 600, color: '#fff', background: '#f59e0b', padding: '4px 10px', borderRadius: 6, cursor: wbBusy ? 'wait' : 'pointer', border: 'none' }}>
                  {wbBusy ? '授权中…' : '去授权 →'}
                </button>
              )
            )}
            {wbStatus?.logged_in && (
              <button onClick={workbuddyLogout}
                style={{ marginLeft: 'auto', fontSize: 11, fontWeight: 600, color: '#64748b', background: 'transparent', padding: '4px 8px', borderRadius: 6, cursor: 'pointer', border: '1px solid color-mix(in srgb, #64748b 40%, transparent)' }}>
                退出登录
              </button>
            )}
          </div>
          <p style={{ margin: '6px 0 0', color: 'var(--muted-foreground)', fontSize: 11, lineHeight: 1.5 }}>
            {wbStatus?.logged_in ? '免费模型 deepseek-v4.1-flash 已可用（模型路由备选）' : (wbStatus?.hint || '点击「去授权 →」打开 WorkBuddy OAuth 授权页，确认后自动回填令牌并启用（无需 API Key）')}
          </p>
        </div>
      )}
      {a.permissions && (
        <div style={{ fontSize: 11, color: 'var(--muted-foreground)', marginBottom: 10, display: 'flex', gap: 4, flexWrap: 'wrap' }}>
          <Shield size={12} style={{ marginTop: 1 }} />
          {/* 权限说明按原文整句显示：以前按字数硬截（read/write 14 字、external 8 字），
              页面上只剩「章节草稿 / 设定库 / 大」「无网络请求 · 」这种半截话。 */}
          <span>读·{a.permissions.read || '—'}</span>｜<span>写·{a.permissions.write || '—'}</span>｜<span>外·{a.permissions.external || '—'}</span>
        </div>
      )}
      {installedIds.has(a.id) || a.id === 'pl-workbuddy' ? (
        a.id === 'pl-workbuddy' ? (
          <p style={{ fontSize: 11, color: 'var(--muted-foreground)', margin: 0 }}>模型接入能力 · 随 OAuth 登录自动启用，无需卸载</p>
        ) : (
          <div style={{ display: 'flex', gap: 6 }}>
            <button onClick={() => toggleEnable(a)} className="flex-1 py-2 rounded-lg text-[13px] flex items-center justify-center gap-1" style={{ background: 'color-mix(in srgb, var(--primary) 10%, transparent)', color: 'var(--primary)', border: '1px solid color-mix(in srgb, var(--primary) 30%, transparent)', cursor: 'pointer' }}>
              {a.enabled ? <><Pause size={13} /> 停用</> : <><Play size={13} /> 启用</>}
            </button>
            <button onClick={() => uninstall(a.id)} className="px-3 py-2 rounded-lg text-[13px] flex items-center justify-center gap-1 whitespace-nowrap" style={{ background: 'color-mix(in srgb, #ef4444 8%, transparent)', color: '#ef4444', border: '1px solid color-mix(in srgb, #ef4444 40%, transparent)', cursor: 'pointer' }}>
              <Trash2 size={13} /> 卸载
            </button>
          </div>
        )
      ) : (
        <button onClick={() => install(a.id)} className="w-full py-2 rounded-lg text-[13px] font-medium text-[var(--primary-foreground)] flex items-center justify-center gap-1" style={{ backgroundColor: 'var(--primary)' }}>
          <Plus size={13} /> 安装并启用
        </button>
      )}
    </div>
  );

  return (
    <div className="flex" style={{ backgroundColor: 'var(--background)', color: 'var(--foreground)', minHeight: '100vh' }}>
      <PlatformSidebar />
      <main className="flex-1 min-w-0" style={{ maxWidth: 1100, margin: '0 auto', padding: '24px 20px 40px' }}>
        <header style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 20 }}>
          <Puzzle size={24} style={{ color: 'var(--primary)' }} />
          <div>
            <h1 style={{ fontSize: 20, fontWeight: 700, margin: 0 }}>能力 · 平台级</h1>
            <p style={{ margin: '2px 0 0', color: 'var(--muted-foreground)', fontSize: 12.5 }}>
              技能 / 插件 / MCP / 伙伴统一管理：伙伴与任务按需调用，扩展创作能力（含 GitHub 开源能力）
            </p>
          </div>
          <Link href="/projects" style={{ marginLeft: 'auto', fontSize: 13, color: 'var(--primary)', whiteSpace: 'nowrap' }}>← 返回</Link>
        </header>

        {/* 4 tab：技能 / 插件 / MCP / 伙伴 */}
        <div style={{ display: 'flex', gap: 6, marginBottom: 14, borderBottom: '1px solid var(--border)', paddingBottom: 10, flexWrap: 'wrap', rowGap: 8 }}>
          {tabs.map((t) => (
            <button
              key={t.key}
              onClick={() => setTab(t.key)}
              style={{
                padding: '8px 16px', borderRadius: 8, fontSize: 14, fontWeight: tab === t.key ? 600 : 400, cursor: 'pointer',
                background: tab === t.key ? 'var(--primary)' : 'transparent', color: tab === t.key ? 'var(--primary-foreground)' : 'var(--foreground)',
                border: '1px solid', borderColor: tab === t.key ? 'var(--primary)' : 'var(--border)', display: 'flex', alignItems: 'center', gap: 6, whiteSpace: 'nowrap', flexShrink: 0,
              }}
            >
              {t.icon} {t.label} <span className="text-[11px]" style={{ opacity: .75 }}>{t.count}</span>
            </button>
          ))}
          <div style={{ marginLeft: 'auto', display: 'flex', gap: 6, flexShrink: 0 }}>
            {(tab === 'skill' || tab === 'plugin' || tab === 'mcp') && (
              <button onClick={() => { setNa({ name: '', type: tab, description: '', source: '', runtime: '' }); setShowAbilityModal(true); }}
                className="px-3 py-1.5 rounded-lg text-[12.5px] font-medium text-[var(--primary-foreground)] flex items-center gap-1 whitespace-nowrap shrink-0" style={{ backgroundColor: 'var(--primary)' }}>
                <Plus size={13} /> 新增{tab === 'mcp' ? 'MCP' : TYPE_LABEL[tab]}
              </button>
            )}
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="搜索能力…"
              style={{ padding: '7px 12px', borderRadius: 8, border: '1px solid var(--border)', fontSize: 13, background: 'var(--card)', color: 'var(--foreground)', outline: 'none', width: 180 }} />
            <button onClick={load} style={{ padding: '7px 12px', borderRadius: 8, border: '1px solid var(--border)', background: 'var(--card)', cursor: 'pointer', color: 'var(--foreground)' }}>
              <RefreshCw size={14} />
            </button>
          </div>
        </div>

        {error && <p style={{ color: '#ef4444', background: 'color-mix(in srgb, #ef4444 10%, transparent)', padding: 10, borderRadius: 8, fontSize: 13 }}>{error}</p>}
        {loading && <p style={{ color: 'var(--muted-foreground)', fontSize: 13 }}>加载中…</p>}

        {/* 技能 / 插件 / MCP：已安装 + 市场 */}
        {(tab === 'skill' || tab === 'plugin' || tab === 'mcp') && (
          <div>
            <p className="mb-2 text-[13px]" style={{ color: 'var(--muted-foreground)' }}>
              <b style={{ color: 'var(--foreground)' }}>已{tab === 'mcp' ? '接入' : '安装'}{tab === 'skill' ? '技能' : tab === 'plugin' ? '插件' : ' MCP 服务器'}</b>
              <span className="ml-2">启用 {installed[tab].filter((a) => a.enabled).length} / 共 {installed[tab].length}</span>
              <span className="ml-2">启用后参与相关动作的执行策略（需确认 / 拦截）；停用仍保留安装 · ★ = GitHub 开源</span>
            </p>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: 12, marginBottom: 20 }}>
              {installed[tab].map((a) => <AbilityCard key={a.id} a={a} />)}
              {!loading && installed[tab].length === 0 && (
                <p style={{ color: 'var(--muted-foreground)', fontSize: 13 }}>暂无已{tab === 'mcp' ? '接入' : '安装'}项，去下方市场安装</p>
              )}
            </div>
            <p className="mb-2 text-[13px]" style={{ color: 'var(--muted-foreground)' }}>
              <b style={{ color: 'var(--foreground)' }}>{tab === 'mcp' ? 'MCP 服务器目录' : `${TYPE_LABEL[tab]}市场`}</b>
              <span className="ml-2">一键安装即用{tab === 'mcp' ? ' · 支持本地命令 / 远程 URL / SSE' : ''}</span>
            </p>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: 12 }}>
              {byType(tab).map((a) => <AbilityCard key={a.id} a={a} />)}
              {!loading && byType(tab).length === 0 && <p style={{ color: 'var(--muted-foreground)', fontSize: 13 }}>市场暂无更多{tab === 'mcp' ? 'MCP' : TYPE_LABEL[tab]}（后端未启动或无数据）</p>}
            </div>
          </div>
        )}

        {/* 伙伴：平台级归属 · API 驱动 · 支持新增/删除/小队/组织架构 */}
        {tab === 'team' && (
          <div>
            <div style={{ display: 'flex', alignItems: 'center', marginBottom: 10 }}>
              <p style={{ margin: 0, fontSize: 13, color: 'var(--muted-foreground)' }}>
                <b style={{ color: 'var(--foreground)' }}>伙伴</b><span className="ml-2">归属平台 · 各项目按需调用 · 每个伙伴可从已有模型选择，默认「自动调配」= 按 token 费用从低到高 + 角色能力匹配度自动选择</span>
              </p>
              <button onClick={() => { setNp({ name: '', role: '', model: '', tier: '均衡' }); setShowPartnerModal(true); }} className="ml-auto px-3 py-1.5 rounded-lg text-[12.5px] font-medium text-[var(--primary-foreground)] whitespace-nowrap shrink-0" style={{ backgroundColor: 'var(--primary)' }}>
                ＋ 新增伙伴
              </button>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(320px, 1fr))', gap: 10, marginBottom: 24 }}>
              {Object.entries(partners).map(([name, p]) => {
                const isMain = (p as any)?.is_main === true || name === '青鸾';
                return (
                <div key={name} className="rounded-xl border p-3.5 flex items-center gap-3" style={{ borderColor: isMain ? 'color-mix(in srgb, var(--primary) 45%, transparent)' : 'var(--border)', backgroundColor: 'var(--card)' }}>
                  <span className="w-9 h-9 rounded-full flex items-center justify-center text-white font-semibold shrink-0" style={{ backgroundColor: avatarColor(name) }}>{name.slice(0, 1)}</span>
                  <div className="min-w-0 flex-1">
                    <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                      <b style={{ fontSize: 14 }}>{name}</b>
                      <span className="text-[11px] px-1.5 py-0.5 rounded whitespace-nowrap" style={{ background: 'color-mix(in srgb, var(--primary) 12%, transparent)', color: 'var(--primary)' }}>{p.role}</span>
                      {isMain && (
                        <span className="text-[11px] px-1.5 py-0.5 rounded whitespace-nowrap" title="平台主智能体：唯一且不可修改，负责调配各伙伴响应；对话默认绑定" style={{ background: 'color-mix(in srgb, #f59e0b 14%, transparent)', color: '#b45309', fontWeight: 600 }}>
                          ★ 主智能体
                        </span>
                      )}
                    </div>
                    <p style={{ margin: '2px 0 0', fontSize: 12, color: 'var(--muted-foreground)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{ROLE_DESC[p.role] || `职责：${p.role}`}</p>
                  </div>
                  <div className="text-right shrink-0" style={{ fontSize: 11, color: 'var(--muted-foreground)' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 4, marginBottom: 4 }}>
                      <span>模型</span>
                      {isMain ? (
                        <span style={{ fontSize: 11, color: '#b45309', fontWeight: 600, border: '1px solid color-mix(in srgb, #f59e0b 40%, transparent)', background: 'color-mix(in srgb, #f59e0b 8%, transparent)', padding: '2px 8px', borderRadius: 6 }}>固定 · 自动调配</span>
                      ) : (
                      <select
                        value={p.model === '自动调度' ? '自动调配' : (p.model || '自动调配')}
                        onChange={(e) => savePartnerModel(name, e.target.value)}
                        className="rounded-md px-1.5 py-0.5 text-[11px]"
                        title="自动调配：按 token 费用从低到高 + 角色能力匹配度自动选择模型"
                        style={{ border: '1px solid var(--border)', background: 'var(--background)', color: 'var(--foreground)', outline: 'none', maxWidth: 130 }}
                      >
                        <option value="自动调配">⚙ 自动调配</option>
                        {avail.map((m) => <option key={m} value={m}>{m}</option>)}
                      </select>
                      )}
                    </div>
                    <div className="mt-1" style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                      <span style={{ color: '#22c55e' }}>●</span> 就绪 · {p.tier}档
                      {!isMain && (
                      <button onClick={() => removePartner(name)} title="删除伙伴" style={{ border: 'none', background: 'transparent', cursor: 'pointer', color: 'var(--muted-foreground)' }}>
                        <Trash2 size={13} />
                      </button>
                      )}
                    </div>
                  </div>
                </div>
                );
              })}
              {!loading && Object.keys(partners).length === 0 && <p style={{ color: 'var(--muted-foreground)', fontSize: 13 }}>伙伴库为空，点击「新增伙伴」创建</p>}
            </div>

            <div style={{ display: 'flex', alignItems: 'center', marginBottom: 10 }}>
              <p style={{ margin: 0, fontSize: 13, color: 'var(--muted-foreground)' }}>
                <b style={{ color: 'var(--foreground)' }}>小队</b><span className="ml-2">成员从伙伴中选择 · 组织架构可配置（队长 / 成员 / 汇报线）</span>
              </p>
              <button onClick={openSquadModal} className="ml-auto px-3 py-1.5 rounded-lg text-[12.5px] font-medium text-[var(--primary-foreground)] whitespace-nowrap shrink-0" style={{ backgroundColor: 'var(--primary)' }}>
                ＋ 新增小队
              </button>
            </div>
            {Object.entries(squads).map(([sname, s]) => (
              <div key={sname} className="rounded-xl border p-3.5 flex items-center gap-3 mb-2" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
                <span className="w-9 h-9 rounded-full flex items-center justify-center text-white font-semibold shrink-0" style={{ backgroundColor: avatarColor(sname) }}>队</span>
                <div className="min-w-0 flex-1">
                  <b style={{ fontSize: 14 }}>{sname}</b>
                  <p style={{ margin: '2px 0 0', fontSize: 12, color: 'var(--muted-foreground)' }}>
                    {s.members.length} 位伙伴 · 队长：{s.captain}{s.org.length ? ` · ${s.org.length} 级汇报线` : ''}
                  </p>
                </div>
                <span className="text-[11px] px-2 py-0.5 rounded shrink-0" style={{ background: 'color-mix(in srgb, #22c55e 14%, transparent)', color: '#22c55e' }}>启用中</span>
                <button onClick={() => openOrg(sname)} className="px-3 py-1.5 rounded-lg text-[12.5px] shrink-0 whitespace-nowrap flex items-center gap-1" style={{ border: '1px solid var(--border)' }}>
                  <GitBranch size={12} /> 组织架构
                </button>
                {sname !== '创作小队' && (
                  <button onClick={() => removeSquad(sname)} title="删除小队" className="shrink-0" style={{ border: 'none', background: 'transparent', cursor: 'pointer', color: 'var(--muted-foreground)' }}>
                    <Trash2 size={13} />
                  </button>
                )}
              </div>
            ))}
          </div>
        )}

        {/* 新增能力弹窗（技能 / 插件 / MCP 本地登记） */}
        {showAbilityModal && (
          <div style={modalWrap} onClick={() => setShowAbilityModal(false)}>
            <div style={modalBox} onClick={(e) => e.stopPropagation()}>
              <h3 style={{ margin: '0 0 14px', fontSize: 15 }}>新增{TYPE_LABEL[na.type]}（本地登记）</h3>
              <div style={{ display: 'grid', gap: 10 }}>
                <div style={{ display: 'flex', gap: 6 }}>
                  {(['skill', 'plugin', 'mcp'] as const).map((t) => (
                    <button key={t} onClick={() => setNa({ ...na, type: t })}
                      style={{ padding: '6px 12px', borderRadius: 8, fontSize: 12.5, cursor: 'pointer', border: '1px solid',
                        background: na.type === t ? 'var(--primary)' : 'transparent', color: na.type === t ? 'var(--primary-foreground)' : 'var(--foreground)',
                        borderColor: na.type === t ? 'var(--primary)' : 'var(--border)' }}>
                      {TYPE_LABEL[t]}
                    </button>
                  ))}
                </div>
                <input style={field} placeholder="名称（如：分镜脚本生成）" value={na.name} onChange={(e) => setNa({ ...na, name: e.target.value })} />
                <textarea style={{ ...field, minHeight: 70, resize: 'vertical' }} placeholder="描述 / 触发场景（可留空）" value={na.description} onChange={(e) => setNa({ ...na, description: e.target.value })} />
                <input style={field} placeholder="来源（默认「本地新增」，如 GitHub 仓库名）" value={na.source} onChange={(e) => setNa({ ...na, source: e.target.value })} />
                <input style={field} placeholder="运行方式（可留空，默认任务内按需调用）" value={na.runtime} onChange={(e) => setNa({ ...na, runtime: e.target.value })} />
              </div>
              <div style={{ display: 'flex', gap: 10, marginTop: 16, justifyContent: 'flex-end' }}>
                <button onClick={() => setShowAbilityModal(false)} style={{ padding: '8px 14px', borderRadius: 8, border: '1px solid var(--border)', background: 'transparent', fontSize: 13, cursor: 'pointer', color: 'var(--foreground)' }}>取消</button>
                <button onClick={createAbility} style={modalBtn}>新增并启用</button>
              </div>
            </div>
          </div>
        )}

        {/* 新增伙伴弹窗 */}
        {showPartnerModal && (          <div style={modalWrap} onClick={() => setShowPartnerModal(false)}>
            <div style={modalBox} onClick={(e) => e.stopPropagation()}>
              <h3 style={{ margin: '0 0 14px', fontSize: 15 }}>新增伙伴（平台级）</h3>
              <div style={{ display: 'grid', gap: 10 }}>
                <input style={field} placeholder="名称（如：笔魂）" value={np.name} onChange={(e) => setNp({ ...np, name: e.target.value })} />
                <input style={field} placeholder="角色（如：主笔 / 设定 / 审校）" value={np.role} onChange={(e) => setNp({ ...np, role: e.target.value })} />
                <input style={field} placeholder="模型（留空 = 自动调度）" value={np.model} onChange={(e) => setNp({ ...np, model: e.target.value })} />
                <select style={field} value={np.tier} onChange={(e) => setNp({ ...np, tier: e.target.value })}>
                  <option value="极致">极致档</option><option value="均衡">均衡档</option><option value="快速">快速档</option>
                </select>
              </div>
              <div style={{ display: 'flex', gap: 10, marginTop: 16, justifyContent: 'flex-end' }}>
                <button onClick={() => setShowPartnerModal(false)} style={{ padding: '8px 14px', borderRadius: 8, border: '1px solid var(--border)', background: 'transparent', fontSize: 13, cursor: 'pointer', color: 'var(--foreground)' }}>取消</button>
                <button onClick={createPartner} style={modalBtn}>创建</button>
              </div>
            </div>
          </div>
        )}

        {/* 新增小队弹窗 */}
        {showSquadModal && (
          <div style={modalWrap} onClick={() => setShowSquadModal(false)}>
            <div style={modalBox} onClick={(e) => e.stopPropagation()}>
              <h3 style={{ margin: '0 0 14px', fontSize: 15 }}>新增小队</h3>
              <div style={{ display: 'grid', gap: 10 }}>
                <input style={field} placeholder="小队名称（如：悬疑专组）" value={ns.name} onChange={(e) => setNs({ ...ns, name: e.target.value })} />
                <div>
                  <p style={{ margin: '0 0 4px', fontSize: 12, color: 'var(--muted-foreground)' }}>队长</p>
                  <select style={field} value={ns.captain} onChange={(e) => setNs({ ...ns, captain: e.target.value })}>
                    {Object.keys(partners).map((n) => <option key={n} value={n}>{n}</option>)}
                  </select>
                </div>
                <div>
                  <p style={{ margin: '0 0 4px', fontSize: 12, color: 'var(--muted-foreground)' }}>成员（从伙伴库多选）</p>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, maxHeight: 180, overflow: 'auto' }}>
                    {Object.keys(partners).map((n) => (
                      <label key={n} style={{ display: 'flex', alignItems: 'center', gap: 5, fontSize: 13, cursor: 'pointer' }}>
                        <input type="checkbox" checked={ns.members.includes(n)} onChange={(e) => setNs({ ...ns, members: e.target.checked ? [...ns.members, n] : ns.members.filter((x) => x !== n) })} />
                        {n}
                      </label>
                    ))}
                  </div>
                </div>
              </div>
              <div style={{ display: 'flex', gap: 10, marginTop: 16, justifyContent: 'flex-end' }}>
                <button onClick={() => setShowSquadModal(false)} style={{ padding: '8px 14px', borderRadius: 8, border: '1px solid var(--border)', background: 'transparent', fontSize: 13, cursor: 'pointer', color: 'var(--foreground)' }}>取消</button>
                <button onClick={createSquad} style={modalBtn}>创建</button>
              </div>
            </div>
          </div>
        )}

        {/* 组织架构弹窗 */}
        {orgSquad && (
          <div style={modalWrap} onClick={() => setOrgSquad(null)}>
            <div style={modalBox} onClick={(e) => e.stopPropagation()}>
              <h3 style={{ margin: '0 0 14px', fontSize: 15 }}>配置小队 · {orgSquad}</h3>
              <div style={{ display: 'grid', gap: 10 }}>
                <div>
                  <p style={{ margin: '0 0 4px', fontSize: 12, color: 'var(--muted-foreground)' }}>队长</p>
                  <select style={field} value={os.captain} onChange={(e) => setOs({ ...os, captain: e.target.value })}>
                    {Object.keys(partners).map((n) => <option key={n} value={n}>{n}</option>)}
                  </select>
                </div>
                <div>
                  <p style={{ margin: '0 0 4px', fontSize: 12, color: 'var(--muted-foreground)' }}>成员</p>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, maxHeight: 160, overflow: 'auto' }}>
                    {Object.keys(partners).map((n) => (
                      <label key={n} style={{ display: 'flex', alignItems: 'center', gap: 5, fontSize: 13, cursor: 'pointer' }}>
                        <input type="checkbox" checked={os.members.includes(n)} onChange={(e) => setOs({ ...os, members: e.target.checked ? [...os.members, n] : os.members.filter((x) => x !== n) })} />
                        {n}
                      </label>
                    ))}
                  </div>
                </div>
                <div>
                  <p style={{ margin: '0 0 4px', fontSize: 12, color: 'var(--muted-foreground)' }}>组织架构 / 汇报线（逗号分隔，如：策划·星尘，正文·青鸾）</p>
                  <textarea style={{ ...field, minHeight: 60, resize: 'vertical' }} value={os.org} onChange={(e) => setOs({ ...os, org: e.target.value })} />
                </div>
              </div>
              <div style={{ display: 'flex', gap: 10, marginTop: 16, justifyContent: 'flex-end' }}>
                <button onClick={() => setOrgSquad(null)} style={{ padding: '8px 14px', borderRadius: 8, border: '1px solid var(--border)', background: 'transparent', fontSize: 13, cursor: 'pointer', color: 'var(--foreground)' }}>取消</button>
                <button onClick={saveOrg} style={modalBtn}>保存</button>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
