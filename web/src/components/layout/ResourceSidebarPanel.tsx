'use client';

import { useEffect, useState } from 'react';
import { Users, Globe, ListTree, Settings, Check, AlertCircle, Cpu, FolderOpen, Loader2 } from 'lucide-react';
import { useAppStore } from '@/store';
import type { WorkbenchPanel } from './ActivityBar';

interface ResourceState {
  hasCharacters: boolean;
  characterCount: number;
  hasWorldview: boolean;
  hasOutline: boolean;
  outlineChapters: number;
}

interface ResourceSidebarPanelProps {
  panel: WorkbenchPanel;
  projectName?: string;
  onOpenResourcePanel?: (type: 'characters' | 'worldview' | 'outline') => void;
  onOpenModelSettings?: () => void;
}

const RESOURCE_META: Record<
  'characters' | 'worldview' | 'outline',
  { icon: typeof Users; title: string; desc: string; resource: 'characters' | 'worldview' | 'outline' }
> = {
  characters: {
    icon: Users,
    title: '角色档案',
    desc: '角色设定 · 人物关系 · 成长弧线',
    resource: 'characters',
  },
  worldview: {
    icon: Globe,
    title: '世界观',
    desc: '时代背景 · 地理 · 规则体系',
    resource: 'worldview',
  },
  outline: {
    icon: ListTree,
    title: '大纲',
    desc: '卷章规划 · 剧情走向 · 关键节点',
    resource: 'outline',
  },
};

/**
 * 侧栏资源面板（AI 工作台结构）：
 * 由左侧活动栏切换，直接展示角色 / 世界观 / 大纲资源内容（无弹窗依赖）
 */
