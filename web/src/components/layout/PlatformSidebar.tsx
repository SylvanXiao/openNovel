'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import {
  PlusCircle, MessageSquare, Clock, Puzzle, Store,
  Feather, Plus, BookOpen, Settings, ChevronDown, Cpu, Palette, Bell, Moon, Sun,
  MoreHorizontal, Trash2, Upload, Pencil, Monitor,
} from 'lucide-react';
import { api, Project } from '@/lib/api';
import { useAppStore } from '@/store';

/**
 * 平台级侧栏（新架构）：创作工具 / 小说市场 / 我的项目
 * 参考豆包工作、TRAE Work 的结构：平台功能全局可及，项目级入口分组展示
 * 底部账号卡点击展开设置群：模型管理 / 外观 / 通知 / 设置
 */
export function PlatformSidebar() {
  const pathname = usePathname() || '';
  const router = useRouter();
  const [projects, setProjects] = useState<Project[]>([]);
  const [user, setUser] = useState<string>('demo');
  // 项目删除二次确认 / 项目项 ⋯ 菜单 / 我的项目标题 ⋯ 菜单
  const [confirmDel, setConfirmDel] = useState<Project | null>(null);
  const [delBusy, setDelBusy] = useState(false);
  const [projMoreId, setProjMoreId] = useState<string | null>(null);
  const [grpMoreOpen, setGrpMoreOpen] = useState(false);
  // 编辑项目弹窗
  const [editProj, setEditProj] = useState<Project | null>(null);
  const [editBusy, setEditBusy] = useState(false);
  const [editForm, setEditForm] = useState<{ name: string; genre: string; style: string; target_words: string; chapter_words: string }>({
    name: '', genre: '', style: '', target_words: '500000', chapter_words: '3000',
  });
  // 全局新建弹窗：新工作任务（原型六要素表单）/ 新对话 → 选择归属项目
  const [createKind, setCreateKind] = useState<null | 'task' | 'dialog'>(null);
  const [createProj, setCreateProj] = useState<string>('');
  // 新建任务完整表单（对齐原型 modal：项目/名称/阶段/指派/模式档/模型/素材/技能/定时）
  const [taskForm, setTaskForm] = useState({
    project_id: '', title: '', phase: '章节', assign_type: '伙伴' as '伙伴' | '小队',
    assign_to: '青鸾', model: '自动调度', tier: '均衡',
    asset: '', skill: '', sched: '', cron: '',
  });
  const [partnersMap, setPartnersMap] = useState<Record<string, any>>({});
  const [squadsMap, setSquadsMap] = useState<Record<string, any>>({});
  const [createBusy, setCreateBusy] = useState(false);
  const [createErr, setCreateErr] = useState<string | null>(null);
  // 新建对话表单（对齐原型 dmodal：项目 / 主题 / 伙伴）
  const [dialogForm, setDialogForm] = useState({ project_id: '', title: '', partner: '' });
  const resetTaskForm = () =>
    setTaskForm({ project_id: projects[0]?.project_id || '', title: '', phase: '章节', assign_type: '伙伴', assign_to: '青鸾', model: '自动调度', tier: '均衡', asset: '', skill: '', sched: '', cron: '' });
  const openCreateDialog = () => {
    setCreateErr(null);
    setDialogForm((f) => ({ ...f, project_id: f.project_id || projects[0]?.project_id || '', partner: f.partner || '自由对话' }));
    setCreateKind('dialog');
  };
  const doCreateDialog = async () => {
    const pid = dialogForm.project_id || projects[0]?.project_id;
    if (!pid) { setCreateErr('请选择所属项目'); return; }
    setCreateBusy(true); setCreateErr(null);
    try {
      await api.openDialog({
        project_id: pid,
        title: dialogForm.title.trim() || undefined,
        partner: dialogForm.partner || undefined,
      });
      setCreateKind(null);
      setCreateErr(null);
      router.push(`/dialogs?project=${encodeURIComponent(pid)}`);
    } catch (e) {
      setCreateErr((e as Error).message || '创建对话失败');
    } finally {
      setCreateBusy(false);
    }
  };
  // 底部账号设置群展开
  const [acctOpen, setAcctOpen] = useState(false);
  const [appearanceOpen, setAppearanceOpen] = useState(false);
  // 通知未读角标（后端实时拉取 + 30s 轮询 + 窗口聚焦刷新）
  const [unread, setUnread] = useState(0);
  // 桌面推送真实化：任意页面消费 desktop_state=trigger 事件 → 浏览器 Notification API 弹窗（本地记已弹防重）
  const fireDesktop = (list: any[]) => {
    if (typeof Notification === 'undefined' || Notification.permission !== 'granted') return;
    let fired: string[] = [];
    try { fired = JSON.parse(localStorage.getItem('opennovel-desktop-fired') || '[]'); } catch { /* ignore */ }
    let changed = false;
    for (const n of list) {
      if (n.desktop_state === 'trigger' && !n.read && !fired.includes(n.id)) {
        try {
          new Notification(`OpenNovel · ${n.title}`, { body: n.body, tag: n.id });
          fired.push(n.id);
          changed = true;
        } catch { /* 单条失败不阻塞 */ }
      }
    }
    if (changed) {
      try { localStorage.setItem('opennovel-desktop-fired', JSON.stringify(fired)); } catch { /* ignore */ }
    }
  };
  useEffect(() => {
    const refresh = () => {
      api.listNotifications().then((l: any[]) => {
        const n = l.filter((x) => !x.read).length;
        setUnread(n);
        fireDesktop(l);
        try { localStorage.setItem('opennovel_unread', String(n)); } catch { /* ignore */ }
      }).catch(() => {});
    };
    refresh();
    const timer = setInterval(refresh, 30000);
    const onChanged = () => refresh();
    window.addEventListener('focus', refresh);
    window.addEventListener('opennovel-unread-changed', onChanged);
    return () => { clearInterval(timer); window.removeEventListener('focus', refresh); window.removeEventListener('opennovel-unread-changed', onChanged); };
  }, []);
  const theme = useAppStore((s: any) => s.theme);
  const setTheme = useAppStore((s: any) => s.setTheme);

  // 点击菜单外区域关闭 ⋯ 下拉（标题行菜单 / 项目项菜单）
  useEffect(() => {
    const onDown = (e: MouseEvent) => {
      const t = e.target as HTMLElement;
      if (!t.closest('.side-menu')) {
        setGrpMoreOpen(false);
        setProjMoreId(null);
      }
    };
    document.addEventListener('mousedown', onDown);
    return () => document.removeEventListener('mousedown', onDown);
  }, []);

  useEffect(() => {
    try {
      const u = localStorage.getItem('user');
      if (u) setUser((JSON.parse(u) as any).username || 'demo');
    } catch { /* ignore */ }
    api
      .listProjects()
      .then((r) => setProjects(r.projects || []))
      .catch(() => { /* 项目列表加载失败不阻塞 */ });
    api.listPartners().then(setPartnersMap).catch(() => {});
    api.listSquads().then(setSquadsMap).catch(() => {});
  }, []);

  // 打开新建任务弹窗时初始化归属项目与指派对象
  const openCreateTask = () => {
    setCreateErr(null);
    setTaskForm((f) => ({
      ...f,
      project_id: f.project_id || projects[0]?.project_id || '',
      assign_to: f.assign_type === '伙伴' ? (Object.keys(partnersMap)[0] || '青鸾') : (Object.keys(squadsMap)[0] || '创作小队'),
    }));
    setCreateKind('task');
  };

  // 工作台「创作流程」阶段点击 → 打开新建任务弹窗并预选阶段（设定/世界观/大纲/人物…）
  useEffect(() => {
    const handler = (e: Event) => {
      const detail = (e as CustomEvent).detail as { phase?: string } | undefined;
      const phase = detail?.phase;
      if (!phase) return;
      setCreateErr(null);
      setTaskForm((f) => ({
        ...f,
        phase,
        project_id: f.project_id || projects[0]?.project_id || '',
      }));
      setCreateKind('task');
    };
    window.addEventListener('opennovel:createtask', handler);
    return () => window.removeEventListener('opennovel:createtask', handler);
  }, [projects]);

  const doCreateTask = async () => {
    if (!taskForm.title.trim()) { setCreateErr('请填写任务名称'); return; }
    const pid = taskForm.project_id || projects[0]?.project_id;
    if (!pid) { setCreateErr('请选择所属项目'); return; }
    setCreateBusy(true); setCreateErr(null);
    try {
      const briefParts: string[] = [];
      if (taskForm.asset) briefParts.push(`【挂素材】${taskForm.asset}`);
      if (taskForm.skill) briefParts.push(`【技能】${taskForm.skill}`);
      await api.createTask({
        project_id: pid,
        title: taskForm.title.trim(),
        phase: taskForm.phase,
        brief: briefParts.join('\n') || undefined,
        assign_type: taskForm.assign_type,
        assign_to: taskForm.assign_to,
        model: taskForm.model,
        tier: taskForm.tier,
      });
      // 设为定时：仅执行一次/每日/每周/自定义周期 → 创建关联定时任务
      if (taskForm.sched) {
        try {
          await api.createSchedule({
            project_id: pid,
            title: taskForm.title.trim(),
            freq: taskForm.sched as '每日' | '每周' | '仅执行一次' | '自定义周期',
            cron: taskForm.sched === '自定义周期' && taskForm.cron ? taskForm.cron : undefined,
            partner: taskForm.assign_type === '伙伴' ? taskForm.assign_to : '创作小队',
            action: '执行任务',
            phase: taskForm.phase,
          });
        } catch { /* 定时创建失败不阻塞任务本身 */ }
      }
      setCreateKind(null);
      setCreateErr(null);
      router.push(`/tasks?project=${encodeURIComponent(pid)}`);
    } catch (e) {
      setCreateErr((e as Error).message || '创建任务失败');
    } finally {
      setCreateBusy(false);
    }
  };

  const isActive = (key: string) => {
    if (key === 'tasks') return pathname.startsWith('/tasks');
    if (key === 'dialogs') return pathname.startsWith('/dialogs');
    if (key === 'schedules') return pathname.startsWith('/schedules');
    if (key === 'abilities') return pathname.startsWith('/abilities');
    if (key === 'models') return pathname.startsWith('/models');
    if (key === 'market') return pathname.startsWith('/market');
    if (key === 'notifications') return pathname.startsWith('/notifications');
    if (key === 'settings') return pathname.startsWith('/settings');
    if (key === 'projects') return pathname.startsWith('/projects');
    if (key === 'workspace') return pathname.startsWith('/workspace') || pathname.startsWith('/versions');
    return false;
  };

  const item = (key: string, icon: React.ReactNode, label: string, href: string, right?: React.ReactNode) => (
    <Link
      href={href}
      onClick={(e) => { e.preventDefault(); router.push(href); }}
      className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm transition-colors"
      style={{
        color: 'var(--foreground)',
        background: isActive(key) ? 'color-mix(in srgb, var(--primary) 14%, transparent)' : 'transparent',
        fontWeight: isActive(key) ? 600 : 400,
      }}
    >
      <span style={{ color: isActive(key) ? 'var(--primary)' : 'var(--muted-foreground)' }}>{icon}</span>
      <span className="truncate">{label}</span>
      {right && <span className="ml-auto" style={{ color: 'var(--muted-foreground)', fontSize: 11 }}>{right}</span>}
    </Link>
  );

  return (
    <aside
      className="hidden md:flex flex-col shrink-0 border-r"
      style={{ width: 240, height: '100vh', borderColor: 'var(--border)', backgroundColor: 'var(--card)', position: 'sticky', top: 0 }}
    >
      {/* 品牌 */}
      <div className="flex items-center gap-2.5 px-4 h-14 shrink-0">
        <span className="w-8 h-8 rounded-lg flex items-center justify-center text-[var(--primary-foreground)]" style={{ backgroundColor: 'var(--primary)' }}>
          <Feather size={16} />
        </span>
        <Link href="/projects" onClick={(e) => { e.preventDefault(); router.push('/projects'); }} className="text-lg font-semibold tracking-wide" style={{ fontFamily: 'var(--font-serif)' }}>
          OpenNovel
        </Link>
      </div>

      <div className="flex-1 overflow-y-auto px-2 pb-4">
        {/* 对话（一级入口，最顶部） */}
        <div className="px-3 pt-3 pb-1 flex items-center">
          <span className="flex-1 text-[11px] font-medium uppercase tracking-wide" style={{ color: 'var(--muted-foreground)' }}>对话</span>
          <button
            onClick={openCreateDialog}
            title="新建对话"
            className="p-1 rounded-md hover:bg-[var(--muted)] transition-colors"
          >
            <Plus size={15} style={{ color: 'var(--primary)' }} />
          </button>
        </div>
        <div className="space-y-0.5">
          <button onClick={openCreateDialog} className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm transition-colors hover:bg-[var(--muted)]" style={{ color: 'var(--foreground)', backgroundColor: 'color-mix(in srgb, var(--primary) 8%, transparent)' }}>
            <MessageSquare size={16} style={{ color: 'var(--primary)' }} />
            <span>开始新对话</span>
          </button>
        </div>

        {/* 创作工具 */}
        <p className="px-3 pt-4 pb-1 text-[11px] font-medium uppercase tracking-wide" style={{ color: 'var(--muted-foreground)' }}>创作工具</p>
        <div className="space-y-0.5">
          <button onClick={openCreateTask} className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm transition-colors hover:bg-[var(--muted)]" style={{ color: 'var(--foreground)' }}>
            <PlusCircle size={16} style={{ color: 'var(--muted-foreground)' }} />
            <span>新工作任务</span>
          </button>
          {item('schedules', <Clock size={16} />, '定时任务', '/schedules')}
          {item('abilities', <Puzzle size={16} />, '能力市场', '/abilities')}
        </div>

        {/* 小说市场 */}
        <p className="px-3 pt-4 pb-1 text-[11px] font-medium uppercase tracking-wide" style={{ color: 'var(--muted-foreground)' }}>社区</p>
        <div className="space-y-0.5">
          {item('market', <Store size={16} />, '小说市场', '/market')}
        </div>

        {/* 我的项目（对齐原型：标题行右侧 ＋新建 / ⋯操作；项目直接平铺，无「项目列表」折叠层） */}
        <div className="flex items-center px-3 pt-4 pb-1">
          <span className="flex-1 text-[11px] font-medium uppercase tracking-wide" style={{ color: 'var(--muted-foreground)' }}>我的项目</span>
          <button
            onClick={() => router.push('/projects')}
            title="新建项目"
            className="p-1 rounded-md hover:bg-[var(--muted)] transition-colors"
          >
            <Plus size={15} style={{ color: 'var(--muted-foreground)' }} />
          </button>
          <div className="relative">
            <button
              onClick={() => setGrpMoreOpen((v) => !v)}
              title="项目操作"
              className="side-menu p-1 rounded-md hover:bg-[var(--muted)] transition-colors"
            >
              <MoreHorizontal size={15} style={{ color: 'var(--muted-foreground)' }} />
            </button>
            {grpMoreOpen && (
              <div
                className="side-menu absolute top-full right-0 mt-1 w-36 rounded-lg shadow-lg border z-50 py-1"
                style={{ backgroundColor: 'var(--card)', borderColor: 'var(--border)' }}
              >
                <button
                  onClick={() => { setGrpMoreOpen(false); router.push('/projects?tab=import'); }}
                  className="w-full flex items-center gap-2 px-3 py-1.5 text-[13px] hover:bg-[var(--muted)] transition-colors"
                  style={{ color: 'var(--foreground)' }}
                >
                  <Upload size={13} /> 导入项目
                </button>
                <button
                  onClick={() => { setGrpMoreOpen(false); router.push('/projects?tab=recycle'); }}
                  className="w-full flex items-center gap-2 px-3 py-1.5 text-[13px] hover:bg-[var(--muted)] transition-colors"
                  style={{ color: 'var(--foreground)' }}
                >
                  <Trash2 size={13} /> 回收站
                </button>
              </div>
            )}
          </div>
        </div>
        <div className="space-y-0.5 mt-0.5">
          {projects.map((p) => (
            <div
              key={p.project_id}
              className="relative group flex items-center gap-2 pl-3 pr-2 py-1.5 rounded-lg text-[13px] hover:bg-[var(--muted)] transition-colors cursor-pointer"
              onClick={() => {
                try { localStorage.setItem('opennovel-selected-project', p.project_id); } catch { /* ignore */ }
                window.dispatchEvent(new Event('opennovel-project-changed'));
                router.push(`/workspace?project=${encodeURIComponent(p.project_id)}`);
              }}
              style={{
                color: 'var(--foreground)',
                background: pathname.includes(p.project_id) ? 'color-mix(in srgb, var(--primary) 14%, transparent)' : 'transparent',
              }}
            >
              <span className="w-5 h-5 rounded flex items-center justify-center text-[10px] shrink-0" style={{ backgroundColor: 'color-mix(in srgb, var(--primary) 14%, transparent)', color: 'var(--primary)' }}>
                {(p.book_name || p.name || '书')[0]}
              </span>
              <span className="truncate flex-1">{p.book_name || p.name || '未命名项目'}</span>
              <span className="text-[10px]" style={{ color: 'var(--muted-foreground)' }}>
                {p.status === 'writing' ? '写作中' : (p.status || '')}
              </span>
              <button
                onClick={(e) => { e.stopPropagation(); setProjMoreId(projMoreId === p.project_id ? null : p.project_id); }}
                className="side-menu p-1 rounded-md opacity-0 group-hover:opacity-100 transition-opacity hover:bg-[var(--muted)]"
                title="项目操作"
              >
                <MoreHorizontal size={13} style={{ color: 'var(--muted-foreground)' }} />
              </button>
              {projMoreId === p.project_id && (
                <div
                  className="side-menu absolute top-full right-0 mt-0.5 w-36 rounded-lg shadow-lg border z-50 py-1"
                  style={{ backgroundColor: 'var(--card)', borderColor: 'var(--border)' }}
                >
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      const p = projMoreId ? projects.find((x) => x.project_id === projMoreId) : null;
                      setProjMoreId(null);
                      if (p) {
                        setEditForm({
                          name: p.book_name || p.name || '',
                          genre: p.genre || '',
                          style: p.style || '',
                          target_words: String(p.target_words ?? 500000),
                          chapter_words: String(p.chapter_words ?? 3000),
                        });
                        setEditProj(p);
                      }
                    }}
                    className="w-full flex items-center gap-2 px-3 py-1.5 text-[13px] hover:bg-[var(--muted)] transition-colors"
                    style={{ color: 'var(--foreground)' }}
                  >
                    <Pencil size={13} /> 编辑项目
                  </button>
                  <button
                    onClick={(e) => { e.stopPropagation(); setProjMoreId(null); setConfirmDel(projects.find((x) => x.project_id === projMoreId) || null); }}
                    className="w-full flex items-center gap-2 px-3 py-1.5 text-[13px] hover:bg-[var(--muted)] transition-colors"
                    style={{ color: '#E05D44' }}
                  >
                    <Trash2 size={13} /> 删除项目
                  </button>
                </div>
              )}
            </div>
          ))}
          {projects.length === 0 && (
            <button
              onClick={() => router.push('/projects')}
              className="w-full flex items-center gap-2 pl-3 pr-2 py-1.5 rounded-lg text-[13px] text-[var(--primary)] hover:bg-[var(--muted)] transition-colors"
            >
              <Plus size={13} /> 新建项目
            </button>
          )}
        </div>
      </div>

      {/* 底部：账号信息（点击展开设置群：模型管理 / 外观 / 通知 / 设置）+ 通知 */}
      <div className="relative p-2 border-t shrink-0" style={{ borderColor: 'var(--border)' }}>
        <div className="flex items-center gap-1">
          <button
            onClick={() => setAcctOpen(!acctOpen)}
            className="flex-1 flex items-center gap-2.5 px-2 py-2 rounded-lg hover:bg-[var(--muted)] transition-colors"
            style={{ background: acctOpen ? 'color-mix(in srgb, var(--muted) 70%, transparent)' : 'transparent' }}
          >
            <span className="w-7 h-7 rounded-full flex items-center justify-center text-xs font-semibold text-white" style={{ backgroundColor: 'var(--primary)' }}>
              {user.slice(0, 1).toUpperCase()}
            </span>
            <span className="flex-1 text-left text-sm truncate">{user}</span>
            <ChevronDown size={14} style={{ transform: acctOpen ? 'rotate(180deg)' : 'none', transition: 'transform .2s', color: 'var(--muted-foreground)' }} />
          </button>
          <button
            onClick={() => router.push('/notifications')}
            className="w-8 h-8 flex items-center justify-center rounded-lg hover:bg-[var(--muted)] transition-colors"
            style={{ color: 'var(--muted-foreground)', background: isActive('notifications') ? 'color-mix(in srgb, var(--primary) 14%, transparent)' : 'transparent', position: 'relative' }}
            title="通知"
          >
            <Bell size={15} />
            {unread > 0 && (
              <span className="absolute -top-0.5 -right-0.5 min-w-4 h-4 px-1 rounded-full flex items-center justify-center text-[10px] font-bold text-white"
                style={{ background: '#dc2626', fontSize: 9 }}>
                {unread > 99 ? '99+' : unread}
              </span>
            )}
          </button>
        </div>

        {/* 账号设置群：点击账号信息展开（对齐豆包工作 / TRAE Work） */}
        {acctOpen && (
          <div className="absolute bottom-full left-2 right-2 mb-1 rounded-xl border shadow-xl p-1.5 z-40" style={{ backgroundColor: 'var(--card)', borderColor: 'var(--border)' }}>
            <button
              onClick={() => { setAcctOpen(false); router.push('/models'); }}
              className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-[13px] hover:bg-[var(--muted)] transition-colors"
              style={{ color: 'var(--foreground)', background: isActive('models') ? 'color-mix(in srgb, var(--primary) 14%, transparent)' : 'transparent', fontWeight: isActive('models') ? 600 : 400 }}
            >
              <Cpu size={15} style={{ color: isActive('models') ? 'var(--primary)' : 'var(--muted-foreground)' }} />
              <span>模型管理</span>
              <span className="ml-auto text-[10px] px-1.5 py-0.5 rounded" style={{ background: 'color-mix(in srgb, var(--primary) 12%, transparent)', color: 'var(--primary)' }}>调度</span>
            </button>
            <button
              onClick={() => { setAcctOpen(false); setAppearanceOpen((v) => !v); }}
              className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-[13px] hover:bg-[var(--muted)] transition-colors"
              style={{ color: 'var(--foreground)', background: appearanceOpen ? 'color-mix(in srgb, var(--muted) 70%, transparent)' : 'transparent' }}
            >
              <Palette size={15} style={{ color: 'var(--muted-foreground)' }} />
              <span>外观</span>
              <span className="ml-auto flex items-center gap-1 text-[11px]" style={{ color: 'var(--muted-foreground)' }}>
                {theme === 'minimal' ? <><Sun size={12} /> 极简</> : theme === 'dark' ? <><Moon size={12} /> 暗黑</> : theme === 'book' ? <><BookOpen size={12} /> 书本</> : <><Monitor size={12} /> 赛博朋克</>}
              </span>
            </button>
            <button
              onClick={() => { setAcctOpen(false); router.push('/notifications'); }}
              className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-[13px] hover:bg-[var(--muted)] transition-colors"
              style={{ color: 'var(--foreground)', background: isActive('notifications') ? 'color-mix(in srgb, var(--primary) 14%, transparent)' : 'transparent', fontWeight: isActive('notifications') ? 600 : 400 }}
            >
              <Bell size={15} style={{ color: isActive('notifications') ? 'var(--primary)' : 'var(--muted-foreground)' }} />
              <span>通知</span>
            </button>
            <button
              onClick={() => { setAcctOpen(false); router.push('/settings'); }}
              className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-[13px] hover:bg-[var(--muted)] transition-colors"
              style={{ color: 'var(--foreground)', background: isActive('settings') ? 'color-mix(in srgb, var(--primary) 14%, transparent)' : 'transparent', fontWeight: isActive('settings') ? 600 : 400 }}
            >
              <Settings size={15} style={{ color: isActive('settings') ? 'var(--primary)' : 'var(--muted-foreground)' }} />
              <span>设置</span>
            </button>
          </div>
        )}

        {/* 外观设置面板（独立于账号设置群：4 主题单选，样式参考图2） */}
        {appearanceOpen && (
          <div className="absolute bottom-full left-2 right-2 mb-1 rounded-xl border shadow-xl p-3 z-40" style={{ backgroundColor: 'var(--card)', borderColor: 'var(--border)' }}>
            <div className="flex items-center gap-2 mb-2 px-1">
              <Palette size={14} style={{ color: 'var(--muted-foreground)' }} />
              <span className="text-[12px] font-semibold" style={{ color: 'var(--foreground)' }}>外观设置</span>
            </div>
            <div style={{ display: 'grid', gap: 2 }}>
              {([
                { key: 'minimal', label: '极简浅色', icon: <Sun size={15} />, pick: () => setTheme('minimal') },
                { key: 'dark', label: '暗黑', icon: <Moon size={15} />, pick: () => setTheme('dark') },
                { key: 'book', label: '书本', icon: <BookOpen size={15} />, pick: () => setTheme('book') },
                { key: 'cyberpunk', label: '赛博朋克', icon: <Monitor size={15} />, pick: () => setTheme('cyberpunk') },
              ] as { key: string; label: string; icon: React.ReactNode; pick: () => void }[]).map((o) => {
                const active = theme === o.key;
                return (
                  <button
                    key={o.key}
                    onClick={() => { o.pick(); setAppearanceOpen(false); }}
                    className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-[13px] hover:bg-[var(--muted)] transition-colors"
                    style={{ color: 'var(--foreground)' }}
                  >
                    <span style={{ color: active ? 'var(--primary)' : 'var(--muted-foreground)' }}>{o.icon}</span>
                    <span style={{ color: active ? 'var(--primary)' : 'var(--foreground)', fontWeight: active ? 600 : 400 }}>{o.label}</span>
                    <span className="ml-auto text-[13px]" style={{ color: active ? 'var(--primary)' : 'transparent' }}>✓</span>
                  </button>
                );
              })}
            </div>
          </div>
        )}
      </div>

      {/* 全局新建弹窗：新工作任务=六要素表单直接创建（对齐原型）；新对话=选择归属项目 */}
      {createKind && (
        <div
          onClick={() => setCreateKind(null)}
          className="fixed inset-0 z-50 flex items-center justify-center"
          style={{ backgroundColor: 'rgba(0,0,0,.45)', backdropFilter: 'blur(2px)' }}
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="rounded-xl shadow-2xl border p-5"
            style={{ backgroundColor: 'var(--card)', borderColor: 'var(--border)', width: createKind === 'task' ? 540 : 360, maxHeight: '88vh', overflow: 'auto' }}
          >
            {createKind === 'task' ? (
              <>
                <h3 className="text-base font-semibold mb-1" style={{ color: 'var(--foreground)', fontFamily: 'var(--font-serif)' }}>新建工作任务</h3>
                <p className="text-xs mb-4" style={{ color: 'var(--muted-foreground)' }}>
                  指派给伙伴，选好模式档与素材 —— 模型由自动调度接管，可设为定时。
                </p>
                {createErr && (
                  <div className="mb-3 px-3 py-2 rounded-lg text-xs" style={{ backgroundColor: 'color-mix(in srgb, #dc2626 10%, transparent)', color: '#dc2626' }}>
                    {createErr}
                  </div>
                )}
                <div className="grid grid-cols-2 gap-3 mb-4 text-sm">
                  <div className="col-span-2">
                    <label className="block text-xs mb-1" style={{ color: 'var(--muted-foreground)' }}>所属项目</label>
                    <select
                      value={taskForm.project_id || projects[0]?.project_id || ''}
                      onChange={(e) => setTaskForm({ ...taskForm, project_id: e.target.value })}
                      className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                      style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }}
                    >
                      {projects.map((p) => (
                        <option key={p.project_id} value={p.project_id}>{p.book_name || p.name || '未命名项目'}{p.project_id === (projects[0]?.project_id) ? '（当前项目）' : ''}</option>
                      ))}
                      {projects.length === 0 && <option value="">暂无项目</option>}
                    </select>
                  </div>
                  <div className="col-span-2">
                    <label className="block text-xs mb-1" style={{ color: 'var(--muted-foreground)' }}>任务名称</label>
                    <input
                      value={taskForm.title}
                      onChange={(e) => setTaskForm({ ...taskForm, title: e.target.value })}
                      placeholder="如：第 6 章 · 初稿"
                      className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                      style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }}
                    />
                  </div>
                  <div>
                    <label className="block text-xs mb-1" style={{ color: 'var(--muted-foreground)' }}>创作阶段</label>
                    <select
                      value={taskForm.phase}
                      onChange={(e) => setTaskForm({ ...taskForm, phase: e.target.value })}
                      className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                      style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }}
                    >
                      {['章节', '设定', '世界观', '大纲', '人物', '审校', '连载', '复盘'].map((s) => <option key={s}>{s}</option>)}
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs mb-1" style={{ color: 'var(--muted-foreground)' }}>模型</label>
                    <select
                      value={taskForm.model}
                      onChange={(e) => setTaskForm({ ...taskForm, model: e.target.value })}
                      className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                      style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }}
                    >
                      {['自动调度', 'DeepSeek-V3', 'DeepSeek-R1', 'GPT-4o', 'Gemini-2.5 Flash', '腾讯云 DeepSeek'].map((m) => <option key={m}>{m}</option>)}
                    </select>
                  </div>
                  <div className="col-span-2">
                    <label className="block text-xs mb-1" style={{ color: 'var(--muted-foreground)' }}>指派方式</label>
                    <div className="flex gap-2">
                      {(['伙伴', '小队'] as const).map((t) => (
                        <button
                          key={t}
                          onClick={() => setTaskForm({ ...taskForm, assign_type: t, assign_to: t === '伙伴' ? (Object.keys(partnersMap)[0] || '青鸾') : (Object.keys(squadsMap)[0] || '创作小队') })}
                          className="px-3 py-1.5 rounded-full text-xs transition-colors"
                          style={{
                            border: '1px solid', borderColor: taskForm.assign_type === t ? 'var(--primary)' : 'var(--border)',
                            backgroundColor: taskForm.assign_type === t ? 'color-mix(in srgb, var(--primary) 12%, transparent)' : 'transparent',
                            color: taskForm.assign_type === t ? 'var(--primary)' : 'var(--foreground)', fontWeight: taskForm.assign_type === t ? 600 : 400,
                          }}
                        >
                          {t === '伙伴' ? '伙伴 · 单点指派' : '小队 · 整队协作'}
                        </button>
                      ))}
                    </div>
                  </div>
                  <div className="col-span-2">
                    <label className="block text-xs mb-1" style={{ color: 'var(--muted-foreground)' }}>指派对象</label>
                    <select
                      value={taskForm.assign_to}
                      onChange={(e) => setTaskForm({ ...taskForm, assign_to: e.target.value })}
                      className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                      style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }}
                    >
                      {taskForm.assign_type === '伙伴'
                        ? (Object.keys(partnersMap).length ? Object.keys(partnersMap).map((n) => {
                            const p = partnersMap[n] || {};
                            return <option key={n}>{n} · {p.role || '伙伴'}</option>;
                          }) : ['青鸾', '墨渊', '拾光', '流萤', '夜枭', '白泽', '星尘'].map((n) => <option key={n}>{n}</option>))
                        : (Object.keys(squadsMap).length ? Object.keys(squadsMap).map((n) => <option key={n}>{n}</option>) : <option>创作小队</option>)}
                    </select>
                  </div>
                  <div className="col-span-2">
                    <label className="block text-xs mb-1" style={{ color: 'var(--muted-foreground)' }}>模式档</label>
                    <div className="flex gap-2">
                      {(['快速', '均衡', '极致'] as const).map((t) => (
                        <button
                          key={t}
                          onClick={() => setTaskForm({ ...taskForm, tier: t })}
                          className="px-3 py-1.5 rounded-full text-xs transition-colors"
                          style={{
                            border: '1px solid', borderColor: taskForm.tier === t ? 'var(--primary)' : 'var(--border)',
                            backgroundColor: taskForm.tier === t ? 'color-mix(in srgb, var(--primary) 12%, transparent)' : 'transparent',
                            color: taskForm.tier === t ? 'var(--primary)' : 'var(--foreground)', fontWeight: taskForm.tier === t ? 600 : 400,
                          }}
                        >
                          {t}
                        </button>
                      ))}
                    </div>
                  </div>
                  <div className="col-span-2">
                    <label className="block text-xs mb-1" style={{ color: 'var(--muted-foreground)' }}>挂素材（可选）</label>
                    <input
                      value={taskForm.asset}
                      onChange={(e) => setTaskForm({ ...taskForm, asset: e.target.value })}
                      placeholder="选择章节 / 资源 / 图片…"
                      className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                      style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }}
                    />
                  </div>
                  <div className="col-span-2">
                    <label className="block text-xs mb-1" style={{ color: 'var(--muted-foreground)' }}>技能（可选）</label>
                    <select
                      value={taskForm.skill}
                      onChange={(e) => setTaskForm({ ...taskForm, skill: e.target.value })}
                      className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                      style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }}
                    >
                      <option value="">不使用技能</option>
                      {['黄金三章打磨', '爽点节奏', '伏笔管理', '文风仿写'].map((s) => <option key={s}>{s}</option>)}
                    </select>
                  </div>
                  <div className="col-span-2">
                    <label className="block text-xs mb-1" style={{ color: 'var(--muted-foreground)' }}>设为定时</label>
                    <select
                      value={taskForm.sched}
                      onChange={(e) => setTaskForm({ ...taskForm, sched: e.target.value })}
                      className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                      style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }}
                    >
                      <option value="">不设定时</option>
                      {['仅执行一次', '每日', '每周', '自定义周期'].map((s) => <option key={s}>{s}</option>)}
                    </select>
                    {taskForm.sched === '自定义周期' && (
                      <input
                        value={taskForm.cron}
                        onChange={(e) => setTaskForm({ ...taskForm, cron: e.target.value })}
                        placeholder="cron 表达式，如 0 9 * * *"
                        className="w-full mt-1.5 px-3 py-2 rounded-lg text-sm outline-none"
                        style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }}
                      />
                    )}
                  </div>
                </div>
                <div className="flex justify-end gap-2">
                  <button onClick={() => setCreateKind(null)} className="px-4 py-2 rounded-lg text-sm" style={{ border: '1px solid var(--border)', color: 'var(--foreground)' }}>取消</button>
                  <button
                    onClick={doCreateTask}
                    disabled={createBusy || !projects.length}
                    className="px-4 py-2 rounded-lg text-sm font-medium disabled:opacity-50"
                    style={{ backgroundColor: 'var(--primary)', color: 'var(--primary-foreground)' }}
                  >
                    {createBusy ? '创建中…' : '创建并开始'}
                  </button>
                </div>
              </>
            ) : (
              <>
                <h3 className="text-base font-semibold mb-1" style={{ color: 'var(--foreground)', fontFamily: 'var(--font-serif)' }}>新建对话</h3>
                <p className="text-xs mb-4" style={{ color: 'var(--muted-foreground)' }}>
                  选择所属项目与对话主题 —— 对话上下文按项目聚合。
                </p>
                {createErr && (
                  <div className="mb-3 px-3 py-2 rounded-lg text-xs" style={{ backgroundColor: 'color-mix(in srgb, #dc2626 10%, transparent)', color: '#dc2626' }}>
                    {createErr}
                  </div>
                )}
                <div className="space-y-3 mb-4 text-sm">
                  <div>
                    <label className="block text-xs mb-1" style={{ color: 'var(--muted-foreground)' }}>所属项目</label>
                    <select
                      value={dialogForm.project_id || projects[0]?.project_id || ''}
                      onChange={(e) => setDialogForm({ ...dialogForm, project_id: e.target.value })}
                      className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                      style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }}
                    >
                      {projects.map((p) => (
                        <option key={p.project_id} value={p.project_id}>{p.book_name || p.name || '未命名项目'}{p.project_id === projects[0]?.project_id ? '（当前项目）' : ''}</option>
                      ))}
                      {projects.length === 0 && <option value="">暂无项目</option>}
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs mb-1" style={{ color: 'var(--muted-foreground)' }}>对话主题</label>
                    <input
                      value={dialogForm.title}
                      onChange={(e) => setDialogForm({ ...dialogForm, title: e.target.value })}
                      placeholder="如：第 6 章情节讨论"
                      className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                      style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }}
                    />
                  </div>
                  <div>
                    <label className="block text-xs mb-1" style={{ color: 'var(--muted-foreground)' }}>对话伙伴（可选）</label>
                    <select
                      value={dialogForm.partner}
                      onChange={(e) => setDialogForm({ ...dialogForm, partner: e.target.value })}
                      className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                      style={{ border: '1px solid var(--border)', backgroundColor: 'var(--input)', color: 'var(--foreground)' }}
                    >
                      <option value="">自由对话（策划）</option>
                      {Object.keys(partnersMap).length
                        ? Object.keys(partnersMap).map((n) => { const p = partnersMap[n] || {}; return <option key={n}>{n} · {p.role || '伙伴'}</option>; })
                        : ['青鸾', '墨渊', '拾光'].map((n) => <option key={n}>{n}</option>)}
                    </select>
                  </div>
                </div>
                <div className="flex justify-end gap-2">
                  <button onClick={() => setCreateKind(null)} className="px-4 py-2 rounded-lg text-sm" style={{ border: '1px solid var(--border)', color: 'var(--foreground)' }}>取消</button>
                  <button
                    onClick={doCreateDialog}
                    disabled={createBusy || !projects.length}
                    className="px-4 py-2 rounded-lg text-sm font-medium disabled:opacity-50"
                    style={{ backgroundColor: 'var(--primary)', color: 'var(--primary-foreground)' }}
                  >
                    {createBusy ? '创建中…' : '创建对话'}
                  </button>
                </div>
              </>
            )}
          </div>
        </div>
      )}

      {/* 编辑项目 · 弹窗 */}
      {editProj && (
        <div
          className="fixed inset-0 z-[100] flex items-center justify-center"
          style={{ backgroundColor: 'rgba(0,0,0,0.35)' }}
          onClick={() => setEditProj(null)}
        >
          <div
            className="w-96 rounded-xl shadow-lg border p-5"
            style={{ backgroundColor: 'var(--card)', borderColor: 'var(--border)' }}
            onClick={(e) => e.stopPropagation()}
          >
            <h3 className="text-base font-semibold" style={{ color: 'var(--foreground)' }}>编辑项目</h3>
            <div className="mt-3 space-y-3">
              <div>
                <label className="block text-[12px] mb-1" style={{ color: 'var(--muted-foreground)' }}>书名</label>
                <input
                  value={editForm.name}
                  onChange={(e) => setEditForm((f) => ({ ...f, name: e.target.value }))}
                  className="w-full px-2.5 py-1.5 text-sm rounded-lg border focus:outline-none"
                  style={{ borderColor: 'var(--border)', backgroundColor: 'var(--background)', color: 'var(--foreground)' }}
                />
              </div>
              <div className="flex gap-2">
                <div className="flex-1">
                  <label className="block text-[12px] mb-1" style={{ color: 'var(--muted-foreground)' }}>类型</label>
                  <input
                    value={editForm.genre}
                    onChange={(e) => setEditForm((f) => ({ ...f, genre: e.target.value }))}
                    placeholder="如：玄幻 / 都市 / 科幻"
                    className="w-full px-2.5 py-1.5 text-sm rounded-lg border focus:outline-none"
                    style={{ borderColor: 'var(--border)', backgroundColor: 'var(--background)', color: 'var(--foreground)' }}
                  />
                </div>
                <div className="flex-1">
                  <label className="block text-[12px] mb-1" style={{ color: 'var(--muted-foreground)' }}>风格</label>
                  <input
                    value={editForm.style}
                    onChange={(e) => setEditForm((f) => ({ ...f, style: e.target.value }))}
                    placeholder="如：热血 / 轻松"
                    className="w-full px-2.5 py-1.5 text-sm rounded-lg border focus:outline-none"
                    style={{ borderColor: 'var(--border)', backgroundColor: 'var(--background)', color: 'var(--foreground)' }}
                  />
                </div>
              </div>
              <div className="flex gap-2">
                <div className="flex-1">
                  <label className="block text-[12px] mb-1" style={{ color: 'var(--muted-foreground)' }}>目标字数</label>
                  <input
                    type="number"
                    value={editForm.target_words}
                    onChange={(e) => setEditForm((f) => ({ ...f, target_words: e.target.value }))}
                    className="w-full px-2.5 py-1.5 text-sm rounded-lg border focus:outline-none"
                    style={{ borderColor: 'var(--border)', backgroundColor: 'var(--background)', color: 'var(--foreground)' }}
                  />
                </div>
                <div className="flex-1">
                  <label className="block text-[12px] mb-1" style={{ color: 'var(--muted-foreground)' }}>每章字数</label>
                  <input
                    type="number"
                    value={editForm.chapter_words}
                    onChange={(e) => setEditForm((f) => ({ ...f, chapter_words: e.target.value }))}
                    className="w-full px-2.5 py-1.5 text-sm rounded-lg border focus:outline-none"
                    style={{ borderColor: 'var(--border)', backgroundColor: 'var(--background)', color: 'var(--foreground)' }}
                  />
                </div>
              </div>
            </div>
            <div className="mt-4 flex justify-end gap-2">
              <button
                onClick={() => setEditProj(null)}
                className="px-3 py-1.5 text-sm rounded-lg border hover:bg-[var(--muted)] transition-colors"
                style={{ borderColor: 'var(--border)', color: 'var(--foreground)' }}
              >
                取消
              </button>
              <button
                onClick={async () => {
                  if (!editProj) return;
                  setEditBusy(true);
                  try {
                    const updated = await api.updateProject(editProj.project_id, {
                      name: editForm.name || undefined,
                      genre: editForm.genre || undefined,
                      style: editForm.style || undefined,
                      target_words: editForm.target_words ? Number(editForm.target_words) : undefined,
                      chapter_words: editForm.chapter_words ? Number(editForm.chapter_words) : undefined,
                    });
                    setProjects((list) => list.map((x) => (x.project_id === editProj.project_id ? { ...x, ...updated.project } : x)));
                    setEditProj(null);
                  } catch {
                    alert('保存失败，请稍后重试');
                  } finally {
                    setEditBusy(false);
                  }
                }}
                disabled={editBusy}
                className="px-3 py-1.5 text-sm rounded-lg text-white disabled:opacity-50"
                style={{ backgroundColor: 'var(--primary)' }}
              >
                {editBusy ? '保存中…' : '保存'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 删除项目 · 二次确认 */}
      {confirmDel && (
        <div
          className="fixed inset-0 z-[100] flex items-center justify-center"
          style={{ backgroundColor: 'rgba(0,0,0,0.35)' }}
          onClick={() => setConfirmDel(null)}
        >
          <div
            className="w-96 rounded-xl shadow-lg border p-5"
            style={{ backgroundColor: 'var(--card)', borderColor: 'var(--border)' }}
            onClick={(e) => e.stopPropagation()}
          >
            <h3 className="text-base font-semibold" style={{ color: 'var(--foreground)' }}>删除项目</h3>
            <p className="mt-2 text-sm leading-relaxed" style={{ color: 'var(--muted-foreground)' }}>
              确定将《{confirmDel.book_name || confirmDel.name}》移入回收站？项目将在回收站保留 90 天，到期自动清空；期间可随时恢复。
            </p>
            <div className="mt-4 flex justify-end gap-2">
              <button
                onClick={() => setConfirmDel(null)}
                className="px-3 py-1.5 text-sm rounded-lg border hover:bg-[var(--muted)] transition-colors"
                style={{ borderColor: 'var(--border)', color: 'var(--foreground)' }}
              >
                取消
              </button>
              <button
                onClick={async () => {
                  if (!confirmDel) return;
                  setDelBusy(true);
                  try {
                    await api.deleteProject(confirmDel.project_id);
                    setProjects((list) => list.filter((x) => x.project_id !== confirmDel.project_id));
                    setConfirmDel(null);
                  } catch {
                    alert('删除失败，请稍后重试');
                  } finally {
                    setDelBusy(false);
                  }
                }}
                disabled={delBusy}
                className="px-3 py-1.5 text-sm rounded-lg text-white disabled:opacity-50"
                style={{ backgroundColor: '#E05D44' }}
              >
                {delBusy ? '删除中…' : '移入回收站'}
              </button>
            </div>
          </div>
        </div>
      )}
    </aside>
  );
}
