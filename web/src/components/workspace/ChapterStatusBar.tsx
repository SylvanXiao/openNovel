'use client';

import { useEffect, useState } from 'react';
import { api, type ChapterStatus } from '@/lib/api';

interface ChapterStatusBarProps {
  projectId: string;
  volume: number;
  chapter: number;
}

type Tone = 'ok' | 'warn' | 'muted';

const TONE: Record<Tone, React.CSSProperties> = {
  ok: { color: '#16a34a', backgroundColor: 'color-mix(in srgb, #16a34a 12%, transparent)' },
  warn: { color: '#b45309', backgroundColor: 'color-mix(in srgb, #b45309 12%, transparent)' },
  muted: { color: 'var(--muted-foreground)', backgroundColor: 'var(--muted)' },
};

/**
 * 本章创作状态聚合条（P0-3）：章节卡 / 评分 / 审校 / 摘要同步 / 版本数 / 发布状态。
 * 数据来自后端 chapter-status 聚合接口；加载失败或缺章节时静默降级，不阻塞正文编辑。
 */
export function ChapterStatusBar({ projectId, volume, chapter }: ChapterStatusBarProps) {
  const [status, setStatus] = useState<ChapterStatus | null>(null);

  useEffect(() => {
    if (!projectId) return;
    let cancelled = false;
    api.getChapterStatus(projectId, volume, chapter)
      .then((res) => {
        if (!cancelled) setStatus(res.chapter);
      })
      .catch(() => {
        if (!cancelled) setStatus(null);
      });
    return () => {
      cancelled = true;
    };
  }, [projectId, volume, chapter]);

  if (!status) return null;

  const chips: { label: string; tone: Tone }[] = [
    status.has_review
      ? { label: '已审校', tone: 'ok' }
      : { label: '未审校', tone: 'muted' },
    status.has_card
      ? { label: '有章节卡', tone: 'ok' }
      : { label: '缺章节卡', tone: 'warn' },
    status.has_score
      ? { label: '已评分', tone: 'ok' }
      : { label: '未评分', tone: 'muted' },
    status.summary.has_summary
      ? status.summary.stale
        ? { label: '摘要过期', tone: 'warn' }
        : { label: '摘要已同步', tone: 'ok' }
      : { label: '无摘要', tone: 'muted' },
    { label: `${status.version_count} 个版本`, tone: 'muted' },
    status.market_status && status.market_status !== '未发布'
      ? { label: status.market_status, tone: status.market_status === '已撤回' ? 'warn' : 'ok' }
      : { label: '未发布', tone: 'muted' },
  ];

  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {chips.map((chip) => (
        <span
          key={chip.label}
          className="text-[11px] px-1.5 py-0.5 rounded shrink-0"
          style={TONE[chip.tone]}
        >
          {chip.label}
        </span>
      ))}
    </div>
  );
}
