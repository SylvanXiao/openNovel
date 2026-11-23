'use client';

import { useEffect, useMemo, useState } from 'react';
import { useAppStore } from '@/store';
import { api, type ChapterHealthEntry, type ChapterHealthSummary } from '@/lib/api';

interface ChapterCatalogProps {
  /** 点击章节 → 编辑区切换（外部经 externalChapterRequest 驱动） */
  onOpenChapter?: (volume: number, chapter: number, title: string) => void;
  /** 当前编辑章节（用于高亮 + 「初稿中」状态） */
  current?: { volume: number; chapter: number } | null;
}

// 徽标优先级：阻断类在前，警告类次之；目录行宽有限，只展示前两个
const FLAG_BADGES: Record<string, { label: string; tone: 'block' | 'warn' | 'muted' }> = {
  below_platform_min: { label: '字数不足', tone: 'block' },
  withdrawn: { label: '已撤回', tone: 'block' },
  above_platform_max: { label: '超长', tone: 'warn' },
  below_internal_line: { label: '低于内部线', tone: 'warn' },
  missing_title: { label: '缺标题', tone: 'warn' },
  summary_stale: { label: '摘要过期', tone: 'warn' },
  unreviewed: { label: '未审校', tone: 'muted' },
  missing_card: { label: '缺章节卡', tone: 'muted' },
  no_score: { label: '缺评分', tone: 'muted' },
};

function badgesFor(entry: ChapterHealthEntry): { label: string; tone: 'block' | 'warn' | 'muted' }[] {
  const flags = [...entry.blocking, ...entry.flags];
  const out: { label: string; tone: 'block' | 'warn' | 'muted' }[] = [];
  if (entry.market_status === '已撤回') {
    out.push(FLAG_BADGES.withdrawn);
  }
  for (const flag of flags) {
    const badge = FLAG_BADGES[flag];
    if (badge && !out.some((b) => b.label === badge.label)) out.push(badge);
  }
  return out.slice(0, 2);
}

const TONE_STYLE: Record<'block' | 'warn' | 'muted', React.CSSProperties> = {
  block: { color: '#dc2626', backgroundColor: 'color-mix(in srgb, #dc2626 10%, transparent)' },
  warn: { color: '#b45309', backgroundColor: 'color-mix(in srgb, #b45309 12%, transparent)' },
  muted: { color: 'var(--muted-foreground)', backgroundColor: 'var(--muted)' },
};

/**
 * 小说内容 Tab 中间栏 —— 章节目录：
 * 纯目录列表（章号 + 标题 + 状态·字数 + 问题徽标），当前章节高亮，待写章节置灰。
 * 问题徽标与汇总来自后端 chapter-health 聚合（P0-5），前端不自行猜测字数 / 审校口径。
 */
export function ChapterCatalog({ onOpenChapter, current }: ChapterCatalogProps) {
  const { currentProject, chaptersList, chaptersLoading, loadChaptersList } = useAppStore();
  const [healthMap, setHealthMap] = useState<Record<string, ChapterHealthEntry>>({});
  const [healthSummary, setHealthSummary] = useState<ChapterHealthSummary | null>(null);

  useEffect(() => {
    if (currentProject?.project_id) {
      loadChaptersList(currentProject.project_id);
    }
  }, [currentProject?.project_id, loadChaptersList]);

  // 拉取全书健康聚合；响应回来时校验项目归属，避免切换项目后旧数据覆盖新目录
  useEffect(() => {
    const projectId = currentProject?.project_id;
    if (!projectId) return;
    let cancelled = false;
    api.getChapterHealth(projectId)
      .then((report) => {
        if (cancelled) return;
        const map: Record<string, ChapterHealthEntry> = {};
        for (const entry of report.entries) {
          map[`${entry.volume}:${entry.chapter}`] = entry;
        }
        setHealthMap(map);
        setHealthSummary(report.summary);
      })
      .catch(() => {
        if (!cancelled) {
          setHealthMap({});
          setHealthSummary(null);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [currentProject?.project_id]);

  const sorted = [...chaptersList].sort(
    (a, b) => a.volume - b.volume || a.chapter - b.chapter
  );

  const isCurrent = (c: { volume: number; chapter: number }) =>
    !!current && current.volume === c.volume && current.chapter === c.chapter;

  const issueCount = useMemo(() => {
    if (!healthSummary) return 0;
    return (
      healthSummary.below_platform_min +
      healthSummary.above_platform_max +
      healthSummary.unreviewed +
      healthSummary.missing_card +
      healthSummary.missing_title +
      healthSummary.summary_stale +
      healthSummary.withdrawn
    );
  }, [healthSummary]);

  return (
    <aside
      className="w-56 h-full border-r flex flex-col shrink-0"
      style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
    >
      {/* 章节目录头：章数 + 待处理问题数 */}
      <div
        className="px-4 py-3 border-b flex items-center justify-between shrink-0"
        style={{ borderColor: 'var(--border)' }}
      >
        <span className="font-medium text-sm" style={{ color: 'var(--foreground)' }}>
          章节目录
        </span>
        <span className="text-xs opacity-60" style={{ color: 'var(--muted-foreground)' }}>
          {sorted.length} 章{issueCount > 0 ? ` · ${issueCount} 项待处理` : ''}
        </span>
      </div>

      {/* 章节列表 */}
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
            const status =
              c.status === 'reviewed' ? '已审校'
                : c.status === 'draft' ? '初稿'
                  : c.status === 'empty' ? '待写'
                    : hasContent ? '初稿' : '待写';
            const dim = !hasContent && !cur;
            const entry = healthMap[`${c.volume}:${c.chapter}`];
            const badges = entry ? badgesFor(entry) : [];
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
                {badges.length > 0 && (
                  <div className="flex flex-wrap gap-1">
                    {badges.map((b) => (
                      <span
                        key={b.label}
                        className="text-[10px] px-1.5 py-0.5 rounded"
                        style={TONE_STYLE[b.tone]}
                      >
                        {b.label}
                      </span>
                    ))}
                  </div>
                )}
              </button>
            );
          })
        )}
      </div>
    </aside>
  );
}
