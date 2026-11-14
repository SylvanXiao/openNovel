'use client';

import { useEffect } from 'react';
import { useAppStore } from '@/store';

interface ChapterCatalogProps {
  /** 点击章节 → 编辑区切换（外部经 externalChapterRequest 驱动） */
  onOpenChapter?: (volume: number, chapter: number, title: string) => void;
  /** 当前编辑章节（用于高亮 + 「初稿中」状态） */
  current?: { volume: number; chapter: number } | null;
}

/**
 * 小说内容 Tab 中间栏 —— 对齐原型 v-novel 的 nchs「章节目录」：
 * 纯目录列表（章号 + 标题 + 状态·字数），当前章节高亮，待写章节置灰。
 * 不含项目资源 / 待建模块 / 导出 / 设置（那些不属于章节目录）。
 */
export function ChapterCatalog({ onOpenChapter, current }: ChapterCatalogProps) {
  const { currentProject, chaptersList, chaptersLoading, loadChaptersList } = useAppStore();

  useEffect(() => {
    if (currentProject?.project_id) {
      loadChaptersList(currentProject.project_id);
    }
  }, [currentProject?.project_id, loadChaptersList]);

  const sorted = [...chaptersList].sort(
    (a, b) => a.volume - b.volume || a.chapter - b.chapter
  );

  const isCurrent = (c: { volume: number; chapter: number }) =>
    !!current && current.volume === c.volume && current.chapter === c.chapter;

  return (
    <aside
      className="w-56 h-full border-r flex flex-col shrink-0"
      style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
    >
      {/* 章节目录头：对齐原型 nchd */}
      <div
        className="px-4 py-3 border-b flex items-center justify-between shrink-0"
        style={{ borderColor: 'var(--border)' }}
      >
        <span className="font-medium text-sm" style={{ color: 'var(--foreground)' }}>
          章节目录
        </span>
        <span className="text-xs opacity-60" style={{ color: 'var(--muted-foreground)' }}>
          {sorted.length} 章
        </span>
      </div>

      {/* 章节列表：对齐原型 nci / nci.on / nci.dim */}
      <div className="flex-1 overflow-y-auto p-2 space-y-0.5">
        {sorted.length === 0 ? (
          <div className="p-4 text-center text-sm opacity-60">
            {chaptersLoading
              ? '加载中…'
              : currentProject
                ? '暂无章节，说「写第一章」开始创作'
                : '请先选择或创建项目'}
          </div>
        ) : (
          sorted.map((c) => {
            const cur = isCurrent(c);
            const hasContent = c.word_count > 0;
            // 状态由后端按真实产物给出（reviewed / draft / empty）。
            // 原先"选中=初稿中、切走=已完成"只是前端按当前章节推测，同一章会来回跳。
            const status =
              (c as any).status === 'reviewed' ? '已审校'
                : (c as any).status === 'draft' ? '初稿'
                  : (c as any).status === 'empty' ? '待写'
                    : hasContent ? '初稿' : '待写';
            const dim = !hasContent && !cur;
            return (
              <button
                key={`${c.volume}-${c.chapter}`}
                onClick={() => onOpenChapter?.(c.volume, c.chapter, c.title)}
                className={`w-full flex flex-col gap-0.5 px-3 py-2 rounded-lg text-left text-sm transition-colors ${dim ? 'opacity-45' : ''} ${cur ? '' : 'hover:bg-[var(--muted)]'}`}
                style={
                  cur
                    ? {
                        backgroundColor: 'color-mix(in srgb, var(--primary) 12%, transparent)',
                        fontWeight: 500,
                      }
                    : undefined
                }
              >
                {/* 原来「第 N 章 + 标题 + 状态·字数」挤在一行，210px 的目录里标题只剩一个字；
                    改成两行，标题独占一行才能认出是哪一章 */}
                <div className="flex items-baseline gap-2 min-w-0 w-full">
                  <b
                    className="shrink-0 text-xs font-semibold"
                    style={{ color: 'var(--primary)' }}
                  >
                    第 {c.chapter} 章
                  </b>
                  <span className="truncate min-w-0 flex-1" style={{ color: 'var(--foreground)' }}>
                    {c.title}
                  </span>
                </div>
                <em className="text-xs not-italic opacity-60">
                  {status}
                  {(hasContent || cur) && ` · ${c.word_count.toLocaleString()} 字`}
                </em>
              </button>
            );
          })
        )}
      </div>
    </aside>
  );
}
