'use client';

import { useEffect, useState, useCallback } from 'react';
import { api } from '@/lib/api';
import Link from 'next/link';
import { PlatformSidebar } from '@/components/layout/PlatformSidebar';
import { Feather, RefreshCw, Check, Plus, Shield, Users, Wrench, Plug, Puzzle } from 'lucide-react';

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

// 伙伴库（平台级归属）：默认小说创作团队
const PARTNERS = [
  { key: 'ql', avatar: '青', color: '#C4633F', name: '青鸾', role: '主笔', desc: '章节写作与结构把控', model: 'DeepSeek-R1 · 极致档' },
  { key: 'my', avatar: '墨', color: '#2E6B63', name: '墨渊', role: '设定', desc: '世界观 / 人物卡 / 大纲', model: 'GPT-4o · 均衡档' },
  { key: 'sg', avatar: '拾', color: '#5B4BD1', name: '拾光', role: '审校', desc: '一致性 / 逻辑 / 连贯', model: '自动调度 · 均衡档' },
  { key: 'ly', avatar: '流', color: '#B77A16', name: '流萤', role: '文风', desc: '风格仿写与语感一致', model: 'Gemini-2.5 Flash · 快速档' },
  { key: 'yx', avatar: '夜', color: '#7C7262', name: '夜枭', role: '伏笔', desc: '埋设 / 回收 / 图谱', model: '自动调度 · 快速档' },
  { key: 'bz', avatar: '白', color: '#B4485E', name: '白泽', role: '查重', desc: '内容去重与雷同检测', model: 'DeepSeek-V3 · 快速档' },
  { key: 'xc', avatar: '星', color: '#C4633F', name: '星尘', role: '灵感', desc: '卡片生成 / 金句收藏', model: 'Gemini-2.5 · 均衡档' },
];

