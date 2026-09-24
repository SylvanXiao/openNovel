'use client';

import { Sparkles, MessageSquare, ChevronLeft, ChevronRight, Loader2 } from 'lucide-react';

interface ChapterFooterProps {
  onAIReview?: () => void;
  onChatModify?: () => void;
  onPrev?: () => void;
  onNext?: () => void;
  hasPrev?: boolean;
  hasNext?: boolean;
  isReviewing?: boolean;
  isWriting?: boolean;
}

export function ChapterFooter({
  onAIReview,
  onChatModify,
  onPrev,
  onNext,
  hasPrev = false,
  hasNext = false,
  isReviewing = false,
  isWriting = false,
}: ChapterFooterProps) {
  return (
    <div className="flex items-center gap-3">
      {/* AI审阅按钮 */}
      <button
        onClick={onAIReview}
        disabled={isReviewing}
        className="flex items-center gap-1 px-4 py-2 text-sm bg-[var(--primary)] text-[var(--primary-foreground)] hover:opacity-90 disabled:bg-blue-300 rounded-lg transition-colors"
      >
        {isReviewing ? (
          <>
            <Loader2 size={14} className="animate-spin" />
            审阅中...
          </>
        ) : (
          <>
            <Sparkles size={14} />
            让AI审阅
          </>
        )}
      </button>

      {/* 对话修改按钮 */}
      <button
        onClick={onChatModify}
        disabled={isWriting}
        className="flex items-center gap-1 px-4 py-2 text-sm bg-purple-500 text-white hover:bg-purple-600 disabled:bg-purple-300 rounded-lg transition-colors"
      >
        <MessageSquare size={14} />
        对话修改
      </button>

      {/* 章节导航 */}
      <div className="flex items-center gap-1 ml-4">
        <button
          onClick={onPrev}
          disabled={!hasPrev}
          className="p-2 text-[var(--muted-foreground)] hover:bg-gray-100 dark:hover:bg-gray-700 disabled:opacity-30 disabled:cursor-not-allowed rounded-lg transition-colors"
          title="上一章"
        >
          <ChevronLeft size={18} />
        </button>
        <button
          onClick={onNext}
          disabled={!hasNext}
          className="p-2 text-[var(--muted-foreground)] hover:bg-gray-100 dark:hover:bg-gray-700 disabled:opacity-30 disabled:cursor-not-allowed rounded-lg transition-colors"
          title="下一章"
        >
          <ChevronRight size={18} />
        </button>
      </div>
    </div>
  );
}