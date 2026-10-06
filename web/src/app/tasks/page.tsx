'use client';

import { useEffect, useState, useCallback } from 'react';
import { api } from '@/lib/api';
import Link from 'next/link';
import { ListTodo, Plus, RefreshCw, UserCog, Trash2, CheckCircle2, Pencil } from 'lucide-react';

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

export default function TasksPage() {
  // 支持 ?project= 参数（平台侧栏「新工作任务」全局入口选项目后跳转）
  const [projectId, setProjectId] = useState('');
  useEffect(() => {
    const p = new URLSearchParams(window.location.search).get('project');
    if (p) setProjectId(p);
  }, []);
  const [statusFilter, setStatusFilter] = useState('全部');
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

  const filtered = list.filter((t) => statusFilter === '全部' || t.status === statusFilter);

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
    <main style={{ maxWidth: 1100, margin: '0 auto', padding: '32px 20px', fontFamily: 'system-ui, -apple-system, sans-serif' }}>
      <header style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 20 }}>
        <ListTodo size={26} color="#6366f1" />
        <div>
          <h1 style={{ fontSize: 22, fontWeight: 700, margin: 0 }}>任务中心 · 项目级</h1>
          <p style={{ margin: '2px 0 0', color: '#666', fontSize: 13 }}>状态流转 · 伙伴单点 / 小队整队指派 · 编辑与校验 · 定时任务关联</p>
        </div>
        <Link href="/workspace" style={{ marginLeft: 'auto', fontSize: 13, color: '#6366f1' }}>← 返回工作台</Link>
      </header>

      <div style={{ display: 'flex', gap: 8, marginBottom: 14, alignItems: 'center' }}>
        <input value={projectId} onChange={(e) => setProjectId(e.target.value)} placeholder="项目 ID（如 34c603d4 / p-xiao）"
          style={{ flex: 1, padding: '8px 12px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }} />
        <button onClick={load} title="刷新" style={{ padding: '8px 12px', borderRadius: 8, border: '1px solid #ddd', background: '#fff', cursor: 'pointer' }}>
          <RefreshCw size={15} />
        </button>
        <button onClick={() => setShowNew(!showNew)} disabled={!projectId}
          style={{ padding: '8px 14px', borderRadius: 8, border: 'none', background: projectId ? '#6366f1' : '#c7d2fe', color: '#fff', cursor: projectId ? 'pointer' : 'not-allowed', fontWeight: 600, display: 'flex', alignItems: 'center', gap: 4, fontSize: 13 }}>
          <Plus size={14} /> 新任务
        </button>
      </div>

      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 16 }}>
        {STATUSES.map((s) => (
          <button key={s} onClick={() => setStatusFilter(s)}
            style={{ padding: '5px 12px', borderRadius: 999, border: '1px solid #e5e7eb', fontSize: 12,
              background: statusFilter === s ? '#6366f1' : '#fff', color: statusFilter === s ? '#fff' : '#555', cursor: 'pointer' }}>
            {s}
          </button>
        ))}
      </div>

      {showNew && (
        <div style={{ border: '1px solid #e5e7eb', borderRadius: 12, padding: 16, marginBottom: 16, background: '#fafafa', display: 'grid', gap: 10, gridTemplateColumns: 'repeat(auto-fit, minmax(170px,1fr))' }}>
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
          <button onClick={create} style={{ padding: '8px 14px', borderRadius: 8, border: 'none', background: '#059669', color: '#fff', cursor: 'pointer', fontWeight: 600, fontSize: 13 }}>创建</button>
        </div>
      )}

      {editing && (
        <div style={{ border: '1px solid #6366f1', borderRadius: 12, padding: 16, marginBottom: 16, background: '#fafafa', display: 'grid', gap: 10, gridTemplateColumns: 'repeat(auto-fit, minmax(170px,1fr))' }}>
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
            <button onClick={saveEdit} style={{ padding: '8px 14px', borderRadius: 8, border: 'none', background: '#6366f1', color: '#fff', cursor: 'pointer', fontWeight: 600, fontSize: 13 }}>保存</button>
            <button onClick={() => setEditing(null)} style={{ padding: '8px 14px', borderRadius: 8, border: '1px solid #ddd', background: '#fff', color: '#555', cursor: 'pointer', fontSize: 13 }}>取消</button>
          </div>
        </div>
      )}

      {error && <p style={{ color: '#dc2626', background: '#fee2e2', padding: 10, borderRadius: 8, fontSize: 13 }}>{error}</p>}
      {loading && <p style={{ color: '#666', fontSize: 13 }}>加载中…</p>}

      {filtered.map((t) => (
        <div key={t.id} style={{ border: '1px solid #e5e7eb', borderRadius: 12, padding: 14, marginBottom: 10, background: '#fff' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
            <strong style={{ fontSize: 15 }}>{t.title}</strong>
            <span style={{ fontSize: 11, background: '#eef2ff', color: '#3730a3', padding: '2px 8px', borderRadius: 999 }}>{t.phase}</span>
            <span style={{ fontSize: 11, background: '#f3f4f6', color: STATUS_COLOR[t.status] || '#333', padding: '2px 8px', borderRadius: 999, fontWeight: 600 }}>{t.status}</span>
            <span style={{ fontSize: 12, color: '#555' }}>{t.assign_to_display || t.assign_to || '—'}</span>
            {t.schedule_id && <span style={{ fontSize: 11, background: '#fef3c7', color: '#92400e', padding: '2px 8px', borderRadius: 999 }}>定时 {t.schedule_id}</span>}
            <span style={{ marginLeft: 'auto', fontSize: 11, color: '#999' }}>#{t.id}</span>
          </div>
          {t.brief && <p style={{ fontSize: 13, color: '#444', margin: '8px 0 6px' }}>{t.brief}</p>}
          <p style={{ fontSize: 11, color: '#999', margin: '0 0 8px' }}>
            模型 {t.model} · 档位 {t.tier} · 更新 {new Date(t.updated_at).toLocaleString('zh-CN')}
          </p>
          {t.outputs.length > 0 && (
            <p style={{ fontSize: 12, color: '#065f46', background: '#ecfdf5', padding: '8px 10px', borderRadius: 8, margin: '0 0 10px' }}>
              产物：{t.outputs.join('；')}
            </p>
          )}
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
            {t.status !== '已完成' && (
              <button onClick={() => setStatus(t.id, '已完成')} style={{ padding: '5px 10px', borderRadius: 8, border: 'none', background: '#059669', color: '#fff', fontSize: 12, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 4 }}>
                <CheckCircle2 size={12} /> 验收完成
              </button>
            )}
            <button onClick={() => setStatus(t.id, t.status === '暂停' ? '进行中' : '暂停')} style={{ padding: '5px 10px', borderRadius: 8, border: '1px solid #fcd34d', background: '#fff', color: '#92400e', fontSize: 12, cursor: 'pointer' }}>
              {t.status === '暂停' ? '恢复' : '暂停'}
            </button>
            <button onClick={() => setStatus(t.id, t.status === '阻塞' ? '进行中' : '阻塞')} style={{ padding: '5px 10px', borderRadius: 8, border: '1px solid #fca5a5', background: '#fff', color: '#b91c1c', fontSize: 12, cursor: 'pointer' }}>
              {t.status === '阻塞' ? '解除阻塞' : '标记阻塞'}
            </button>
            <button onClick={() => openEdit(t)} style={{ padding: '5px 10px', borderRadius: 8, border: '1px solid #ddd', background: '#fff', color: '#3730a3', fontSize: 12, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 4 }}>
              <Pencil size={12} /> 编辑
            </button>
            <button onClick={() => reassign(t.id)} style={{ padding: '5px 10px', borderRadius: 8, border: '1px solid #ddd', background: '#fff', color: '#3730a3', fontSize: 12, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 4 }}>
              <UserCog size={12} /> 改派
            </button>
            <button onClick={() => remove(t.id)} style={{ padding: '5px 10px', borderRadius: 8, border: '1px solid #fca5a5', background: '#fff', color: '#dc2626', fontSize: 12, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 4, marginLeft: 'auto' }}>
              <Trash2 size={12} /> 归档删除
            </button>
          </div>
        </div>
      ))}
      {!loading && projectId && filtered.length === 0 && <p style={{ color: '#999', fontSize: 13 }}>暂无任务（切换筛选或新建任务）</p>}
      {!loading && !projectId && <p style={{ color: '#999', fontSize: 13 }}>输入项目 ID 加载任务列表（如 34c603d4 / p-xiao）</p>}
    </main>
  );
}
