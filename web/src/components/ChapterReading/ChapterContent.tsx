'use client';

import { Edit3, Check, X, Loader2 } from 'lucide-react';
import { useState, useEffect } from 'react';

interface ChapterContentProps {
  content: string;
  onChange: (content: string) => void;
  isEditing: boolean;
  isSaving?: boolean;
  onToggleEdit: () => void;
  onSave?: () => void;
  annotations?: Array<{
    id: string;
    type: 'suggestion' | 'warning' | 'info';
    position: { start: number; end: number };
    content: string;
    suggestion?: string;
    onApply?: () => void;
    onIgnore?: () => void;
  }>;
}

export function ChapterContent({
  content,
  onChange,
  isEditing,
  isSaving = false,
  onToggleEdit,
  onSave,
  annotations = [],
}: ChapterContentProps) {
  const [editContent, setEditContent] = useState(content);

  const countChars = (s: string) => (s || '').replace(/\s/g, '').length;

  // N01 - 实时助手：敏感词高亮（简化版，后续从API获取完整词库）
  const SENSITIVE_WORDS = [
    '政府', '官员', '腐败', '贪污',
    '做爱', '性交', '上床', '床戏', '裸',
    '杀人', '血腥', '屠杀', '虐杀',
    '毒品', '吸毒', '贩毒', '赌博',
    '自杀', '自残', '抑郁症',
  ];

  const highlightSensitiveWords = (text: string) => {
    if (!text) return text;
    let result = text;
    SENSITIVE_WORDS.forEach(word => {
      if (result.includes(word)) {
        const regex = new RegExp(word.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'g');
        result = result.replace(regex, `<mark style="background-color: #fecaca; padding: 0 2px; border-radius: 2px;">${word}</mark>`);
      }
    });
    return result;
  };

  const handleSave = () => {
    onChange(editContent);
    if (onSave) {
      onSave();
    } else {
      onToggleEdit();
    }
  };

  // Ctrl+S 保存快捷键（编辑模式）
  useEffect(() => {
    if (!isEditing) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
        e.preventDefault();
        handleSave();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isEditing, editContent, onSave]);

  const handleCancel = () => {
    setEditContent(content);
    onToggleEdit();
  };

  return (
    <div className="prose prose-sm dark:prose-invert max-w-none">
      {/* 编辑模式切换 */}
      <div className="flex items-center justify-end gap-2 mb-4">
        {isEditing ? (
          <>
            <button
              onClick={handleCancel}
              className="flex items-center gap-1 px-3 py-1.5 text-sm text-[var(--muted-foreground)] hover:bg-[var(--muted)] rounded-lg transition-colors"
            >
              <X size={14} />
              取消
            </button>
            <button
              onClick={handleSave}
              disabled={isSaving}
              className="flex items-center gap-1 px-3 py-1.5 text-sm bg-green-500 text-white hover:bg-green-600 rounded-lg transition-colors disabled:opacity-60"
            >
              {isSaving ? <Loader2 size={14} className="animate-spin" /> : <Check size={14} />}
              {isSaving ? '保存中...' : '保存'}
            </button>
          </>
        ) : (
          <button
            onClick={onToggleEdit}
            className="flex items-center gap-1 px-3 py-1.5 text-sm text-[var(--muted-foreground)] hover:bg-[var(--muted)] rounded-lg transition-colors"
          >
            <Edit3 size={14} />
            编辑
          </button>
        )}
        <span className="text-xs text-[var(--muted-foreground)] dark:text-[var(--muted-foreground)]">
          {countChars(isEditing ? editContent : content)} 字
        </span>
      </div>

      {/* 内容渲染 */}
      {isEditing ? (
        <textarea
          value={editContent}
          onChange={(e) => setEditContent(e.target.value)}
          className="w-full min-h-[400px] p-4 border dark:border-gray-700 rounded-lg bg-[var(--card)] text-gray-800 dark:text-gray-200 font-serif leading-relaxed resize-y focus:outline-none focus:ring-2 focus:ring-[var(--ring)]"
          placeholder="在此编辑章节内容..."
        />
      ) : (
        <div className="whitespace-pre-wrap font-serif leading-loose text-gray-800 dark:text-gray-200">
          {content ? (
            <span dangerouslySetInnerHTML={{ __html: highlightSensitiveWords(content) }} />
          ) : (
            <span className="text-[var(--muted-foreground)] italic">暂无内容</span>
          )}
        </div>
      )}

      {/* 批注显示区域 */}
      {annotations.length > 0 && !isEditing && (
        <div className="mt-6 border-t dark:border-gray-700 pt-4">
          <h4 className="text-sm font-medium text-[var(--muted-foreground)] mb-3">修改建议</h4>
          <div className="space-y-3">
            {annotations.map((annotation) => (
              <div
                key={annotation.id}
                className={`p-3 rounded-lg border ${
                  annotation.type === 'suggestion'
                    ? 'bg-yellow-50 dark:bg-yellow-900/20 border-yellow-200 dark:border-yellow-800'
                    : annotation.type === 'warning'
                    ? 'bg-orange-50 dark:bg-orange-900/20 border-orange-200 dark:border-orange-800'
                    : 'bg-[color-mix(in_srgb,var(--primary)_10%,transparent)] border-blue-200 dark:border-blue-800'
                }`}
              >
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <p className="text-sm text-[var(--foreground)]">
                      {annotation.content}
                    </p>
                    {annotation.suggestion && (
                      <p className="mt-1 text-sm text-[var(--muted-foreground)] dark:text-[var(--muted-foreground)]">
                        建议：{annotation.suggestion}
                      </p>
                    )}
                  </div>
                  <div className="flex items-center gap-2 ml-4">
                    {annotation.onApply && (
                      <button
                        onClick={annotation.onApply}
                        className="px-2 py-1 text-xs bg-green-500 text-white rounded hover:bg-green-600 transition-colors"
                      >
                        应用
                      </button>
                    )}
                    {annotation.onIgnore && (
                      <button
                        onClick={annotation.onIgnore}
                        className="px-2 py-1 text-xs bg-[var(--muted)] text-[var(--muted-foreground)] rounded hover:bg-[var(--muted)] transition-colors"
                      >
                        忽略
                      </button>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}