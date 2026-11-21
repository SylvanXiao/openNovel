'use client';

import { useEffect, useState, useCallback } from 'react';
import { api } from '@/lib/api';
import { useAppStore } from '@/store';
import Link from 'next/link';
import { Clock, Play, Trash2, RefreshCw, Package } from 'lucide-react';
import { PlatformSidebar } from '@/components/layout/PlatformSidebar';

type Schedule = {
  id: string;
  project_id: string | null;
  scope: 'platform' | 'project';
  title: string;
  freq: string;
  partner: string;
  action: string;
  phase?: string;
  enabled: boolean;
  last_run?: string | null;
  next_run?: string | null;
};

type Run = {
  schedule_id: string;
  action: string;
  at: string;
  created_task?: string;
  project_id?: string | null;
  phase?: string;
  leader?: string;
  note?: string;
};

export default function SchedulesPage({ embedded, embeddedProjectId }: { embedded?: boolean; embeddedProjectId?: string }) {
  const [projectId, setProjectId] = useState(embeddedProjectId || '');
  const [projectName, setProjectName] = useState('');
  const [list, setList] = useState<Schedule[]>([]);
  const [runs, setRuns] = useState<Record<string, Run[]>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastResult, setLastResult] = useState<{ title: string; detail: string } | null>(null);
  // 立即执行是同步真实跑模型，可能几十秒到几分钟；不给反馈的话作者会以为按钮没生效，
  // 于是反复点，后端就重复创建任务。这里按调度 id 记录执行中状态。
  const [runningId, setRunningId] = useState<string | null>(null);

  // 项目内 Tab 跳转带 ?project=：自动预填并只显示本项目 + 平台级任务（不跳转平台页语义）
  useEffect(() => {
    if (embeddedProjectId) {
      setProjectId(embeddedProjectId);
      return;
    }
    const p = new URLSearchParams(window.location.search).get('project');
    if (p) {
      setProjectId(p);
      api
        .listProjects()
        .then((r) => {
          const hit = (r.projects || []).find((x) => x.project_id === p);
          if (hit) setProjectName((hit as any).book_name || hit.name || '');
        })
        .catch(() => { /* ignore */ });
      return;
    }
    // 从左侧「定时任务」直接点进来不带 ?project=：标题写「平台级」但下面列的是项目级任务，
    // 口径自相矛盾。这里回退到当前项目，标题与内容保持一致。
    const cur = useAppStore.getState().currentProject?.project_id;
    api.listProjects().then((r) => {
      const id = cur || (r.projects || [])[0]?.project_id;
      if (!id) return;
      setProjectId(id);
      const hit = (r.projects || []).find((x) => x.project_id === id);
      if (hit) setProjectName((hit as any).book_name || hit.name || '');
    }).catch(() => { /* ignore */ });
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.listSchedules(projectId || undefined);
      setList(data);
      const all = await api.listScheduleRuns();
      const bySid: Record<string, Run[]> = {};
      for (const r of all) {
        (bySid[r.schedule_id] = bySid[r.schedule_id] || []).push(r);
      }
      setRuns(bySid);
    } catch (e: any) {
      setError(e.message || '加载失败（请确认后端 8003 已启动并已登录）');
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => { load(); }, [load]);

  const runNow = async (s: Schedule) => {
    if (runningId) return; // 同一时间只跑一个，避免连点重复触发
    setRunningId(s.id);
    setError(null);
    setLastResult({ title: `「${s.title}」已入队`, detail: '正在排队执行，可在下方查看进度' });
    try {
      const r: any = await api.runScheduleNow(s.id);
      const jobId = r?.job_id;
      if (!jobId) {
        setLastResult({ title: `「${s.title}」已触发`, detail: r.message || '动作已执行' });
        await load();
        return;
      }
      // P0-3：入队即返回，轮询 job 直到收敛（最长约 10 分钟）
      for (let i = 0; i < 300; i++) {
        await new Promise((res) => setTimeout(res, 2000));
        const job = await api.getJob(jobId);
        if (job.status === 'queued' || job.status === 'running') {
          setLastResult({
            title: `「${s.title}」${job.status === 'queued' ? '排队中' : '执行中'}`,
            detail: `${job.progress ?? 0}% ${job.progress_message || ''}`.trim(),
          });
          continue;
        }
        if (job.status === 'succeeded') {
          const res = job.result || {};
          setLastResult({
            title: `「${s.title}」已执行`,
            detail: res.created_task
              ? `创建任务 ${res.created_task}（阶段 ${res.phase || '—'} · 主导 ${res.leader || '—'}）`
              : (res.note || '已完成'),
          });
        } else {
          setError(job.error || `执行${job.status === 'cancelled' ? '已取消' : '失败'}`);
          setLastResult({ title: `「${s.title}」未完成`, detail: job.error || job.status });
        }
        break;
      }
      await load();
    } catch (e: any) {
      setError(e.message || '触发失败');
    } finally {
      setRunningId(null);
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

  const groups: { label: string; items: Schedule[] }[] = [
    { label: '平台级（全部项目生效）', items: list.filter((s) => s.scope === 'platform') },
    { label: '项目级', items: list.filter((s) => s.scope === 'project') },
  ].filter((g) => g.items.length > 0);

  return (
    <div className="flex" style={{ width: '100%', minWidth: 0, backgroundColor: 'var(--background)', color: 'var(--foreground)', minHeight: embedded ? 'auto' : '100vh' }}>
      {!embedded && <PlatformSidebar />}
      <main style={{ flex: 1, minWidth: 0, maxWidth: embedded ? 'none' : 1000, margin: '0 auto', padding: embedded ? '16px 8px' : '32px 20px', fontFamily: 'system-ui, -apple-system, sans-serif', width: '100%', overflowY: embedded ? 'auto' : undefined, alignSelf: 'stretch' }}>
      <header style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 24 }}>
        <Clock size={26} color="#6366f1" />
        <div>
          <h1 style={{ fontSize: 22, fontWeight: 700, margin: 0 }}>
            {projectId ? `定时任务 · 项目${projectName ? ` ${projectName}` : '内视图'}` : '定时任务 · 平台级'}
          </h1>
          <p style={{ margin: '2px 0 0', color: 'var(--muted-foreground)', fontSize: 13 }}>
            {projectId
              ? '只显示「本项目 + 平台级」任务 · 新建定时任务在左侧「创作工具 → 新工作任务（勾选创建为定时任务）」'
              : '平台级与项目级分组展示；执行记录（execute_action 产物）随卡回显；项目内只显示「本项目 + 平台级」'}
          </p>
        </div>
        {!embedded && (
          <Link href={projectId ? `/workspace?project=${encodeURIComponent(projectId)}` : '/workspace'} style={{ marginLeft: 'auto', fontSize: 13, color: 'var(--primary)' }}>← 返回工作台</Link>
        )}
      </header>

      <div style={{ display: 'flex', gap: 8, marginBottom: 16, alignItems: 'center' }}>
        <input value={projectId} onChange={(e) => setProjectId(e.target.value)} placeholder="项目 ID（留空则自动取当前项目）"
          style={{ flex: 1, padding: '8px 12px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }} />
        <button onClick={load} style={{ padding: '8px 12px', borderRadius: 8, border: '1px solid #ddd', background: 'var(--card)', cursor: 'pointer' }}>
          <RefreshCw size={15} />
        </button>
      </div>

      {error && <p style={{ color: '#dc2626', background: '#fee2e2', padding: 10, borderRadius: 8, fontSize: 13 }}>{error}</p>}
      {loading && <p style={{ color: 'var(--muted-foreground)', fontSize: 13 }}>加载中…</p>}

      {lastResult && (
        <p style={{ color: '#065f46', background: '#ecfdf5', padding: 10, borderRadius: 8, fontSize: 13, marginBottom: 12 }}>
          <b>{lastResult.title}</b>：{lastResult.detail}
        </p>
      )}

      {groups.map((g) => (
        <div key={g.label} style={{ marginBottom: 20 }}>
          <h2 style={{ fontSize: 14, color: 'var(--muted-foreground)', margin: '0 0 10px' }}>{g.label}（{g.items.length}）</h2>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(240px, 1fr))', gap: 12 }}>
            {g.items.map((s) => {
              const sRuns = (runs[s.id] || []).slice(0, 2);
              return (
                <div key={s.id} style={{ border: '1px solid #e5e7eb', borderRadius: 12, padding: 14, background: 'var(--card)', minWidth: 0 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 6 }}>
                    <strong style={{ fontSize: 14, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', minWidth: 0 }}>{s.title}</strong>
                    <span style={{ fontSize: 11, background: s.scope === 'platform' ? '#eef2ff' : '#fef3c7', color: s.scope === 'platform' ? '#3730a3' : '#92400e', padding: '2px 6px', borderRadius: 999, flexShrink: 0 }}>{s.scope === 'platform' ? '平台级' : '项目级'}</span>
                  </div>
                  <p style={{ fontSize: 12, color: 'var(--muted-foreground)', margin: '8px 0' }}>
                    {s.freq} · {s.action}{s.phase ? `（${s.phase}）` : ''} · 指派 {s.partner} · {s.enabled ? '已启用' : '已停用'}
                  </p>
                  <p style={{ fontSize: 11, color: 'var(--muted-foreground)', margin: '0 0 12px' }}>
                    上次：{s.last_run ? new Date(s.last_run).toLocaleString('zh-CN') : '—'} ｜ 下次：{s.next_run ? new Date(s.next_run).toLocaleString('zh-CN') : '—'}
                  </p>
                  {sRuns.length > 0 && (
                    <div style={{ background: 'var(--muted)', borderRadius: 8, padding: '8px 10px', marginBottom: 12, display: 'grid', gap: 4 }}>
                      {sRuns.map((r, i) => (
                        <p key={i} style={{ margin: 0, fontSize: 11, color: '#065f46', display: 'flex', gap: 6, alignItems: 'center' }}>
                          <Package size={11} style={{ flexShrink: 0 }} />
                          <span>
                            {new Date(r.at).toLocaleString('zh-CN')} · {r.action}
                            {r.created_task ? ` → 任务 ${r.created_task}（阶段 ${r.phase || '—'} · 主导 ${r.leader || '—'}）` : ''}
                            {r.note ? ` → ${r.note}` : ''}
                          </span>
                        </p>
                      ))}
                    </div>
                  )}
                  <div style={{ display: 'flex', gap: 8 }}>
                    <button onClick={() => runNow(s)} disabled={!!runningId} style={{ padding: '6px 12px', borderRadius: 8, border: 'none', background: 'var(--primary)', color: 'var(--primary-foreground)', fontSize: 12, cursor: runningId ? 'not-allowed' : 'pointer', opacity: runningId ? 0.6 : 1, display: 'flex', alignItems: 'center', gap: 4 }}>
                      <Play size={12} /> {runningId === s.id ? '执行中…' : '立即执行'}
                    </button>
                    <button onClick={() => remove(s.id)} style={{ padding: '6px 12px', borderRadius: 8, border: '1px solid #fca5a5', background: 'var(--card)', color: '#dc2626', fontSize: 12, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 4 }}>
                      <Trash2 size={12} /> 删除
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ))}
      {!loading && groups.length === 0 && <p style={{ color: 'var(--muted-foreground)', fontSize: 13 }}>暂无定时任务（后端未启动或该视图无数据）</p>}
      </main>
    </div>
  );
}
