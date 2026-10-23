'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';

interface RealTimeAssistantProps {
  projectId: string;
  chapterContent: string;
  chapterTitle?: string;
}

export function RealTimeAssistant({ projectId, chapterContent, chapterTitle }: RealTimeAssistantProps) {
  const [stats, setStats] = useState({
    wordCount: 0,
    dialogueRatio: 0,
    hasSensitiveWords: false,
    sensitiveHits: [] as string[],
    estimatedScore: 0,
  });

  // 实时统计
  useEffect(() => {
    const text = chapterContent || '';
    const words = text.length;

    // 简单对话占比统计（统计引号内的字数）
    const dialogueMatches = text.match(/[""「」『』].*?[""「」『』]/g) || [];
    const dialogueChars = dialogueMatches.join('').length;
    const ratio = words > 0 ? Math.round((dialogueChars / words) * 100) : 0;

    // 简单敏感词检测（本地快速版）
    const commonSensitive = ['暴力', '血腥', '色情', '毒品', '赌博'];
    const hits = commonSensitive.filter(w => text.includes(w));

    // 简单评分
    let score = 50;
    if (words > 2000) score += 15;
    if (words > 3000) score += 10;
    if (ratio >= 20 && ratio <= 50) score += 15;
    if (hits.length === 0) score += 10;

    setStats({
      wordCount: words,
      dialogueRatio: ratio,
      hasSensitiveWords: hits.length > 0,
      sensitiveHits: hits,
      estimatedScore: Math.min(100, score),
    });
  }, [chapterContent]);

  const dailyGoal = 4000;
  const remaining = Math.max(0, dailyGoal - stats.wordCount);

  return (
    <div className="w-64 border-l flex flex-col" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
      {/* 标题 */}
      <div className="px-4 py-3 border-b" style={{ borderColor: 'var(--border)' }}>
        <h3 className="text-sm font-semibold" style={{ color: 'var(--foreground)' }}>实时助手</h3>
        <p className="text-xs mt-0.5" style={{ color: 'var(--muted-foreground)' }}>写时实时提示</p>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {/* 字数统计 */}
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs" style={{ color: 'var(--muted-foreground)' }}>本章字数</span>
            <span className="text-sm font-bold" style={{ color: 'var(--foreground)', fontVariantNumeric: 'tabular-nums' }}>
              {stats.wordCount.toLocaleString()}
            </span>
          </div>
          <div className="h-1.5 rounded-full overflow-hidden" style={{ backgroundColor: 'var(--muted)' }}>
            <div
              className="h-full rounded-full transition-all"
              style={{
                width: `${Math.min(100, (stats.wordCount / dailyGoal) * 100)}%`,
                backgroundColor: stats.wordCount >= dailyGoal ? '#22c55e' : 'var(--primary)'
              }}
            />
          </div>
          <div className="text-xs" style={{ color: 'var(--muted-foreground)' }}>
            {remaining > 0 ? `还差 ${remaining.toLocaleString()} 字到 4000 目标` : '✅ 本章字数达标'}
          </div>
        </div>

        {/* 对话占比 */}
        <div className="p-3 rounded-lg" style={{ backgroundColor: 'var(--muted)' }}>
          <div className="flex items-center justify-between mb-1">
            <span className="text-xs" style={{ color: 'var(--muted-foreground)' }}>对话占比</span>
            <span className="text-sm font-bold" style={{ color: 'var(--foreground)' }}>{stats.dialogueRatio}%</span>
          </div>
          <div className="text-xs" style={{ color: stats.dialogueRatio >= 20 && stats.dialogueRatio <= 50 ? '#22c55e' : '#eab308' }}>
            {stats.dialogueRatio < 20 ? '对话偏少，建议增加人物互动' :
             stats.dialogueRatio > 50 ? '对话偏多，建议增加描写' : '对话比例合适'}
          </div>
        </div>

        {/* 敏感词检测 */}
        <div className="p-3 rounded-lg" style={{ backgroundColor: stats.hasSensitiveWords ? '#ef444410' : 'var(--muted)' }}>
          <div className="flex items-center justify-between mb-1">
            <span className="text-xs" style={{ color: 'var(--muted-foreground)' }}>敏感词</span>
            {stats.hasSensitiveWords ? (
              <span className="text-xs font-bold" style={{ color: '#ef4444' }}>⚠️ {stats.sensitiveHits.length} 处</span>
            ) : (
              <span className="text-xs font-bold" style={{ color: '#22c55e' }}>✅ 正常</span>
            )}
          </div>
          {stats.hasSensitiveWords && (
            <div className="text-xs mt-1" style={{ color: '#ef4444' }}>
              命中：{stats.sensitiveHits.join('、')}
            </div>
          )}
        </div>

        {/* 预估评分 */}
        <div className="p-3 rounded-lg text-center" style={{ backgroundColor: 'var(--muted)' }}>
          <div className="text-xs mb-1" style={{ color: 'var(--muted-foreground)' }}>本章预估评分</div>
          <div className="text-2xl font-bold" style={{
            color: stats.estimatedScore >= 80 ? '#22c55e' : stats.estimatedScore >= 60 ? '#eab308' : '#ef4444'
          }}>
            {stats.estimatedScore}
            <span className="text-sm font-normal" style={{ color: 'var(--muted-foreground)' }}> / 100</span>
          </div>
        </div>
      </div>

      {/* 底部快捷操作 */}
      <div className="p-3 border-t" style={{ borderColor: 'var(--border)' }}>
        <button
          className="w-full px-3 py-2 text-xs rounded-lg text-white hover:opacity-90"
          style={{ backgroundColor: 'var(--primary)' }}
          onClick={() => {
            // TODO: 跳转到完整工具面板
          }}
        >
          打开完整工具面板
        </button>
      </div>
    </div>
  );
}