export default function AbilitiesPage() {
  const [tab, setTab] = useState<'skill' | 'plugin' | 'mcp' | 'team'>('skill');
  const [q, setQ] = useState('');
  const [market, setMarket] = useState<Ability[]>([]);
  const [installed, setInstalled] = useState<{ skill: Ability[]; plugin: Ability[]; mcp: Ability[] }>({ skill: [], plugin: [], mcp: [] });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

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

  const installedIds = new Set([...installed.skill, ...installed.plugin, ...installed.mcp].map((a) => a.id));
  const byType = (t: 'skill' | 'plugin' | 'mcp') => market.filter((a) => a.type === t);

  const tabs = [
    { key: 'skill', label: '技能', icon: <Puzzle size={15} />, count: installed.skill.length },
    { key: 'plugin', label: '插件', icon: <Wrench size={15} />, count: installed.plugin.length },
    { key: 'mcp', label: 'MCP', icon: <Plug size={15} />, count: installed.mcp.length },
    { key: 'team', label: '伙伴', icon: <Users size={15} />, count: PARTNERS.length },
  ] as const;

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
      {a.permissions && (
        <div style={{ fontSize: 11, color: 'var(--muted-foreground)', marginBottom: 10, display: 'flex', gap: 4, flexWrap: 'wrap' }}>
          <Shield size={12} style={{ marginTop: 1 }} />
          <span>读·{a.permissions.read?.slice(0, 14)}</span>｜<span>写·{a.permissions.write?.slice(0, 14)}</span>｜<span>外·{a.permissions.external?.slice(0, 8)}</span>
        </div>
      )}
      {installedIds.has(a.id) ? (
        <button disabled className="w-full py-2 rounded-lg text-[13px]" style={{ background: 'color-mix(in srgb, var(--primary) 10%, transparent)', color: 'var(--primary)', border: '1px solid color-mix(in srgb, var(--primary) 30%, transparent)' }}>
          <Check size={13} style={{ verticalAlign: -2 }} /> 已安装{installedIds.has(a.id) && !a.enabled ? '（停用）' : ''}
        </button>
      ) : (
        <button onClick={() => install(a.id)} className="w-full py-2 rounded-lg text-[13px] font-medium text-[var(--primary-foreground)]" style={{ backgroundColor: 'var(--primary)' }}>
          <Plus size={13} style={{ verticalAlign: -2 }} /> 安装并启用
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
        <div style={{ display: 'flex', gap: 6, marginBottom: 14, borderBottom: '1px solid var(--border)', paddingBottom: 10 }}>
          {tabs.map((t) => (
            <button
              key={t.key}
              onClick={() => setTab(t.key)}
              style={{
                padding: '8px 16px', borderRadius: 8, fontSize: 14, fontWeight: tab === t.key ? 600 : 400, cursor: 'pointer',
                background: tab === t.key ? 'var(--primary)' : 'transparent', color: tab === t.key ? 'var(--primary-foreground)' : 'var(--foreground)',
                border: '1px solid', borderColor: tab === t.key ? 'var(--primary)' : 'var(--border)', display: 'flex', alignItems: 'center', gap: 6,
              }}
            >
              {t.icon} {t.label} <span className="text-[11px]" style={{ opacity: .75 }}>{t.count}</span>
            </button>
          ))}
          <div style={{ marginLeft: 'auto', display: 'flex', gap: 6 }}>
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
              <span className="ml-2">创建任务时可选用 · ★ = GitHub 开源</span>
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

        {/* 伙伴：平台级归属 · 默认即小说创作团队 */}
        {tab === 'team' && (
          <div>
            <div style={{ display: 'flex', alignItems: 'center', marginBottom: 10 }}>
              <p style={{ margin: 0, fontSize: 13, color: 'var(--muted-foreground)' }}>
                <b style={{ color: 'var(--foreground)' }}>伙伴</b><span className="ml-2">归属平台 · 各项目按需调用 · 默认即为小说创作团队</span>
              </p>
              <button onClick={() => alert('新增伙伴：从模板创建或自定义智能体（后续批次）')} className="ml-auto px-3 py-1.5 rounded-lg text-[12.5px] font-medium text-[var(--primary-foreground)]" style={{ backgroundColor: 'var(--primary)' }}>
                ＋ 新增伙伴
              </button>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(320px, 1fr))', gap: 10, marginBottom: 24 }}>
              {PARTNERS.map((p) => (
                <div key={p.key} className="rounded-xl border p-3.5 flex items-center gap-3" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
                  <span className="w-9 h-9 rounded-full flex items-center justify-center text-white font-semibold shrink-0" style={{ backgroundColor: p.color }}>{p.avatar}</span>
                  <div className="min-w-0 flex-1">
                    <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                      <b style={{ fontSize: 14 }}>{p.name}</b>
                      <span className="text-[11px] px-1.5 py-0.5 rounded" style={{ background: 'color-mix(in srgb, var(--primary) 12%, transparent)', color: 'var(--primary)' }}>{p.role}</span>
                    </div>
                    <p style={{ margin: '2px 0 0', fontSize: 12, color: 'var(--muted-foreground)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{p.desc}</p>
                  </div>
                  <div className="text-right shrink-0" style={{ fontSize: 11, color: 'var(--muted-foreground)' }}>
                    <div>{p.model}</div>
                    <div className="mt-1"><span style={{ color: '#22c55e' }}>●</span> 就绪</div>
                  </div>
                </div>
              ))}
            </div>

            <div style={{ display: 'flex', alignItems: 'center', marginBottom: 10 }}>
              <p style={{ margin: 0, fontSize: 13, color: 'var(--muted-foreground)' }}>
                <b style={{ color: 'var(--foreground)' }}>小队</b><span className="ml-2">成员从伙伴中选择 · 支持组织架构配置 · 后续完善</span>
              </p>
              <button onClick={() => alert('新增小队：命名并从伙伴中选择成员（后续批次）')} className="ml-auto px-3 py-1.5 rounded-lg text-[12.5px] font-medium text-[var(--primary-foreground)]" style={{ backgroundColor: 'var(--primary)' }}>
                ＋ 新增小队
              </button>
            </div>
            <div className="rounded-xl border p-3.5 flex items-center gap-3" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
              <span className="w-9 h-9 rounded-full flex items-center justify-center text-white font-semibold shrink-0" style={{ backgroundColor: '#176C6B' }}>队</span>
              <div className="min-w-0 flex-1">
                <b style={{ fontSize: 14 }}>默认创作小队</b>
                <p style={{ margin: '2px 0 0', fontSize: 12, color: 'var(--muted-foreground)' }}>
                  7 位伙伴全员 · 队长：青鸾 · 覆盖 写作 / 设定 / 审校 / 文风 / 伏笔 / 灵感 / 查重
                </p>
              </div>
              <span className="text-[11px] px-2 py-0.5 rounded shrink-0" style={{ background: 'color-mix(in srgb, #22c55e 14%, transparent)', color: '#22c55e' }}>启用中</span>
              <button onClick={() => alert('配置小队组织架构：队长 / 成员 / 汇报线（后续批次）')} className="px-3 py-1.5 rounded-lg text-[12.5px] shrink-0" style={{ border: '1px solid var(--border)' }}>组织架构</button>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
