'use client';

import { useEffect, useState, useCallback } from 'react';
import { api } from '@/lib/api';
import Link from 'next/link';
import { ListTodo, Plus, RefreshCw } from 'lucide-react';

type Task = {
  id: string;
  project_id: string;
  title: string;
  phase: string;
  status: string;
  brief: string;
  assign_type: '伙伴' | '小队';
  assign_to: string | null;
  assign_to_display: string | null;
  model: string;
  tier: string;
  created_at: string;
  updated_at: string;
  due_at: string | null;
  schedule_id: string | null;
  outputs: string[];
};

const STATUSES = ['全部', '待验收', '进行中', '排队', '暂停', '已完成', '阻塞'];
const PHASES = ['设定', '世界观', '大纲', '人物', '章节', '审校', '连载', '复盘'];
const STATUS_COLOR: Record<string, string> = {
  待验收: '#7c3aed', 进行中: '#2563eb', 排队: '#6b7280', 暂停: '#d97706', 已完成: '#059669', 阻塞: '#dc2626',
};

const EMPTY_FORM = { title: '', phase: '章节', brief: '', assign_type: '伙伴' as '伙伴' | '小队', assign_to: '青鸾', model: '自动调度', tier: '均衡' };

export default function TasksPage({ embeddedProjectId }: { embeddedProjectId?: string }) {
  // 支持 ?project= 参数（平台侧栏「新工作任务」全局入口选项目后跳转）；内嵌工作台 tab 时直接用 prop
  const [projectId, setProjectId] = useState(embeddedProjectId || '');
  useEffect(() => {
    if (embeddedProjectId) return;
    const p = new URLSearchParams(window.location.search).get('project');
    if (p) setProjectId(p);
  }, [embeddedProjectId]);
  const [statusFilter, setStatusFilter] = useState('全部');
  const [search, setSearch] = useState('');
  const [selected, setSelected] = useState<Task | null>(null);
  const [list, setList] = useState<Task[]>([]);
  const [partners, setPartners] = useState<string[]>([]);
  const [squads, setSquads] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [showNew, setShowNew] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [editing, setEditing] = useState<Task | null>(null);
  const [editForm, setEditForm] = useState({ title: '', brief: '', phase: '章节', model: '自动调度', tier: '均衡' });

  const load = useCallback(async () => {
    if (!projectId) return;
    setLoading(true); setError(null);
    try {
      const data = await api.listTasks(projectId);
      setList(data);
    } catch (e: any) {
      setError(e.message || '加载失败（请确认后端 8003 已启动并已登录）');
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => { load(); }, [load]);

  useEffect(() => {
    api.listPartners?.().then((p) => setPartners(Object.keys(p || {}))).catch(() => {});
    api.listSquads?.().then((s) => setSquads(Object.keys(s || {}))).catch(() => {});
  }, []);

  const filtered = list.filter((t) => (statusFilter === '全部' || t.status === statusFilter)
    && (!search || (t.title + t.brief + (t.assign_to_display || '') + t.phase).toLowerCase().includes(search.toLowerCase())));
  const summary = STATUSES.slice(1)
    .map((s) => `${s} ${list.filter((t) => t.status === s).length}`)
    .filter((x) => !x.endsWith(' 0')).join(' · ');

  const create = async () => {
    if (!form.title.trim()) { setError('请填写任务标题'); return; }
    if (form.assign_type === '伙伴' && !form.assign_to) { setError('请选择指派伙伴'); return; }
    try {
      await api.createTask({ ...form, title: form.title.trim(), project_id: projectId });
      setShowNew(false);
      setForm(EMPTY_FORM);
      await load();
    } catch (e: any) {
      setError(e.message || '创建失败');
    }
  };

  const openEdit = (t: Task) => {
    setEditing(t);
    setEditForm({ title: t.title, brief: t.brief, phase: t.phase, model: t.model, tier: t.tier });
  };

  const saveEdit = async () => {
    if (!editing) return;
    if (!editForm.title.trim()) { setError('任务标题不能为空'); return; }
    try {
      await api.updateTask(editing.id, {
        title: editForm.title.trim(),
        brief: editForm.brief,
        phase: editForm.phase,
        model: editForm.model,
        tier: editForm.tier,
      });
      setEditing(null);
      await load();
    } catch (e: any) {
      setError(e.message || '保存失败');
    }
  };

  const setStatus = async (id: string, status: string) => {
    try {
      await api.updateTask(id, { status });
      await load();
    } catch (e: any) {
      setError(e.message || '状态更新失败');
    }
  };

  const reassign = async (id: string) => {
    const to = prompt('指派给（伙伴或小队名）：');
    if (!to) return;
    const type: '伙伴' | '小队' = squads.includes(to) ? '小队' : '伙伴';
    try {
      await api.reassignTask(id, type, to);
      await load();
    } catch (e: any) {
      setError(e.message || '改派失败');
    }
  };

  const remove = async (id: string) => {
    if (!confirm('确认归档/删除该任务？')) return;
    try {
      await api.request(`/tasks/${id}`, { method: 'DELETE' });
      await load();
    } catch (e: any) {
      setError(e.message || '删除失败');
    }
  };

  return (
    <main style={{ maxWidth: embeddedProjectId ? 'none' : 1100, margin: '0 auto', padding: embeddedProjectId ? '16px 8px' : '32px 20px', fontFamily: 'system-ui, -apple-system, sans-serif' }}>
      <header style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 20 }}>
        <ListTodo size={26} color="#6366f1" />
        <div>
          <h1 style={{ fontSize: 22, fontWeight: 700, margin: 0 }}>任务中心 · 项目级</h1>
          <p style={{ margin: '2px 0 0', color: 'var(--muted-foreground)', fontSize: 13 }}>状态流转 · 伙伴单点 / 小队整队指派 · 编辑与校验 · 定时任务关联</p>
        </div>
        {!embeddedProjectId && (
          <Link href="/workspace" style={{ marginLeft: 'auto', fontSize: 13, color: 'var(--primary)' }}>← 返回工作台</Link>
        )}
      </header>

      <div style={{ display: 'flex', gap: 8, marginBottom: 14, alignItems: 'center' }}>
        {!embeddedProjectId && (
          <>
            <input value={projectId} onChange={(e) => setProjectId(e.target.value)} placeholder="项目 ID（如 34c603d4 / p-xiao）"
              style={{ flex: 1, padding: '8px 12px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }} />
            <button onClick={load} title="刷新" style={{ padding: '8px 12px', borderRadius: 8, border: '1px solid #ddd', background: 'var(--card)', cursor: 'pointer' }}>
              <RefreshCw size={15} />
            </button>
          </>
        )}
        <button onClick={() => setShowNew(!showNew)} disabled={!projectId}
          style={{ padding: '8px 14px', borderRadius: 8, border: 'none', background: projectId ? 'var(--primary)' : 'color-mix(in srgb, var(--primary) 45%, var(--card))', color: 'var(--primary-foreground)', cursor: projectId ? 'pointer' : 'not-allowed', fontWeight: 600, display: 'flex', alignItems: 'center', gap: 4, fontSize: 13 }}>
          <Plus size={14} /> 新建任务
        </button>
      </div>

      <div style={{ display: 'flex', gap: 6, alignItems: 'center', marginBottom: 14, flexWrap: 'wrap' }}>
        <div style={{ display: 'flex', gap: 2, background: 'var(--muted)', borderRadius: 8, padding: 3 }}>
          {STATUSES.map((s) => (
            <button key={s} onClick={() => setStatusFilter(s)}
              style={{ padding: '5px 12px', borderRadius: 6, border: 'none', fontSize: 12,
                background: statusFilter === s ? 'var(--card)' : 'transparent', color: statusFilter === s ? 'var(--foreground)' : 'var(--muted-foreground)', cursor: 'pointer', fontWeight: statusFilter === s ? 600 : 400,
                boxShadow: statusFilter === s ? '0 1px 2px rgba(0,0,0,.08)' : 'none' }}>
              {s}
            </button>
          ))}
        </div>
        <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="搜索任务 / 伙伴 / 阶段…"
          style={{ marginLeft: 'auto', padding: '6px 10px', borderRadius: 8, border: '1px solid #ddd', fontSize: 12, width: 220 }} />
      </div>

      {showNew && (
        <div style={{ border: '1px solid #e5e7eb', borderRadius: 12, padding: 16, marginBottom: 16, background: 'var(--card)', display: 'grid', gap: 10, gridTemplateColumns: 'repeat(auto-fit, minmax(170px,1fr))' }}>
          <input placeholder="任务标题 *" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} style={{ padding: '8px 10px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }} />
          <select value={form.phase} onChange={(e) => setForm({ ...form, phase: e.target.value })} style={{ padding: '8px 10px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }}>
            {PHASES.map((p) => <option key={p}>{p}</option>)}
          </select>
          <select value={form.assign_type} onChange={(e) => setForm({ ...form, assign_type: e.target.value as '伙伴' | '小队', assign_to: e.target.value === '小队' && squads[0] ? squads[0] : '青鸾' })} style={{ padding: '8px 10px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }}>
            <option value="伙伴">伙伴 · 单点指派</option>
            <option value="小队">小队 · 整队协作</option>
          </select>
          <select value={form.assign_to} onChange={(e) => setForm({ ...form, assign_to: e.target.value })} style={{ padding: '8px 10px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }}>
            {(form.assign_type === '伙伴' ? partners : squads).map((n) => <option key={n}>{n}</option>)}
          </select>
          <input placeholder="任务说明" value={form.brief} onChange={(e) => setForm({ ...form, brief: e.target.value })} style={{ padding: '8px 10px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }} />
          <input placeholder="模型（默认自动调度）" value={form.model} onChange={(e) => setForm({ ...form, model: e.target.value })} style={{ padding: '8px 10px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }} />
          <button onClick={create} style={{ padding: '8px 14px', borderRadius: 8, border: 'none', background: '#059669', color: 'var(--primary-foreground)', cursor: 'pointer', fontWeight: 600, fontSize: 13 }}>创建</button>
        </div>
      )}

      {editing && (
        <div style={{ border: '1px solid #6366f1', borderRadius: 12, padding: 16, marginBottom: 16, background: 'var(--card)', display: 'grid', gap: 10, gridTemplateColumns: 'repeat(auto-fit, minmax(170px,1fr))' }}>
          <input placeholder="任务标题 *" value={editForm.title} onChange={(e) => setEditForm({ ...editForm, title: e.target.value })} style={{ padding: '8px 10px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }} />
          <select value={editForm.phase} onChange={(e) => setEditForm({ ...editForm, phase: e.target.value })} style={{ padding: '8px 10px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }}>
            {PHASES.map((p) => <option key={p}>{p}</option>)}
          </select>
          <input placeholder="任务说明" value={editForm.brief} onChange={(e) => setEditForm({ ...editForm, brief: e.target.value })} style={{ padding: '8px 10px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }} />
          <input placeholder="模型（默认自动调度）" value={editForm.model} onChange={(e) => setEditForm({ ...editForm, model: e.target.value })} style={{ padding: '8px 10px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }} />
          <select value={editForm.tier} onChange={(e) => setEditForm({ ...editForm, tier: e.target.value })} style={{ padding: '8px 10px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }}>
            {['均衡', '质量', '速度', '成本'].map((t) => <option key={t}>{t}</option>)}
          </select>
          <div style={{ display: 'flex', gap: 8 }}>
            <button onClick={saveEdit} style={{ padding: '8px 14px', borderRadius: 8, border: 'none', background: 'var(--primary)', color: 'var(--primary-foreground)', cursor: 'pointer', fontWeight: 600, fontSize: 13 }}>保存</button>
            <button onClick={() => setEditing(null)} style={{ padding: '8px 14px', borderRadius: 8, border: '1px solid #ddd', background: 'var(--card)', color: 'var(--muted-foreground)', cursor: 'pointer', fontSize: 13 }}>取消</button>
          </div>
        </div>
      )}

      {error && <p style={{ color: '#dc2626', background: '#fee2e2', padding: 10, borderRadius: 8, fontSize: 13 }}>{error}</p>}
      {loading && <p style={{ color: 'var(--muted-foreground)', fontSize: 13 }}>加载中…</p>}

      {!loading && projectId && (
        <div style={{ border: '1px solid #e5e7eb', borderRadius: 12, overflow: 'hidden', background: 'var(--card)' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
            <thead>
              <tr style={{ background: 'var(--muted)', color: 'var(--muted-foreground)', textAlign: 'left' }}>
                <th style={{ padding: '10px 12px', fontWeight: 600, width: '26%' }}>任务</th>
                <th style={{ padding: '10px 8px', fontWeight: 600 }}>阶段</th>
                <th style={{ padding: '10px 8px', fontWeight: 600 }}>负责伙伴</th>
                <th style={{ padding: '10px 8px', fontWeight: 600 }}>模式档</th>
                <th style={{ padding: '10px 8px', fontWeight: 600 }}>模型</th>
                <th style={{ padding: '10px 8px', fontWeight: 600 }}>状态</th>
                <th style={{ padding: '10px 8px', fontWeight: 600 }}>截止</th>
                <th style={{ padding: '10px 8px', fontWeight: 600, width: 64 }}>操作</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((t) => (
                <tr key={t.id} onClick={() => setSelected(t)} style={{ borderTop: '1px solid #f3f4f6', cursor: 'pointer' }}>
                  <td style={{ padding: '10px 12px' }}>
                    <div style={{ fontWeight: 600, color: 'var(--foreground)' }}>{t.title}</div>
                    <div style={{ fontSize: 11, color: 'var(--muted-foreground)', marginTop: 2, maxWidth: 260, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {t.brief || `#${t.id}`}
                    </div>
                  </td>
                  <td style={{ padding: '10px 8px' }}><span style={{ fontSize: 11, background: '#eef2ff', color: '#3730a3', padding: '2px 8px', borderRadius: 999 }}>{t.phase}</span></td>
                  <td style={{ padding: '10px 8px', color: 'var(--muted-foreground)' }}>{t.assign_to_display || t.assign_to || '—'}</td>
                  <td style={{ padding: '10px 8px', fontSize: 12 }}>{t.tier || '—'}</td>
                  <td style={{ padding: '10px 8px', fontSize: 12, color: 'var(--muted-foreground)', maxWidth: 140, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{t.model || '自动调度'}</td>
                  <td style={{ padding: '10px 8px' }}>
                    <span style={{ fontSize: 11, color: STATUS_COLOR[t.status] || 'var(--foreground)', background: 'var(--muted)', padding: '2px 8px', borderRadius: 999, fontWeight: 600 }}>{t.status}</span>
                    {t.schedule_id && <div style={{ fontSize: 10, color: '#92400e', marginTop: 2 }}>定时 {t.schedule_id}</div>}
                  </td>
                  <td style={{ padding: '10px 8px', fontSize: 12, color: 'var(--muted-foreground)' }}>
                    {t.due_at ? new Date(t.due_at).toLocaleString('zh-CN', { month: 'numeric', day: 'numeric' }) : '—'}
                  </td>
                  <td style={{ padding: '10px 8px' }} onClick={(e) => e.stopPropagation()}>
                    <span style={{ fontSize: 18, color: 'var(--muted-foreground)', cursor: 'pointer', padding: '0 6px' }} title="详情 / 操作">⋯</span>
                  </td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr><td colSpan={8} style={{ padding: 24, textAlign: 'center', color: 'var(--muted-foreground)', fontSize: 13 }}>暂无任务（切换筛选或新建任务）</td></tr>
              )}
            </tbody>
          </table>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '8px 12px', borderTop: '1px solid #e5e7eb', background: 'var(--card)', fontSize: 12, color: 'var(--muted-foreground)' }}>
            <b style={{ color: 'var(--foreground)' }}>共 {list.length} 个任务</b>
            {summary && <span>· {summary}</span>}
            <span style={{ marginLeft: 'auto', color: 'var(--muted-foreground)' }}>任务多开并行互不阻塞 · 已完成自动折叠</span>
          </div>
        </div>
      )}
      {!loading && !projectId && <p style={{ color: 'var(--muted-foreground)', fontSize: 13 }}>输入项目 ID 加载任务列表（如 34c603d4 / p-xiao）</p>}

      {/* 任务详情抽屉（对齐原型：产物审阅 + 任务工作对话 + 操作组） */}
      {selected && (
        <>
          <div onClick={() => setSelected(null)} style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,.25)', zIndex: 40 }} />
          <div style={{ position: 'fixed', top: 0, right: 0, bottom: 0, width: 380, background: 'var(--card)', zIndex: 41, boxShadow: '-4px 0 24px rgba(0,0,0,.12)', padding: 20, overflowY: 'auto', fontFamily: 'system-ui, -apple-system, sans-serif' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
              <b style={{ fontSize: 15, flex: 1 }}>{selected.title}</b>
              <span style={{ fontSize: 11, color: STATUS_COLOR[selected.status] || 'var(--foreground)', background: 'var(--muted)', padding: '2px 8px', borderRadius: 999, fontWeight: 600 }}>{selected.status}</span>
              <button onClick={() => setSelected(null)} style={{ border: 'none', background: 'none', fontSize: 18, color: 'var(--muted-foreground)', cursor: 'pointer' }}>×</button>
            </div>
            <div style={{ display: 'grid', gap: 8, fontSize: 13, marginBottom: 14 }}>
              {[['阶段', selected.phase], ['伙伴', selected.assign_to_display || selected.assign_to || '—'], ['档位', selected.tier || '—'], ['模型', selected.model || '自动调度'],
                ['产物', selected.outputs.length ? selected.outputs.join('；') : '—']].map(([k, v]) => (
                <div key={k} style={{ display: 'flex', gap: 8 }}>
                  <span style={{ width: 48, color: 'var(--muted-foreground)' }}>{k}</span><b style={{ color: 'var(--foreground)' }}>{v}</b>
                </div>
              ))}
              {selected.due_at && (
                <div style={{ display: 'flex', gap: 8 }}><span style={{ width: 48, color: 'var(--muted-foreground)' }}>截止</span><b style={{ color: 'var(--foreground)' }}>{new Date(selected.due_at).toLocaleString('zh-CN')}</b></div>
              )}
            </div>

            <div style={{ borderTop: '1px solid #eee', paddingTop: 12, marginBottom: 14 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 8 }}>
                <b style={{ fontSize: 13 }}>产物审阅</b>
                <span style={{ fontSize: 11, color: 'var(--muted-foreground)' }}>{selected.outputs.length ? `${selected.outputs.length} 项产物 · 待验收` : '暂无产物'}</span>
              </div>
              <textarea rows={3} placeholder="批注 / 修改意见…" style={{ width: '100%', boxSizing: 'border-box', padding: '8px 10px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13, resize: 'vertical' }} />
              <div style={{ display: 'flex', gap: 6, marginTop: 8 }}>
                <button onClick={() => setStatus(selected.id, '已完成')} style={{ padding: '6px 14px', borderRadius: 8, border: 'none', background: '#059669', color: 'var(--primary-foreground)', fontSize: 12, cursor: 'pointer', fontWeight: 600 }}>通过</button>
                <button onClick={() => setStatus(selected.id, '进行中')} style={{ padding: '6px 14px', borderRadius: 8, border: '1px solid #ddd', background: 'var(--card)', color: 'var(--muted-foreground)', fontSize: 12, cursor: 'pointer' }}>驳回重做</button>
              </div>
            </div>

            <div style={{ borderTop: '1px solid #eee', paddingTop: 12, marginBottom: 14 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 8 }}>
                <b style={{ fontSize: 13 }}>任务工作对话</b>
                <span style={{ fontSize: 11, color: 'var(--muted-foreground)' }}>与该任务的会话</span>
              </div>
              <p style={{ fontSize: 12, color: 'var(--muted-foreground)', margin: 0, lineHeight: 1.6 }}>
                {selected.outputs.length
                  ? `产物：${selected.outputs.join('；')}。与 ${selected.assign_to_display || selected.assign_to || '伙伴'} 的工作对话请在「对话」页对应会话中继续。`
                  : '当前无产物。任务执行产出后，可在此审阅、通过或驳回。'}
              </p>
            </div>

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, borderTop: '1px solid #eee', paddingTop: 12 }}>
              {selected.status !== '已完成' && (
                <button onClick={() => setStatus(selected.id, '已完成')} style={{ padding: '6px 12px', borderRadius: 8, border: 'none', background: 'var(--primary)', color: 'var(--primary-foreground)', fontSize: 12, cursor: 'pointer' }}>验收</button>
              )}
              <button onClick={() => setStatus(selected.id, selected.status === '暂停' ? '进行中' : '暂停')} style={{ padding: '6px 12px', borderRadius: 8, border: '1px solid #ddd', background: 'var(--card)', color: 'var(--foreground)', fontSize: 12, cursor: 'pointer' }}>
                {selected.status === '暂停' ? '恢复' : '暂停'}
              </button>
              <button onClick={() => openEdit(selected)} style={{ padding: '6px 12px', borderRadius: 8, border: '1px solid #ddd', background: 'var(--card)', color: 'var(--foreground)', fontSize: 12, cursor: 'pointer' }}>编辑</button>
              <button onClick={() => reassign(selected.id)} style={{ padding: '6px 12px', borderRadius: 8, border: '1px solid #ddd', background: 'var(--card)', color: 'var(--foreground)', fontSize: 12, cursor: 'pointer' }}>改派</button>
              <button onClick={() => { remove(selected.id); setSelected(null); }} style={{ padding: '6px 12px', borderRadius: 8, border: '1px solid #fca5a5', background: 'var(--card)', color: '#dc2626', fontSize: 12, cursor: 'pointer', marginLeft: 'auto' }}>归档删除</button>
            </div>
          </div>
        </>
      )}
    </main>
  );
}
