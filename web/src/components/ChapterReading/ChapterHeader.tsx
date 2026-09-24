'use client';

import { FileText, Eye, CheckCircle, Clock } from 'lucide-react';
import { ChapterMetadata, CHAPTER_STATUS_LABELS, getScoreColor } from '@/hooks';

interface ChapterHeaderProps {
  chapter: ChapterMetadata;
}

export function ChapterHeader({ chapter }: ChapterHeaderProps) {
  const statusInfo = CHAPTER_STATUS_LABELS[chapter.status] || CHAPTER_STATUS_LABELS.draft;

  return (
    <div className="flex items-center gap-4 px-6 py-3 bg-[var(--muted)] dark:bg-gray-800/50 border-b dark:border-gray-700">
      {/* 状态标签 */}
      <div className="flex items-center gap-2">
        {chapter.status === 'draft' && (
          <Clock size={16} className="text-[var(--muted-foreground)]" />
        )}
        {chapter.status === 'reviewing' && (
          <Clock size={16} className="text-yellow-500" />
        )}
        {chapter.status === 'completed' && (
          <CheckCircle size={16} className="text-green-500" />
        )}
        <span
          className="px-2 py-0.5 text-xs font-medium rounded-full"
          style={{ backgroundColor: statusInfo.color + '20', color: statusInfo.color }}
        >
          {statusInfo.label}
        </span>
      </div>

      {/* 字数 */}
      {chapter.word_count > 0 && (
        <div className="flex items-center gap-1 text-sm text-[var(--muted-foreground)]">
          <FileText size={14} />
          <span>{chapter.word_count.toLocaleString()} 字</span>
        </div>
      )}

      {/* 审核评分 */}
      {chapter.review_score && (
        <div 
          className="flex items-center gap-1 text-sm font-medium"
          style={{ color: getScoreColor(chapter.review_score) }}
        >
          <Eye size={14} />
          <span>审核：{chapter.review_score}分</span>
        </div>
      )}

      {/* 版本号 */}
      {chapter.current_version && (
        <span className="px-2 py-0.5 text-xs bg-blue-100 dark:bg-blue-900 text-[var(--primary)] dark:text-blue-300 rounded">
          {chapter.current_version}
        </span>
      )}

      {/* 优良标记 */}
      {chapter.review_score && chapter.review_score >= 85 && (
        <span className="px-2 py-0.5 text-xs bg-yellow-100 dark:bg-yellow-900 text-yellow-600 dark:text-yellow-300 rounded">
          优秀
        </span>
      )}
    </div>
  );
}