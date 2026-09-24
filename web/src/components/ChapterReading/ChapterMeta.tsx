'use client';

import { Clock, Users, Anchor, History, FileText } from 'lucide-react';
import { ChapterMetadata } from '@/hooks';

interface ChapterMetaProps {
  chapter: ChapterMetadata;
  onOpenVersionHistory?: () => void;
  onOpenChapterLogs?: () => void;
}

export function ChapterMeta({ chapter, onOpenVersionHistory, onOpenChapterLogs }: ChapterMetaProps) {
  const formatDate = (dateStr?: string) => {
    if (!dateStr) return '未知';
    const date = new Date(dateStr);
    return date.toLocaleString('zh-CN', {
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  return (
    <div className="px-6 py-3 border-b dark:border-gray-700 bg-[var(--muted)]/50 dark:bg-gray-800/30">
      {/* AI摘要 */}
      {chapter.ai_summary && (
        <div className="mb-3 text-sm text-[var(--muted-foreground)]">
          <span className="font-medium text-gray-800 dark:text-gray-200">AI摘要：</span>
          {chapter.ai_summary}
        </div>
      )}

      {/* 信息网格 */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-sm">
        {/* 伏笔 */}
        <div className="flex items-start gap-2">
          <Anchor size={14} className="mt-0.5 text-purple-500" />
          <div>
            <div className="text-[var(--muted-foreground)] dark:text-[var(--muted-foreground)] text-xs">伏笔</div>
            <div className="text-[var(--foreground)]">
              {chapter.foreshadows?.planted && chapter.foreshadows.planted.length > 0 && (
                <span className="text-orange-500">
                  埋设{chapter.foreshadows.planted.length}个
                </span>
              )}
              {chapter.foreshadows?.resolved && chapter.foreshadows.resolved.length > 0 && (
                <span className="ml-1 text-green-500">
                  回收{chapter.foreshadows.resolved.length}个
                </span>
              )}
              {!chapter.foreshadows?.planted?.length && !chapter.foreshadows?.resolved?.length && (
                <span className="text-[var(--muted-foreground)]">无</span>
              )}
            </div>
          </div>
        </div>

        {/* 角色 */}
        <div className="flex items-start gap-2">
          <Users size={14} className="mt-0.5 text-[var(--primary)]" />
          <div>
            <div className="text-[var(--muted-foreground)] dark:text-[var(--muted-foreground)] text-xs">角色</div>
            <div className="text-[var(--foreground)] truncate">
              {chapter.characters && chapter.characters.length > 0 ? (
                chapter.characters.slice(0, 3).join('、')
              ) : (
                <span className="text-[var(--muted-foreground)]">无</span>
              )}
              {chapter.characters && chapter.characters.length > 3 && (
                <span className="text-[var(--muted-foreground)]">等{chapter.characters.length}人</span>
              )}
            </div>
          </div>
        </div>

        {/* 修改时间 */}
        <div className="flex items-start gap-2">
          <Clock size={14} className="mt-0.5 text-[var(--muted-foreground)]" />
          <div>
            <div className="text-[var(--muted-foreground)] dark:text-[var(--muted-foreground)] text-xs">修改</div>
            <div className="text-[var(--foreground)]">
              {formatDate(chapter.last_modified)}
            </div>
          </div>
        </div>

        {/* 版本历史入口 */}
        <div className="flex items-start gap-2">
          <History size={14} className="mt-0.5 text-green-500" />
          <div>
            <div className="text-[var(--muted-foreground)] dark:text-[var(--muted-foreground)] text-xs">历史</div>
            <button
              onClick={onOpenVersionHistory}
              className="text-[var(--primary)] hover:text-[var(--primary)] text-[var(--primary)] dark:hover:text-blue-300"
            >
              查看版本
            </button>
          </div>
        </div>
      </div>

      {/* 伏笔详情 */}
      {chapter.foreshadows && (
        (chapter.foreshadows.planted.length > 0 || chapter.foreshadows.resolved.length > 0) && (
          <div className="mt-3 flex flex-wrap gap-2">
            {chapter.foreshadows.planted.map((f, i) => (
              <span
                key={`planted-${i}`}
                className="px-2 py-0.5 text-xs bg-orange-100 dark:bg-orange-900/30 text-orange-600 dark:text-orange-400 rounded"
              >
                埋设「{f.description}」
              </span>
            ))}
            {chapter.foreshadows.resolved.map((f, i) => (
              <span
                key={`resolved-${i}`}
                className="px-2 py-0.5 text-xs bg-green-100 dark:bg-green-900/30 text-green-600 dark:text-green-400 rounded"
              >
                回收「{f.description}」
              </span>
            ))}
          </div>
        )
      )}
    </div>
  );
}