export function ResourceSidebarPanel({
  panel,
  projectName,
  onOpenResourcePanel,
  onOpenModelSettings,
}: ResourceSidebarPanelProps) {
  const { currentProject } = useAppStore();
  const projectId = currentProject?.project_id;
  const [resources, setResources] = useState<ResourceState>({
    hasCharacters: false,
    characterCount: 0,
    hasWorldview: false,
    hasOutline: false,
    outlineChapters: 0,
  });
  // 资源详情（防御式：按后端返回结构自适应渲染）
  const [detail, setDetail] = useState<any[] | Record<string, any> | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  useEffect(() => {
    if (!projectId || panel === 'settings') return;
    let cancelled = false;
    (async () => {
      try {
        const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8003';
        const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null;
        const res = await fetch(`${apiUrl}/projects/${projectId}/resources`, {
          headers: token ? { Authorization: `Bearer ${token}` } : {},
        });
        if (res.ok && !cancelled) {
          const data = await res.json();
          setResources({
            hasCharacters: !!(data.has_characters ?? data.hasCharacters),
            characterCount: data.character_count ?? data.characterCount ?? 0,
            hasWorldview: !!(data.has_worldview ?? data.hasWorldview),
            hasOutline: !!(data.has_outline ?? data.hasOutline),
            outlineChapters: data.outline_chapters ?? data.outlineChapters ?? 0,
          });
        }
      } catch (e) {
        console.error('Failed to fetch resources:', e);
      }
    })();
    return () => { cancelled = true; };
  }, [projectId, panel]);

  // 拉取资源详情（角色/世界观/大纲）
  useEffect(() => {
    if (!projectId || panel === 'settings') return;
    let cancelled = false;
    setDetailLoading(true);
    setDetail(null);
    (async () => {
      try {
        const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8003';
        const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null;
        let endpoint = '';
        if (panel === 'characters') endpoint = `/projects/${projectId}/characters/list`;
        else if (panel === 'worldview') endpoint = `/projects/${projectId}/worldview`;
        else endpoint = `/projects/${projectId}/outline/list`;
        const res = await fetch(`${apiUrl}${endpoint}`, {
          headers: token ? { Authorization: `Bearer ${token}` } : {},
        });
        if (res.ok && !cancelled) {
          const data = await res.json();
          setDetail(data?.data ?? data?.items ?? data?.characters ?? data?.entries ?? data);
        }
      } catch (e) {
        console.error('Failed to fetch resource detail:', e);
      } finally {
        if (!cancelled) setDetailLoading(false);
      }
    })();
    return () => { cancelled = true; };
  }, [projectId, panel]);

  // 设置面板：项目信息 + 模型设置
  if (panel === 'settings') {
    return (
      <aside
        className="flex flex-col shrink-0"
        style={{ width: 224, backgroundColor: 'var(--card)', borderRight: '1px solid var(--border)' }}
      >
        <div className="flex items-center gap-2 px-4 py-3 border-b" style={{ borderColor: 'var(--border)' }}>
          <Settings size={16} style={{ color: 'var(--primary)' }} />
          <span className="font-medium text-sm">设置</span>
        </div>
        <div className="flex-1 overflow-y-auto p-3 space-y-4">
          {projectName && (
            <div className="rounded-lg p-3" style={{ backgroundColor: 'var(--muted)' }}>
              <div className="text-xs opacity-60 mb-1">当前项目</div>
              <div className="text-sm font-medium flex items-center gap-1.5">
                <FolderOpen size={14} />
                <span className="truncate">{projectName}</span>
              </div>
            </div>
          )}
          <div>
            <div className="text-xs opacity-60 mb-2">模型配置</div>
            <button
              onClick={onOpenModelSettings}
              className="w-full flex items-center gap-2 px-3 py-2 rounded-lg border hover:bg-[var(--muted)] transition-colors"
              style={{ borderColor: 'var(--border)' }}
            >
              <Cpu size={16} style={{ color: 'var(--accent)' }} />
              <span className="text-sm">模型设置</span>
            </button>
          </div>
          <div className="text-xs opacity-50 leading-relaxed">
            <p>· 导出作品在「目录」面板底部</p>
            <p>· 主题切换在顶部工具栏</p>
          </div>
        </div>
      </aside>
    );
  }

  const meta = RESOURCE_META[panel as 'characters' | 'worldview' | 'outline'];
  const Icon = meta.icon;
  const state =
    panel === 'characters'
      ? { done: resources.hasCharacters, label: resources.hasCharacters ? `已建 ${resources.characterCount} 个角色` : '待建' }
      : panel === 'worldview'
        ? { done: resources.hasWorldview, label: resources.hasWorldview ? '已建立' : '待建' }
        : { done: resources.hasOutline, label: resources.hasOutline ? `已规划 ${resources.outlineChapters} 章` : '待建' };

  // 详情条目归一化（数组 / 对象两种结构）
  const items = Array.isArray(detail) ? detail : detail ? [detail] : [];

  return (
    <aside
      className="flex flex-col shrink-0"
      style={{ width: 224, backgroundColor: 'var(--card)', borderRight: '1px solid var(--border)' }}
    >
      <div className="flex items-center gap-2 px-4 py-3 border-b" style={{ borderColor: 'var(--border)' }}>
        <Icon size={16} style={{ color: 'var(--primary)' }} />
        <span className="font-medium text-sm">{meta.title}</span>
      </div>
      <div className="flex-1 overflow-y-auto p-3">
        {detailLoading ? (
          <div className="flex items-center justify-center py-6 text-xs opacity-60">
            <Loader2 size={14} className="animate-spin mr-2" />
            加载中...
          </div>
        ) : items.length > 0 ? (
          <div className="space-y-2">
            {items.slice(0, 12).map((item, i) => {
              const title =
                (typeof item === 'object' && item !== null)
                  ? (item.name ?? item.title ?? item.volume_name ?? item.entry ?? `条目 ${i + 1}`)
                  : String(item);
              const desc =
                (typeof item === 'object' && item !== null)
                  ? (item.description ?? item.overview ?? item.summary ?? item.role ?? '')
                  : '';
              return (
                <div
                  key={i}
                  className="rounded-lg p-2.5"
                  style={{ backgroundColor: 'var(--muted)', border: '1px solid var(--border)' }}
                >
                  <div className="text-sm font-medium truncate">{String(title)}</div>
                  {desc && <div className="text-xs opacity-60 mt-0.5 line-clamp-2">{String(desc)}</div>}
                </div>
              );
            })}
          </div>
        ) : (
          <div
            className="rounded-xl p-4 mb-3"
            style={{ backgroundColor: 'var(--muted)', border: '1px solid var(--border)' }}
          >
            <div className="flex items-center gap-2 mb-1">
              <Icon size={18} style={{ color: 'var(--primary)' }} />
              <span className="font-medium">{meta.title}</span>
            </div>
            <div className="text-xs opacity-60 mb-3">{meta.desc}</div>
            <div className="flex items-center gap-1.5 text-xs mb-3">
              {state.done ? (
                <>
                  <Check size={12} style={{ color: '#22c55e' }} />
                  <span style={{ color: '#22c55e' }}>{state.label}</span>
                </>
              ) : (
                <>
                  <AlertCircle size={12} style={{ color: 'var(--muted-foreground)' }} />
                  <span style={{ color: 'var(--muted-foreground)' }}>{state.label}</span>
                </>
              )}
            </div>
            <button
              onClick={() => onOpenResourcePanel?.(meta.resource)}
              className="w-full flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg text-sm font-medium transition-opacity hover:opacity-90"
              style={{ backgroundColor: 'var(--primary)', color: 'var(--primary-foreground)' }}
            >
              打开{meta.title}面板
            </button>
          </div>
        )}
        {!state.done && items.length === 0 && !detailLoading && (
          <p className="text-xs opacity-50 leading-relaxed">
            尚未创建{meta.title}。点击上方按钮，让 AI 团队协助建立。
          </p>
        )}
      </div>
    </aside>
  );
}
