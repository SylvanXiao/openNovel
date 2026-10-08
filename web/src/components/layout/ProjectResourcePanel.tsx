'use client';

import { useEffect, useMemo, useState } from 'react';
import {
  Users, Globe, ListTree, GitCompareArrows, Settings, Check, AlertCircle,
  BookOpen, Download, ChevronRight, FolderOpen
} from 'lucide-react';
import { useAppStore } from '@/store';

interface ProjectResourcePanelProps {
  projectName?: string;
  genre?: string;
  onOpenChapter?: (volume: number, chapter: number, title: string) => void;
  onOpenModelSettings?: () => void;
  onOpenVersions?: () => void;
}

/**
 * 项目资源列（对齐原型中间栏）：
 * 项目头 + 目录（卷/章节/字数）+ 资源模块状态（角色/世界观/大纲/版本管理）+ 导出作品/设置
 */
export function ProjectResourcePanel({
  projectName,
  genre,
  onOpenChapter,
  onOpenModelSettings,
  onOpenVersions,
}: ProjectResourcePanelProps) {
  const { currentProject, chaptersList, chaptersLoading } = useAppStore();
  const projectId = currentProject?.project_id;

  const [resources, setResources] = useState({
    hasCharacters: false, characterCount: 0,
    hasWorldview: false,
    hasOutline: false, outlineChapters: 0,
  });

  useEffect(() => {
    if (!projectId) return;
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
  }, [projectId]);

  const totalWords = useMemo(
    () => chaptersList.reduce((s, c) => s + (Number(c.word_count) || 0), 0),
    [chaptersList]
  );

  const volumeMap = useMemo(() => {
    const map: Record<number, { title: string; word_count: number; has_title?: boolean; chapter?: number }[]> = {};
    chaptersList.forEach((c) => {
      if (!map[c.volume]) map[c.volume] = [];
      map[c.volume].push(c as { title: string; word_count: number; has_title?: boolean; chapter?: number });
    });
    return map;
  }, [chaptersList]);

  const MODULES: { key: 'characters' | 'worldview' | 'outline'; icon: typeof Users; title: string; done: boolean; label: string }[] = [
    {
      key: 'characters', icon: Users, title: '角色档案',
      done: resources.hasCharacters,
      label: resources.hasCharacters ? `已建 ${resources.characterCount} 个角色` : '待建',
    },
    {
      key: 'worldview', icon: Globe, title: '世界观设定',
      done: resources.hasWorldview,
      label: resources.hasWorldview ? '已建立' : '待建',
    },
    {
      key: 'outline', icon: ListTree, title: '章节规划',
      done: resources.hasOutline,
      label: resources.hasOutline ? `已规划 ${resources.outlineChapters} 章` : '待建',
    },
  ];

  return (
    <aside
      className="flex flex-col shrink-0 h-full"
      style={{ width: 240, backgroundColor: 'var(--card)', borderRight: '1px solid var(--border)' }}
    >
      <div className="flex-1 overflow-y-auto">
        {/* 项目头 */}
        <div className="px-4 py-3 border-b" style={{ borderColor: 'var(--border)' }}>
          <div className="text-xs font-medium tracking-wide mb-1" style={{ color: 'var(--muted-foreground)' }}>项目资源</div>
          <div className="font-semibold text-sm truncate" style={{ color: 'var(--foreground)' }}>{projectName || '未命名项目'}</div>
          <div className="text-xs mt-0.5 truncate" style={{ color: 'var(--muted-foreground)' }}>{genre || '未设置类型'}</div>
        </div>

        {/* 目录：卷 / 章节 / 字数 */}
        <div className="px-4 py-3 border-b" style={{ borderColor: 'var(--border)' }}>
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-medium" style={{ color: 'var(--muted-foreground)' }}>目录</span>
            <span className="text-xs" style={{ color: 'var(--muted-foreground)' }}>
              {chaptersList.length} 章 · {totalWords.toLocaleString()} 字
            </span>
          </div>
          {chaptersLoading ? (
            <div className="text-xs py-2" style={{ color: 'var(--muted-foreground)' }}>加载中...</div>
          ) : chaptersList.length === 0 ? (
            <div className="text-xs py-2" style={{ color: 'var(--muted-foreground)' }}>暂无章节，去「小说内容」开始创作</div>
          ) : (
            <div className="space-y-2">
              {Object.keys(volumeMap).sort((a, b) => Number(a) - Number(b)).map((vol) => (
                <div key={vol}>
                  <div className="flex items-center justify-between text-xs font-medium mb-1" style={{ color: 'var(--foreground)' }}>
                    <span className="flex items-center gap-1"><ChevronRight size={12} /> 第 {vol} 卷</span>
                    <span style={{ color: 'var(--muted-foreground)' }}>{volumeMap[Number(vol)].length} 章</span>
                  </div>
                  <div className="space-y-0.5">
                    {volumeMap[Number(vol)].map((c) => (
                      <button
                        key={`${vol}-${c.title}-${(c as any).chapter ?? ''}`}
                        onClick={() => onOpenChapter?.(Number(vol), (c as any).chapter ?? 1, c.title || '')}
                        className="w-full flex items-center justify-between gap-2 px-2 py-1 rounded-md hover:bg-[var(--muted)] text-left"
                      >
                        <span className="text-xs truncate flex items-center gap-1">
                          <BookOpen size={11} style={{ color: 'var(--muted-foreground)' }} />
                          {c.title || `第 ${c.has_title ? '' : ''}章`}
                        </span>
                        <span className="text-[11px] shrink-0" style={{ color: 'var(--muted-foreground)' }}>
                          {Number(c.word_count).toLocaleString()} 字
                        </span>
                      </button>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* 资源模块状态 */}
        <div className="px-4 py-3 border-b" style={{ borderColor: 'var(--border)' }}>
          <div className="space-y-1">
            {MODULES.map((m) => {
              const Icon = m.icon;
              return (
                <div key={m.key} className="flex items-center justify-between py-1">
                  <span className="flex items-center gap-1.5 text-xs" style={{ color: 'var(--foreground)' }}>
                    <Icon size={13} style={{ color: 'var(--muted-foreground)' }} /> {m.title}
                  </span>
                  {m.done ? (
                    <span className="flex items-center gap-1 text-[11px]" style={{ color: '#22c55e' }}>
                      <Check size={11} /> {m.label}
                    </span>
                  ) : (
                    <span className="flex items-center gap-1 text-[11px]" style={{ color: 'var(--muted-foreground)' }}>
                      <AlertCircle size={11} /> 待建
                    </span>
                  )}
                </div>
              );
            })}
            <div className="flex items-center justify-between py-1">
              <span className="flex items-center gap-1.5 text-xs" style={{ color: 'var(--foreground)' }}>
                <GitCompareArrows size={13} style={{ color: 'var(--muted-foreground)' }} /> 版本管理
              </span>
              <button
                onClick={onOpenVersions}
                className="text-[11px] px-1.5 py-0.5 rounded hover:bg-[var(--muted)]"
                style={{ color: 'var(--primary)' }}
              >
                对比
              </button>
            </div>
          </div>
        </div>

        {/* 导出作品 / 设置 */}
        <div className="px-4 py-3">
          <button className="w-full flex items-center gap-1.5 text-xs py-1.5 hover:bg-[var(--muted)] rounded-md"
            style={{ color: 'var(--muted-foreground)' }}>
            <Download size={13} /> 导出作品
          </button>
          <button onClick={onOpenModelSettings}
            className="w-full flex items-center gap-1.5 text-xs py-1.5 hover:bg-[var(--muted)] rounded-md"
            style={{ color: 'var(--muted-foreground)' }}>
            <Settings size={13} /> 设置
          </button>
        </div>
      </div>

      {/* 底部：写作统计 */}
      <div className="px-4 py-2 border-t" style={{ borderColor: 'var(--border)' }}>
        <div className="flex items-center gap-1.5 text-[11px]" style={{ color: 'var(--muted-foreground)' }}>
          <FolderOpen size={12} />
          <span>写作</span>
          <span className="ml-auto">总字数 {totalWords.toLocaleString()} / 500,000</span>
        </div>
      </div>
    </aside>
  );
}
