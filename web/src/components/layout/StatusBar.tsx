'use client';

import { Circle } from 'lucide-react';

interface StatusBarProps {
  phaseLabel?: string;
  chapterWords?: number;
  totalWords?: number;
  targetWords?: number;
  modelName?: string;
  themeLabel?: string;
}

/**
 * 底部状态栏（AI 工作台结构）：
 * 左：项目阶段 · 章节字数 · 总字数/目标  右：模型 · 主题
 */
export function StatusBar({
  phaseLabel,
  chapterWords,
  totalWords = 0,
  targetWords = 0,
  modelName,
  themeLabel,
}: StatusBarProps) {
  return (
    <footer
      className="h-7 flex items-center justify-between px-4 text-xs shrink-0 select-none"
      style={{
        backgroundColor: 'var(--card)',
        borderTop: '1px solid var(--border)',
        color: 'var(--muted-foreground)',
      }}
    >
      <div className="flex items-center gap-4 min-w-0">
        {phaseLabel && (
          <span className="flex items-center gap-1.5">
            <Circle size={8} fill="currentColor" style={{ color: 'var(--primary)' }} />
            <span className="truncate">{phaseLabel}</span>
          </span>
        )}
        {typeof chapterWords === 'number' && chapterWords >= 0 && (
          <span className="hidden sm:inline">
            章节 {chapterWords.toLocaleString()} 字
          </span>
        )}
        <span className="hidden md:inline">
          总字数 {totalWords.toLocaleString()}
          {targetWords > 0 && ` / ${targetWords.toLocaleString()}`}
        </span>
      </div>
      <div className="flex items-center gap-4 shrink-0">
        {modelName && (
          <span className="flex items-center gap-1.5">
            <span
              className="w-1.5 h-1.5 rounded-full"
              style={{ backgroundColor: 'var(--accent)' }}
            />
            {modelName}
          </span>
        )}
        {themeLabel && <span>{themeLabel}</span>}
      </div>
    </footer>
  );
}
