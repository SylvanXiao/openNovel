'use client';

import { useEffect, useState, useCallback } from 'react';
import { api } from '@/lib/api';
import Link from 'next/link';
import { Clock, Plus, Play, Trash2, RefreshCw } from 'lucide-react';

type Schedule = {
  id: string;
  project_id: string | null;
  scope: 'platform' | 'project';
  title: string;
  freq: string;
  partner: string;
  action: string;
  enabled: boolean;
  last_run?: string | null;
  next_run?: string | null;
};

const FREQS = ['每日', '每周', '仅执行一次', '自定义周期'];
const ACTIONS = ['执行任务', '发布检查', '生成灵感'];

export default function SchedulesPage() {
  const [projectId, setProjectId] = useState('');
  const [list, setList] = useState<Schedule[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [showNew, setShowNew] = useState(false);
  const [form, setForm] = useState({ project_id: '', title: '', freq: '每日' as string, action: '执行任务', partner: '自动调度' });

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.listSchedules(projectId || undefined);
      setList(data);
    } catch (e: any) {
      setError(e.message || '加载失败（请确认后端 8003 已启动并已登录）');
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => { load(); }, [load]);

  const create = async () => {
    try {
      await api.createSchedule({
        project_id: form.project_id || undefined,
        title: form.title,
        freq: form.freq as any,
        action: form.action,
        partner: form.partner,
      });
      setShowNew(false);
      setForm({ project_id: '', title: '', freq: '每日', action: '执行任务', partner: '自动调度' });
      await load();
    } catch (e: any) {
      setError(e.message || '创建失败');
    }
  };

  const runNow = async (id: string) => {
    try {
      const r = await api.runScheduleNow(id);
      setError(r.message || null);
      await load();
    } catch (e: any) {
      setError(e.message || '触发失败');
    }
  };

  const remove = async (id: string) => {
    if (!confirm('确认删除该定时任务？')) return;
    try {
      await api.deleteSchedule(id);
      await load();
    } catch (e: any) {
      setError(e.message || '删除失败');
    }
  };

  return (
    <main style={{ maxWidth: 1000, margin: '0 auto', padding: '32px 20px', fontFamily: 'system-ui, -apple-system, sans-serif' }}>
      <header style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 24 }}>
        <Clock size={26} color="#6366f1" />
        <div>
          <h1 style={{ fontSize: 22, fontWeight: 700, margin: 0 }}>定时任务 · 平台级</h1>
          <p style={{ margin: '2px 0 0', color: '#666', fontSize: 13 }}>平台级（全部项目生效）与项目级（归属项目）；项目内只显示「本项目 + 平台级」</p>
        </div>
        <Link href="/workspace" style={{ marginLeft: 'auto', fontSize: 13, color: '#6366f1' }}>← 返回工作台</Link>
      </header>

      <div style={{ display: 'flex', gap: 8, marginBottom: 16, alignItems: 'center' }}>
        <input value={projectId} onChange={(e) => setProjectId(e.target.value)} placeholder="项目 ID（留空=平台级视图；填 p-xiao 看项目内）"
          style={{ flex: 1, padding: '8px 12px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }} />
        <button onClick={load} style={{ padding: '8px 12px', borderRadius: 8, border: '1px solid #ddd', background: '#fff', cursor: 'pointer' }}>
          <RefreshCw size={15} />
        </button>
        <button onClick={() => setShowNew(!showNew)} style={{ padding: '8px 14px', borderRadius: 8, border: 'none', background: '#6366f1', color: '#fff', cursor: 'pointer', fontWeight: 600, display: 'flex', alignItems: 'center', gap: 4, fontSize: 13 }}>
          <Plus size={14} /> 新定时任务
        </button>
      </div>

      {showNew && (
        <div style={{ border: '1px solid #e5e7eb', borderRadius: 12, padding: 16, marginBottom: 16, background: '#fafafa', display: 'grid', gap: 10, gridTemplateColumns: 'repeat(auto-fit, minmax(180px,1fr))' }}>
          <input placeholder="任务标题 *" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} style={{ padding: '8px 10px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }} />
          <input placeholder="项目 ID（留空=平台级）" value={form.project_id} onChange={(e) => setForm({ ...form, project_id: e.target.value })} style={{ padding: '8px 10px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }} />
          <select value={form.freq} onChange={(e) => setForm({ ...form, freq: e.target.value })} style={{ padding: '8px 10px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }}>
            {FREQS.map((f) => <option key={f}>{f}</option>)}
          </select>
          <select value={form.action} onChange={(e) => setForm({ ...form, action: e.target.value })} style={{ padding: '8px 10px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }}>
            {ACTIONS.map((a) => <option key={a}>{a}</option>)}
          </select>
          <input placeholder="指派伙伴（默认自动调度）" value={form.partner} onChange={(e) => setForm({ ...form, partner: e.target.value })} style={{ padding: '8px 10px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }} />
          <button onClick={create} style={{ padding: '8px 14px', borderRadius: 8, border: 'none', background: '#059669', color: '#fff', cursor: 'pointer', fontWeight: 600, fontSize: 13 }}>创建</button>
        </div>
      )}

      {error && <p style={{ color: '#dc2626', background: '#fee2e2', padding: 10, borderRadius: 8, fontSize: 13 }}>{error}</p>}
      {loading && <p style={{ color: '#666', fontSize: 13 }}>加载中…</p>}

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(320px, 1fr))', gap: 14 }}>
        {list.map((s) => (
          <div key={s.id} style={{ border: '1px solid #e5e7eb', borderRadius: 12, padding: 16, background: '#fff' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
              <strong style={{ fontSize: 15 }}>{s.title}</strong>
              <span style={{ fontSize: 11, background: s.scope === 'platform' ? '#eef2ff' : '#fef3c7', color: s.scope === 'platform' ? '#3730a3' : '#92400e', padding: '2px 8px', borderRadius: 999 }}>{s.scope === 'platform' ? '平台级' : '项目级'}</span>
            </div>
            <p style={{ fontSize: 12, color: '#555', margin: '8px 0' }}>
              {s.freq} · {s.action} · 指派 {s.partner} · {s.enabled ? '已启用' : '已停用'}
            </p>
            <p style={{ fontSize: 11, color: '#999', margin: '0 0 12px' }}>
              上次：{s.last_run ? new Date(s.last_run).toLocaleString('zh-CN') : '—'} ｜ 下次：{s.next_run ? new Date(s.next_run).toLocaleString('zh-CN') : '—'}
            </p>
            <div style={{ display: 'flex', gap: 8 }}>
              <button onClick={() => runNow(s.id)} style={{ padding: '6px 12px', borderRadius: 8, border: 'none', background: '#6366f1', color: '#fff', fontSize: 12, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 4 }}>
                <Play size={12} /> 立即执行
              </button>
              <button onClick={() => remove(s.id)} style={{ padding: '6px 12px', borderRadius: 8, border: '1px solid #fca5a5', background: '#fff', color: '#dc2626', fontSize: 12, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 4 }}>
                <Trash2 size={12} /> 删除
              </button>
            </div>
          </div>
        ))}
        {!loading && list.length === 0 && <p style={{ color: '#999', fontSize: 13 }}>暂无定时任务（后端未启动或该视图无数据）</p>}
      </div>
    </main>
  );
}
