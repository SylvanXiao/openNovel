'use client';

import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { Loader2, Plus, BookOpen, FileText, Globe, ArrowRight, LogOut, Feather, PenLine, Upload, Sparkles } from 'lucide-react';
import { PlatformSidebar } from '@/components/layout/PlatformSidebar';
import { api, Project } from '@/lib/api';

const statusLabels: Record<string, string> = {
  init: '待初始化',
  book_name: '确定书名',
  world_building: '世界观构建',
  character_design: '角色设计',
  outline: '大纲规划',
  writing: '写作中',
  review: '审核中',
  completed: '已完成',
};

const statusColors: Record<string, string> = {
  init: '#9CA3AF',
  book_name: '#F59E0B',
  world_building: '#4C5F9E',
  character_design: '#8B5CF6',
  outline: '#10B981',
  writing: '#0EA5A4',
  review: '#F97316',
  completed: '#22C55E',
};

// 回收站项目卡片：恢复 / 彻底删除（独立组件承载 hooks）
function RecycleCard({ project, onChanged }: { project: Project; onChanged: () => void }) {
  const [busy, setBusy] = useState('');
  const color = statusColors[project.status] || '#9CA3AF';
  const remain = (project as any).remain_days ?? 90;
  const deletedAt = (project as any).deleted_at
    ? new Date((project as any).deleted_at).toLocaleString('zh-CN', { hour12: false })
    : '';
  const doRestore = async () => {
    setBusy('restore');
    try {
      await api.restoreProject(project.project_id);
      await onChanged();
    } catch (e: any) {
      alert(e.message || '恢复失败');
    } finally {
      setBusy('');
    }
  };
  const doPermanent = async () => {
    if (!window.confirm(`彻底删除「${project.name || project.project_id}」？此操作不可恢复。`)) return;
    setBusy('permanent');
    try {
      await api.permanentDeleteProject(project.project_id);
      await onChanged();
    } catch (e: any) {
      alert(e.message || '删除失败');
    } finally {
      setBusy('');
    }
  };
  return (
    <div className="paper-card text-left overflow-hidden">
      <div className="w-full h-1.5" style={{ background: `linear-gradient(90deg, ${color}, color-mix(in srgb, ${color} 45%, transparent))` }} />
      <div className="p-5">
        <div className="flex items-center gap-3 mb-1">
          <span className="text-base font-semibold truncate" style={{ fontFamily: 'var(--font-serif)' }}>
            {project.name || '未命名项目'}
          </span>
          <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium text-white flex-shrink-0" style={{ backgroundColor: '#6B7280' }}>
            回收站
          </span>
        </div>
        <p className="text-xs mb-1" style={{ color: 'var(--muted-foreground)' }}>
          {project.genre || '未知类型'} · 删除于 {deletedAt || '—'}
        </p>
        <p className="text-xs mb-4" style={{ color: 'var(--muted-foreground)' }}>
          还剩 <span className="font-semibold" style={{ color: 'var(--accent-2)' }}>{remain}</span> 天自动清空 · 彻底删除不可恢复
        </p>
        <div className="flex gap-2">
          <button
            onClick={doRestore}
            disabled={!!busy}
            className="flex-1 px-3 py-2 rounded-lg text-sm font-medium text-[var(--primary-foreground)]"
            style={{ backgroundColor: 'var(--primary)' }}
          >
            {busy === 'restore' ? '恢复中...' : '恢复'}
          </button>
          <button
            onClick={doPermanent}
            disabled={!!busy}
            className="flex-1 px-3 py-2 rounded-lg text-sm font-medium"
            style={{ border: '1px solid #FCA5A5', color: '#DC2626', background: '#FFF' }}
          >
            {busy === 'permanent' ? '删除中...' : '彻底删除'}
          </button>
        </div>
      </div>
    </div>
  );
}

