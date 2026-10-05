'use client';

import { useEffect, useState, useCallback } from 'react';
import { api } from '@/lib/api';
import Link from 'next/link';
import { Feather, RefreshCw, Check, Plus, Shield } from 'lucide-react';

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

export default function AbilitiesPage() {
  const [tab, setTab] = useState<'market' | 'installed'>('market');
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

  return (
    <main style={{ maxWidth: 1100, margin: '0 auto', padding: '32px 20px', fontFamily: 'system-ui, -apple-system, sans-serif' }}>
      <header style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 24 }}>
        <Feather size={26} color="#6366f1" />
        <div>
          <h1 style={{ fontSize: 22, fontWeight: 700, margin: 0 }}>能力 · 平台级</h1>
          <p style={{ margin: '2px 0 0', color: '#666', fontSize: 13 }}>技能 / 插件 / MCP 统一管理：伙伴与任务按需调用，扩展创作能力</p>
        </div>
        <Link href="/workspace" style={{ marginLeft: 'auto', fontSize: 13, color: '#6366f1' }}>← 返回工作台</Link>
      </header>

      <nav style={{ display: 'flex', gap: 8, marginBottom: 16 }}>
        {(['market', 'installed'] as const).map((t) => (
          <button key={t} onClick={() => setTab(t)}
            style={{ padding: '8px 16px', borderRadius: 8, border: '1px solid #ddd', background: tab === t ? '#6366f1' : '#fff', color: tab === t ? '#fff' : '#333', cursor: 'pointer', fontWeight: 600, fontSize: 14 }}>
            {t === 'market' ? '能力市场' : `已安装（${installedIds.size}）`}
          </button>
        ))}
      </nav>

      <div style={{ display: 'flex', gap: 8, marginBottom: 16 }}>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="搜索能力名 / 描述 / 来源…"
          style={{ flex: 1, padding: '8px 12px', borderRadius: 8, border: '1px solid #ddd', fontSize: 14 }} />
        <button onClick={load} style={{ padding: '8px 14px', borderRadius: 8, border: '1px solid #ddd', background: '#fff', cursor: 'pointer' }}>
          <RefreshCw size={16} />
        </button>
      </div>

      {error && <p style={{ color: '#dc2626', background: '#fee2e2', padding: 10, borderRadius: 8, fontSize: 13 }}>{error}</p>}
      {loading && <p style={{ color: '#666', fontSize: 13 }}>加载中…</p>}

      {tab === 'market' && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: 14 }}>
          {market.map((a) => (
            <div key={a.id} style={{ border: '1px solid #e5e7eb', borderRadius: 12, padding: 16, background: '#fff', boxShadow: '0 1px 3px rgba(0,0,0,.06)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                <div>
                  <strong style={{ fontSize: 15 }}>{a.name}</strong>
                  <span style={{ marginLeft: 8, fontSize: 11, background: '#eef2ff', color: '#3730a3', padding: '2px 6px', borderRadius: 4 }}>{TYPE_LABEL[a.type]}</span>
                </div>
                <span style={{ fontSize: 12, color: '#888' }}>{a.stars}★</span>
              </div>
              <p style={{ fontSize: 12, color: '#555', margin: '8px 0' }}>{a.description}</p>
              <p style={{ fontSize: 11, color: '#999', margin: '0 0 10px' }}>来源：{a.source}{a.runtime ? ` · ${a.runtime}` : ''}</p>
              {a.permissions && (
                <div style={{ fontSize: 11, color: '#6b7280', marginBottom: 10, display: 'flex', gap: 4, flexWrap: 'wrap' }}>
                  <Shield size={12} style={{ marginTop: 1 }} />
                  <span>读取·{a.permissions.read?.slice(0, 18)}</span>｜<span>写入·{a.permissions.write?.slice(0, 18)}</span>｜<span>外部·{a.permissions.external?.slice(0, 10)}</span>
                </div>
              )}
              {installedIds.has(a.id) ? (
                <button disabled style={{ width: '100%', padding: '8px 0', borderRadius: 8, border: '1px solid #d1fae5', background: '#ecfdf5', color: '#059669', fontSize: 13, cursor: 'default' }}>
                  <Check size={14} style={{ verticalAlign: -2 }} /> 已安装
                </button>
              ) : (
                <button onClick={() => install(a.id)} style={{ width: '100%', padding: '8px 0', borderRadius: 8, border: 'none', background: '#6366f1', color: '#fff', fontSize: 13, cursor: 'pointer' }}>
                  <Plus size={14} style={{ verticalAlign: -2 }} /> 安装并启用
                </button>
              )}
            </div>
          ))}
          {!loading && market.length === 0 && <p style={{ color: '#999', fontSize: 13 }}>市场暂无能力（后端未启动或无数据）</p>}
        </div>
      )}

      {tab === 'installed' && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: 14 }}>
          {(['skill', 'plugin', 'mcp'] as const).map((t) => installed[t].map((a) => (
            <div key={a.id} style={{ border: '1px solid #e5e7eb', borderRadius: 12, padding: 16, background: '#fff' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                <div>
                  <strong style={{ fontSize: 15 }}>{a.name}</strong>
                  <span style={{ marginLeft: 8, fontSize: 11, background: '#fef3c7', color: '#92400e', padding: '2px 6px', borderRadius: 4 }}>{TYPE_LABEL[a.type]}</span>
                </div>
                <span style={{ fontSize: 11, background: a.enabled ? '#d1fae5' : '#f3f4f6', color: a.enabled ? '#059669' : '#6b7280', padding: '2px 8px', borderRadius: 999 }}>{a.enabled ? '已启用' : '已停用'}</span>
              </div>
              <p style={{ fontSize: 12, color: '#555', margin: '8px 0 12px' }}>{a.description}</p>
              <button onClick={() => uninstall(a.id)} style={{ padding: '6px 12px', borderRadius: 8, border: '1px solid #fca5a5', background: '#fff', color: '#dc2626', fontSize: 12, cursor: 'pointer' }}>卸载</button>
            </div>
          )))}
          {!loading && installedIds.size === 0 && <p style={{ color: '#999', fontSize: 13 }}>尚未安装任何能力，去「能力市场」看看吧</p>}
        </div>
      )}
    </main>
  );
}
