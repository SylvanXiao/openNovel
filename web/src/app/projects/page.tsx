'use client';

import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { Loader2, Plus, BookOpen, FileText, Globe, ArrowRight, LogOut, Feather, PenLine } from 'lucide-react';
import { ThemeToggle } from '@/components/layout/ThemeToggle';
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

export default function ProjectsPage() {
  const router = useRouter();
  const [projects, setProjects] = useState<Project[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [user, setUser] = useState<{ username: string } | null>(null);

  useEffect(() => {
    const token = localStorage.getItem('token');
    const userStr = localStorage.getItem('user');
    if (!token || !userStr) {
      router.push('/login?redirect=/projects');
      return;
    }
    setUser(JSON.parse(userStr));
    api.setToken(token);
    loadProjects();
  }, [router]);

  const loadProjects = async () => {
    try {
      setIsLoading(true);
      setError(null);
      const result = await api.listProjects();
      setProjects(result.projects || []);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setIsLoading(false);
    }
  };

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
            <ThemeToggle />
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
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-2xl font-semibold" style={{ fontFamily: 'var(--font-serif)', letterSpacing: '0.02em' }}>我的项目</h1>
            <p className="text-sm mt-1.5" style={{ color: 'var(--muted-foreground)' }}>
              {projects.length > 0 ? `共 ${projects.length} 个项目 · 继续您的创作旅程` : '还没有项目'}
            </p>
          </div>
          <Link
            href="/new-project"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg text-[var(--primary-foreground)] font-medium shadow-sm hover:opacity-90 transition-opacity"
            style={{ backgroundColor: 'var(--primary)' }}
          >
            <Plus size={18} />
            新建项目
          </Link>
        </div>

        {isLoading ? (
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
        ) : projects.length === 0 ? (
          <div className="empty-state py-20">
            <BookOpen size={52} className="mb-4" style={{ color: 'var(--muted-foreground)' }} />
            <h2 className="text-xl font-semibold mb-2" style={{ fontFamily: 'var(--font-serif)' }}>开始您的创作之旅</h2>
            <p className="mb-6 text-sm">创建一个新项目，让 AI 团队协助您完成小说创作</p>
            <Link
              href="/new-project"
              className="inline-flex items-center gap-2 px-6 py-3 rounded-lg text-[var(--primary-foreground)] font-medium shadow-sm"
              style={{ backgroundColor: 'var(--primary)' }}
            >
              <Plus size={20} />
              创建第一个项目
            </Link>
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
                            {project.genre} · {project.style} · {words.toLocaleString()} 字 · {project.volume_count || '?'} 卷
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