export default function ProjectsPage() {
  const router = useRouter();
  const [tab, setTab] = useState<'all' | 'recycle' | 'import'>('all');
  const [projects, setProjects] = useState<Project[]>([]);
  const [recycleList, setRecycleList] = useState<Project[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [user, setUser] = useState<{ username: string } | null>(null);
  // 导入项目
  const [importBusy, setImportBusy] = useState(false);
  const [importMsg, setImportMsg] = useState<string | null>(null);
  // 一键体验示例项目（零门槛，无需模型 Key）
  const [demoBusy, setDemoBusy] = useState(false);

  useEffect(() => {
    const token = localStorage.getItem('token');
    const userStr = localStorage.getItem('user');
    if (!token || !userStr) {
      router.push('/login?redirect=/projects');
      return;
    }
    setUser(JSON.parse(userStr));
    api.setToken(token);
    // 支持 ?tab=recycle / ?tab=import（侧栏「回收站 / 导入项目」入口）
    const t = new URLSearchParams(window.location.search).get('tab');
    if (t === 'recycle' || t === 'import') setTab(t);
  }, [router]);

  const loadProjects = async () => {
    try {
      setIsLoading(true);
      setError(null);
      const result = await api.listProjects(tab === 'recycle' ? 'recycle' : 'active');
      if (tab === 'recycle') {
        setRecycleList(result.projects || []);
      } else {
        setProjects(result.projects || []);
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    if (tab === 'all' || tab === 'recycle') loadProjects();
  }, [tab]);

  const handleSelectProject = (project: Project) => {
    // 「继续创作」记忆化：记住上次编辑的项目，工作台据此直达定位
    try {
      localStorage.setItem('opennovel-selected-project', project.project_id);
    } catch (e) { /* 忽略存储失败 */ }
    router.push('/workspace');
  };

  const handleLogout = () => {
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    api.setToken(null);
    router.push('/login');
  };

  const handleLoadDemo = async () => {
    setDemoBusy(true);
    try {
      const result = await api.loadDemoProject();
      if (result.project?.project_id) {
        localStorage.setItem('opennovel-selected-project', result.project.project_id);
      }
      await loadProjects();
      router.push('/workspace');
    } catch (e) {
      alert((e as Error).message || '载入示例项目失败');
    } finally {
      setDemoBusy(false);
    }
  };

  const getProjectStats = (project: Project) => {
    const words = project.actual_words || project.current_words || 0;
    const progress = project.target_words > 0 ? Math.min(100, Math.round((words / project.target_words) * 100)) : 0;
    return { words, progress };
  };

  return (
    <main className="min-h-screen flex" style={{ backgroundColor: 'var(--background)', color: 'var(--foreground)' }}>
      <PlatformSidebar />
      <div className="flex-1 flex flex-col min-w-0">
      {/* 顶部栏 */}
      <nav className="border-b backdrop-blur-sm sticky top-0 z-20" style={{ borderColor: 'var(--border)', backgroundColor: 'color-mix(in srgb, var(--card) 88%, transparent)' }}>
        <div className="max-w-6xl mx-auto px-5 h-16 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5 group">
            <span className="w-8 h-8 rounded-lg flex items-center justify-center text-[var(--primary-foreground)] shadow-sm" style={{ backgroundColor: 'var(--primary)' }}>
              <Feather size={16} />
            </span>
            <span className="text-xl font-semibold tracking-wide" style={{ fontFamily: 'var(--font-serif)' }}>OpenNovel</span>
          </Link>
          <div className="flex items-center gap-3">
            {user && (
              <div className="flex items-center gap-2 pl-3 pr-3 py-1.5 rounded-full border text-sm" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
                <span className="w-6 h-6 rounded-full flex items-center justify-center text-[11px] font-semibold text-white" style={{ backgroundColor: 'var(--primary)' }}>
                  {user.username.slice(0, 1).toUpperCase()}
                </span>
                <span className="font-medium">{user.username}</span>
              </div>
            )}
            <button onClick={handleLogout} className="p-2 rounded-lg hover:bg-[var(--muted)] transition-colors" title="退出登录">
              <LogOut size={17} style={{ color: 'var(--muted-foreground)' }} />
            </button>
          </div>
        </div>
      </nav>

      <div className="flex-1 max-w-6xl mx-auto w-full px-5 py-10">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h1 className="text-2xl font-semibold" style={{ fontFamily: 'var(--font-serif)', letterSpacing: '0.02em' }}>
              {tab === 'recycle' ? '回收站' : tab === 'import' ? '导入项目' : '我的项目'}
            </h1>
            <p className="text-sm mt-1.5" style={{ color: 'var(--muted-foreground)' }}>
              {tab === 'recycle'
                ? `删除后保留 90 天，到期自动清空 · 共 ${recycleList.length} 个项目`
                : tab === 'import'
                  ? '从备份恢复项目到本平台'
                  : projects.length > 0 ? `共 ${projects.length} 个项目 · 继续您的创作旅程` : error ? '项目列表暂时读不到' : '还没有项目'}
            </p>
          </div>
          {tab !== 'recycle' && (
            <div className="flex items-center gap-2.5">
              <button
                onClick={handleLoadDemo}
                disabled={demoBusy}
                className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg border font-medium hover:bg-[var(--muted)] transition-colors disabled:opacity-60"
                style={{ borderColor: 'var(--primary)', color: 'var(--primary)' }}
                title="无需配置模型 Key，立即载入一个内容完整的示例小说"
              >
                {demoBusy ? <Loader2 size={18} className="animate-spin" /> : <Sparkles size={18} />}
                {demoBusy ? '载入中…' : '一键体验示例'}
              </button>
              <Link
                href="/new-project"
                className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg text-[var(--primary-foreground)] font-medium shadow-sm hover:opacity-90 transition-opacity"
                style={{ backgroundColor: 'var(--primary)' }}
              >
                <Plus size={18} />
                新建项目
              </Link>
            </div>
          )}
        </div>

        {/* Tab 导航：项目 / 回收站 / 导入 */}
        <div className="flex items-center gap-1 mb-6 border-b" style={{ borderColor: 'var(--border)' }}>
          {([
            { key: 'all', label: '项目' },
            { key: 'recycle', label: '回收站' },
            { key: 'import', label: '导入' },
          ] as { key: 'all' | 'recycle' | 'import'; label: string }[]).map((t) => {
            const active = tab === t.key;
            return (
              <button
                key={t.key}
                onClick={() => {
                  setTab(t.key);
                  if (t.key === 'all') router.replace('/projects', { scroll: false });
                  else router.replace(`/projects?tab=${t.key}`, { scroll: false });
                }}
                className="px-4 py-2 text-sm transition-colors"
                style={{
                  color: active ? 'var(--primary)' : 'var(--muted-foreground)',
                  fontWeight: active ? 600 : 400,
                  borderBottom: `2px solid ${active ? 'var(--primary)' : 'transparent'}`,
                }}
              >
                {t.label}
              </button>
            );
          })}
        </div>

        {tab === 'import' ? (
          <div className="max-w-xl mx-auto py-14">
            <div className="text-center mb-8">
              <FileText size={48} className="mx-auto mb-4" style={{ color: 'var(--muted-foreground)' }} />
              <h2 className="text-xl font-semibold mb-2" style={{ fontFamily: 'var(--font-serif)' }}>导入项目</h2>
              <p className="text-sm" style={{ color: 'var(--muted-foreground)' }}>
                选择项目备份导入为新项目：.json（project.json 或 {`{ project, idea }`} 备份结构）本地解析，或 .zip 整包（章节 / 设定库 / 角色 / 成书）上传导入
              </p>
            </div>
            <label
              className="flex flex-col items-center justify-center gap-2 w-full border-2 border-dashed rounded-xl py-12 cursor-pointer transition-colors hover:bg-[var(--muted)]"
              style={{ borderColor: 'var(--border)' }}
            >
              <Upload size={28} style={{ color: 'var(--primary)' }} />
              <span className="text-sm" style={{ color: 'var(--primary)' }}>点击选择 .json / .zip 文件</span>
              <span className="text-xs" style={{ color: 'var(--muted-foreground)' }}>.json 本地解析 · .zip 整包上传导入</span>
              <input
                type="file"
                accept=".json,application/json,.zip,application/zip"
                className="hidden"
                disabled={importBusy}
                onChange={async (e) => {
                  const file = e.target.files?.[0];
                  e.target.value = '';
                  if (!file) return;
                  try {
                    setImportBusy(true);
                    setImportMsg(null);
                    if (file.name.toLowerCase().endsWith('.zip')) {
                      // ZIP 整包：上传后端解压导入
                      const res = await api.importProjectZip(file);
                      setImportMsg(`成功导入《${res.project.name}》`);
                    } else {
                      // JSON：本地解析后提交
                      const text = await file.text();
                      const parsed = JSON.parse(text);
                      const payload = parsed && typeof parsed === 'object' && !Array.isArray(parsed) && (parsed as any).project
                        ? parsed
                        : { project: parsed };
                      const name = (payload.project as any)?.name;
                      if (!name) throw new Error('备份中缺少项目书名（name 字段）');
                      const res = await api.importProject(payload as { project: Record<string, unknown>; idea?: string });
                      setImportMsg(`成功导入《${res.project.name || name}》`);
                    }
                    setTimeout(() => {
                      setTab('all');
                      router.replace('/projects', { scroll: false });
                      loadProjects();
                    }, 1200);
                  } catch (err) {
                    setImportMsg(null);
                    alert(`导入失败：${(err as Error).message || '文件格式不正确'}`);
                  } finally {
                    setImportBusy(false);
                  }
                }}
              />
            </label>
            {importBusy && (
              <div className="flex items-center justify-center gap-2 mt-4 text-sm" style={{ color: 'var(--muted-foreground)' }}>
                <Loader2 size={16} className="animate-spin" /> 导入中…
              </div>
            )}
            {importMsg && (
              <p className="mt-4 text-sm text-center" style={{ color: 'var(--primary)' }}>{importMsg}</p>
            )}
            <div className="mt-6 p-3 rounded-lg text-xs leading-relaxed" style={{ backgroundColor: 'var(--muted)', color: 'var(--muted-foreground)' }}>
              说明：导入会新建独立项目（新 project_id），并保留备份中的书名 / 类型 / 风格 / 目标字数 / 每章字数等元数据。ZIP 整包导入支持章节卷目录、设定库、成书与 idea.txt 一并恢复。
            </div>
          </div>
        ) : isLoading ? (
          <div className="flex items-center justify-center py-24">
            <div className="flex items-center gap-3">
              <Loader2 size={22} className="animate-spin" style={{ color: 'var(--primary)' }} />
              <span className="text-sm" style={{ color: 'var(--muted-foreground)' }}>加载项目中...</span>
            </div>
          </div>
        ) : error ? (
          <div className="empty-state py-16">
            <p className="text-red-500 mb-4">加载失败: {error}</p>
            <button
              onClick={loadProjects}
              className="px-4 py-2 rounded-lg text-[var(--primary-foreground)] font-medium"
              style={{ backgroundColor: 'var(--primary)' }}
            >
              重试
            </button>
          </div>
        ) : tab === 'recycle' && recycleList.length === 0 ? (
          <div className="empty-state py-20">
            <BookOpen size={52} className="mb-4" style={{ color: 'var(--muted-foreground)' }} />
            <h2 className="text-xl font-semibold mb-2" style={{ fontFamily: 'var(--font-serif)' }}>回收站是空的</h2>
            <p className="mb-6 text-sm" style={{ color: 'var(--muted-foreground)' }}>
              删除的项目会在这里保留 90 天，到期自动清空
            </p>
          </div>
        ) : tab === 'recycle' ? (
          <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
            {recycleList.map((project) => (
              <RecycleCard key={project.project_id} project={project} onChanged={loadProjects} />
            ))}
          </div>
        ) : projects.length === 0 ? (
          <div className="empty-state py-20">
            <BookOpen size={52} className="mb-4" style={{ color: 'var(--muted-foreground)' }} />
            <h2 className="text-xl font-semibold mb-2" style={{ fontFamily: 'var(--font-serif)' }}>开始您的创作之旅</h2>
            <p className="mb-6 text-sm">先载入示例项目逛一圈，或创建一个新项目让 AI 团队协助创作</p>
            <div className="flex items-center justify-center gap-3 flex-wrap">
              <button
                onClick={handleLoadDemo}
                disabled={demoBusy}
                className="inline-flex items-center gap-2 px-6 py-3 rounded-lg border font-medium hover:bg-[var(--muted)] transition-colors disabled:opacity-60"
                style={{ borderColor: 'var(--primary)', color: 'var(--primary)' }}
              >
                {demoBusy ? <Loader2 size={20} className="animate-spin" /> : <Sparkles size={20} />}
                {demoBusy ? '载入中…' : '一键体验示例（无需配置）'}
              </button>
              <Link
                href="/new-project"
                className="inline-flex items-center gap-2 px-6 py-3 rounded-lg text-[var(--primary-foreground)] font-medium shadow-sm"
                style={{ backgroundColor: 'var(--primary)' }}
              >
                <Plus size={20} />
                创建第一个项目
              </Link>
            </div>
            <p className="mt-4 text-xs" style={{ color: 'var(--muted-foreground)' }}>
              示例《长夜将明》含 3 章正文、世界观、角色档案与伏笔追踪，无需模型 Key 即可查看
            </p>
          </div>
        ) : (
          <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
            {projects.map((project, index) => {
              const { words, progress } = getProjectStats(project);
              const color = statusColors[project.status] || '#9CA3AF';
              const isPrimary = index === 0;
              return (
                <motion.button
                  key={project.project_id}
                  initial={{ opacity: 0, y: 16 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: index * 0.06, duration: 0.3 }}
                  onClick={() => handleSelectProject(project)}
                  className={`paper-card paper-card-hover text-left overflow-hidden group ${isPrimary ? 'md:col-span-2 lg:col-span-3' : ''}`}
                >
                  {/* 封面色带 */}
                  <div className={`w-full ${isPrimary ? 'h-2' : 'h-1.5'}`} style={{ background: `linear-gradient(90deg, ${color}, color-mix(in srgb, ${color} 45%, transparent))` }} />
                  {isPrimary ? (
                    /* 主卡：继续创作 */
                    <div className="p-6">
                      <div className="flex flex-wrap items-center gap-6">
                        <span className="w-16 h-16 rounded-2xl flex items-center justify-center shadow-sm flex-shrink-0" style={{ backgroundColor: `color-mix(in srgb, ${color} 14%, var(--card))` }}>
                          <PenLine size={30} style={{ color }} />
                        </span>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-3">
                            <span className="text-xl font-semibold truncate" style={{ fontFamily: 'var(--font-serif)' }}>
                              {project.name || '未命名项目'}
                            </span>
                            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium text-white flex-shrink-0" style={{ backgroundColor: color }}>
                              {statusLabels[project.status] || project.status}
                            </span>
                          </div>
                          <div className="text-sm mt-1.5" style={{ color: 'var(--muted-foreground)' }}>
                            {project.genre} · {project.style} · {words.toLocaleString()} 字 · {(() => {
                              // 卷数有两个口径：project.json 的规划卷数 vs 磁盘上真有章节的卷数。
                              // 只显示一个数会让作者把"13 卷"当成已写进度，实际只有 1 卷有内容。
                              const actual = (project as any).actual_volume_count as number | undefined;
                              const planned = (project as any).volume_count as number | undefined;
                              if (actual && planned && actual !== planned) return `${actual} 卷（规划 ${planned} 卷）`;
                              return `${actual || planned || '?'} 卷`;
                            })()}
                          </div>
                          <div className="flex items-center gap-3 mt-4">
                            <div className="flex-1 h-2 rounded-full overflow-hidden" style={{ backgroundColor: 'var(--muted)' }}>
                              <div
                                className="h-full rounded-full transition-all"
                                style={{ width: `${Math.max(progress, 2)}%`, backgroundColor: 'var(--primary)' }}
                              />
                            </div>
                            <span className="text-sm tabular-nums" style={{ color: 'var(--muted-foreground)' }}>{progress}%</span>
                          </div>
                        </div>
                        <div className="flex-shrink-0 inline-flex items-center gap-2 px-5 py-2.5 rounded-lg text-[var(--primary-foreground)] font-medium shadow-sm hover:opacity-90 transition-opacity" style={{ backgroundColor: 'var(--primary)' }}>
                          继续创作
                          <ArrowRight size={17} />
                        </div>
                      </div>
                    </div>
                  ) : (
                    <div className="p-5">
                      <div className="flex items-start justify-between mb-3">
                        <div className="flex items-center gap-3">
                          <span className="w-11 h-11 rounded-xl flex items-center justify-center shadow-sm" style={{ backgroundColor: `color-mix(in srgb, ${color} 14%, var(--card))` }}>
                            <PenLine size={20} style={{ color }} />
                          </span>
                          <div>
                            <div className="font-semibold truncate max-w-44 text-[15px]" style={{ fontFamily: 'var(--font-serif)' }}>
                              {project.name || '未命名项目'}
                            </div>
                            <div className="text-xs mt-0.5" style={{ color: 'var(--muted-foreground)' }}>
                              {project.genre} · {project.style}
                            </div>
                          </div>
                        </div>
                        <ArrowRight size={17} className="opacity-0 group-hover:opacity-100 transition-opacity" style={{ color: 'var(--muted-foreground)' }} />
                      </div>

                      <div className="flex items-center gap-4 text-sm mb-4" style={{ color: 'var(--muted-foreground)' }}>
                        <span className="flex items-center gap-1.5">
                          <FileText size={14} />
                          {words.toLocaleString()} 字
                        </span>
                        <span className="flex items-center gap-1.5">
                          <Globe size={14} />
                          {project.volume_count || '?'} 卷
                        </span>
                        <span className="ml-auto inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium text-white" style={{ backgroundColor: color }}>
                          {statusLabels[project.status] || project.status}
                        </span>
                      </div>

                      <div className="flex items-center gap-3">
                        <div className="flex-1 h-1.5 rounded-full overflow-hidden" style={{ backgroundColor: 'var(--muted)' }}>
                          <div
                            className="h-full rounded-full transition-all"
                            style={{ width: `${Math.max(progress, 2)}%`, backgroundColor: 'var(--primary)' }}
                          />
                        </div>
                        <span className="text-xs tabular-nums" style={{ color: 'var(--muted-foreground)' }}>{progress}%</span>
                      </div>
                    </div>
                  )}
                </motion.button>
              );
            })}
          </div>
        )}
      </div>
      </div>
    </main>
  );
}
