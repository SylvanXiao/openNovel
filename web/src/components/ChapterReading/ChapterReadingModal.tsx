'use client';

import { motion, AnimatePresence } from 'framer-motion';
import { X, ChevronLeft, ChevronRight, FileText, Eye, Brain, Download, Clock, Users, Anchor, Loader2 } from 'lucide-react';
import { useState, useEffect } from 'react';
import { ChapterHeader } from './ChapterHeader';
import { ChapterMeta } from './ChapterMeta';
import { ChapterContent } from './ChapterContent';
import { ChapterFooter } from './ChapterFooter';
import { VersionHistoryPanel, ChapterVersion, ChapterLog } from '../ChapterVersions/VersionHistoryPanel';
import { ChapterLogsPanel } from '../ChapterLogs/ChapterLogsPanel';
import { ReviewReport } from '../Review/ReviewReport';
import { api } from '@/lib/api';
import type { ReviewIssue, ReviewResult } from '../Review/ReviewReport';
import { 
  ChapterMetadata, 
  useChapterContext, 
  CHAPTER_STATUS_LABELS,
  getScoreColor 
} from '@/hooks';

interface ChapterReadingModalProps {
  projectId?: string;
  volume: number;
  chapter: number;
  title: string;
  isOpen: boolean;
  onClose: () => void;
  onNavigate?: (direction: 'prev' | 'next') => void;
  hasPrev?: boolean;
  hasNext?: boolean;
  onOpenTruth?: () => void;
  onOpenReview?: () => void;
}

export function ChapterReadingModal({
  projectId,
  volume,
  chapter,
  title,
  isOpen,
  onClose,
  onNavigate,
  hasPrev = false,
  hasNext = false,
  onOpenTruth,
  onOpenReview,
}: ChapterReadingModalProps) {
  const { currentChapter, chapterContent, isLoading, loadChapterMetadata, loadChapterContent } = useChapterContext({ projectId });

  const [showVersionHistory, setShowVersionHistory] = useState(false);
  const [versionList, setVersionList] = useState<ChapterVersion[]>([]);
  const [versionLogs, setVersionLogs] = useState<ChapterLog[]>([]);
  const [versionLoading, setVersionLoading] = useState(false);
  const [showChapterLogs, setShowChapterLogs] = useState(false);
  const [showReviewReport, setShowReviewReport] = useState(false);
  const [editingContent, setEditingContent] = useState<string>('');
  const [isEditing, setIsEditing] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [saveError, setSaveError] = useState('');
  const [reviewResult, setReviewResult] = useState<ReviewResult | null>(null);
  const [isReviewing, setIsReviewing] = useState(false);
  const [showModifyPanel, setShowModifyPanel] = useState(false);
  const [modifyInstruction, setModifyInstruction] = useState('');
  const [isModifying, setIsModifying] = useState(false);
  const [modifyError, setModifyError] = useState('');

  // 加载章节数据
  useEffect(() => {
    if (isOpen && projectId) {
      loadChapterMetadata(volume, chapter);
      loadChapterContent(volume, chapter);
    }
  }, [isOpen, projectId, volume, chapter, loadChapterMetadata, loadChapterContent]);

  // 同步编辑内容
  useEffect(() => {
    if (!isEditing) {
      setEditingContent(chapterContent);
    }
  }, [chapterContent, isEditing]);

  // 加载版本历史与日志
  useEffect(() => {
    if (showVersionHistory && projectId) {
      let active = true;
      setVersionLoading(true);
      api.listVersions(projectId, volume, chapter)
        .then((res) => { if (active) setVersionList((res.versions || []) as unknown as ChapterVersion[]); })
        .catch(() => {})
        .finally(() => { if (active) setVersionLoading(false); });
      api.listChapterLogs(projectId, volume, chapter)
        .then((res) => { if (active) setVersionLogs((res.logs || []) as unknown as ChapterLog[]); })
        .catch(() => {});
      return () => { active = false; };
    }
  }, [showVersionHistory, projectId, volume, chapter]);

  // ESC 关闭
  useEffect(() => {
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && isOpen) {
        onClose();
      }
    };
    window.addEventListener('keydown', handleEsc);
    return () => window.removeEventListener('keydown', handleEsc);
  }, [isOpen, onClose]);

  // AI 审阅
  const handleAIReview = async () => {
    if (!projectId || isReviewing) return;
    setIsReviewing(true);
    setReviewResult(null);
    setShowReviewReport(true);
    try {
      const result = await api.chapterReview(projectId, { volume, chapter });
      setReviewResult({
        ...result,
        issues: (result.issues || []) as ReviewIssue[],
      });
    } catch (error) {
      setReviewResult({ success: false, error: (error as Error).message });
    } finally {
      setIsReviewing(false);
    }
  };

  // 应用 / 忽略修复
  const applyFix = async (issues: ReviewIssue[], action: 'apply' | 'ignore') => {
    if (!projectId || issues.length === 0) return;
    const fixes = issues.map((issue) => ({
      id: issue.id || '',
      action,
      original: issue.original,
      suggested: issue.suggested,
    }));
    try {
      await api.chapterFix(projectId, { volume, chapter, fixes });
      const appliedIds = new Set(issues.map((i) => i.id));
      setReviewResult((prev) =>
        prev
          ? { ...prev, issues: (prev.issues || []).filter((i) => !appliedIds.has(i.id)) }
          : prev
      );
    } catch (error) {
      console.error('应用修复失败:', error);
    }
  };

  const handleApplyIssue = (issue: ReviewIssue) => applyFix([issue], 'apply');
  const handleIgnoreIssue = (issue: ReviewIssue) => applyFix([issue], 'ignore');
  const handleApplyAll = () => applyFix(reviewResult?.issues || [], 'apply');
  const handleIgnoreAll = () => applyFix(reviewResult?.issues || [], 'ignore');

  // 对话修改
  const handleSubmitModify = async () => {
    const instruction = modifyInstruction.trim();
    if (!projectId || !instruction || isModifying) return;
    setIsModifying(true);
    setModifyError('');
    try {
      const result = await api.modifyChapter(projectId, { volume, chapter, modify_instruction: instruction });
      if (result.success) {
        await loadChapterContent(volume, chapter);
        setShowModifyPanel(false);
        setModifyInstruction('');
      } else {
        setModifyError(result.error || '修改失败');
      }
    } catch (error) {
      setModifyError((error as Error).message || '修改失败');
    } finally {
      setIsModifying(false);
    }
  };

  // 手动编辑保存
  const handleSaveEditing = async () => {
    if (!projectId || isSaving) return;
    if (!editingContent.trim()) {
      setSaveError('章节内容不能为空');
      return;
    }
    setIsSaving(true);
    setSaveError('');
    try {
      const result = await api.saveChapterContent(projectId, { volume, chapter, content: editingContent });
      if (result.success) {
        setIsEditing(false);
        await loadChapterContent(volume, chapter);
      } else {
        setSaveError(result.error || '保存失败');
      }
    } catch (error) {
      setSaveError((error as Error).message || '保存失败');
    } finally {
      setIsSaving(false);
    }
  };

  if (!isOpen) return null;

  const statusInfo = currentChapter?.status 
    ? CHAPTER_STATUS_LABELS[currentChapter.status] 
    : { label: '草稿', color: '#999' };

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="fixed inset-0 z-50 flex items-center justify-center bg-black/50"
        onClick={onClose}
      >
        <motion.div
          initial={{ scale: 0.95, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          exit={{ scale: 0.95, opacity: 0 }}
          className="w-full max-w-4xl max-h-[90vh] bg-[var(--card)] rounded-xl shadow-2xl overflow-hidden flex flex-col"
          onClick={(e) => e.stopPropagation()}
        >
          {/* 头部 */}
          <div className="flex items-center justify-between px-6 py-4 border-b border-[var(--border)]">
            <div className="flex items-center gap-3">
              <FileText size={20} className="text-[var(--primary)]" />
              <h2 className="text-lg font-semibold">
                第{volume}卷 第{chapter}章 {title || currentChapter?.title || ''}
              </h2>
              {currentChapter && (
                <span 
                  className="px-2 py-0.5 text-xs rounded-full"
                  style={{ backgroundColor: statusInfo.color + '20', color: statusInfo.color }}
                >
                  {statusInfo.label}
                </span>
              )}
            </div>
            <button
              onClick={onClose}
              className="p-2 hover:bg-[var(--muted)] rounded-lg transition-colors"
            >
              <X size={20} />
            </button>
          </div>

          {/* 状态栏 */}
          {currentChapter && (
            <div className="flex items-center gap-4 px-6 py-3 bg-[var(--muted)] text-sm flex-wrap">
              {currentChapter.word_count > 0 && (
                <span className="flex items-center gap-1">
                  <FileText size={14} />
                  {currentChapter.word_count.toLocaleString()} 字
                </span>
              )}
              {/* N01 - 实时助手：距离目标字数 */}
              {currentChapter.word_count > 0 && (() => {
                const dailyGoal = 3000;
                const diff = currentChapter.word_count - dailyGoal;
                return (
                  <span className="flex items-center gap-1" style={{ color: diff >= 0 ? "#22c55e" : "#eab308" }}>
                    {diff >= 0 ? `✅ 达标 +${diff}` : `还差 ${Math.abs(diff)} 字`}
                  </span>
                );
              })()}
              {/* N01 - 实时助手：对话占比 */}
              {chapterContent && (() => {
                const dialogueCount = (chapterContent.match(/[""]/g) || []).length / 2;
                const dialogueRatio = Math.round((dialogueCount / Math.max(1, currentChapter.word_count / 100)) * 100);
                return (
                  <span className="flex items-center gap-1 text-[var(--muted-foreground)]">
                    💬 对话占比 {dialogueRatio}%
                  </span>
                );
              })()}
              {currentChapter.review_score && (
                <span 
                  className="flex items-center gap-1"
                  style={{ color: getScoreColor(currentChapter.review_score) }}
                >
                  <Eye size={14} />
                  审核：{currentChapter.review_score}分
                </span>
              )}
              {currentChapter.ai_summary && (
                <span className="flex items-center gap-1 text-[var(--muted-foreground)]">
                  <Brain size={14} />
                  {currentChapter.ai_summary}
                </span>
              )}
            </div>
          )}

          {/* 元数据区 */}
          {currentChapter && (
            <ChapterMeta 
              chapter={currentChapter}
              onOpenVersionHistory={() => setShowVersionHistory(true)}
              onOpenChapterLogs={() => setShowChapterLogs(true)}
            />
          )}

          {/* 内容区 */}
          <div className="flex-1 overflow-y-auto px-6 py-4">
            {isLoading ? (
              <div className="flex items-center justify-center h-40">
                <Loader2 size={24} className="animate-spin text-[var(--muted-foreground)]" />
              </div>
            ) : (
              <>
                <ChapterContent
                  content={isEditing ? editingContent : chapterContent}
                  onChange={setEditingContent}
                  isEditing={isEditing}
                  isSaving={isSaving}
                  onToggleEdit={() => setIsEditing(!isEditing)}
                  onSave={handleSaveEditing}
                />
                {saveError && (
                  <p className="mt-2 text-sm text-red-500 dark:text-red-400">{saveError}</p>
                )}
              </>
            )}
          </div>

          {/* 底部工具栏 */}
          <div className="flex items-center justify-between px-6 py-4 border-t border-[var(--border)] bg-[var(--muted)]">
            <div className="flex items-center gap-2">
              <button
                onClick={() => setShowVersionHistory(true)}
                className="flex items-center gap-1 px-3 py-1.5 text-sm rounded-lg hover:bg-[var(--muted)] transition-colors"
              >
                <Clock size={14} />
                版本历史
              </button>
              <button
                onClick={() => onOpenReview?.()}
                className="flex items-center gap-1 px-3 py-1.5 text-sm rounded-lg hover:bg-[var(--muted)] transition-colors"
              >
                <Eye size={14} />
                查看审核
              </button>
              <button
                onClick={() => onOpenTruth?.()}
                className="flex items-center gap-1 px-3 py-1.5 text-sm rounded-lg hover:bg-[var(--muted)] transition-colors"
              >
                <Brain size={14} />
                查看真相
              </button>
              <button
                className="flex items-center gap-1 px-3 py-1.5 text-sm rounded-lg hover:bg-[var(--muted)] transition-colors"
              >
                <Download size={14} />
                导出
              </button>
            </div>

            <ChapterFooter
              onAIReview={handleAIReview}
              onChatModify={() => setShowModifyPanel(true)}
              isReviewing={isReviewing}
              onPrev={() => onNavigate?.('prev')}
              onNext={() => onNavigate?.('next')}
              hasPrev={hasPrev}
              hasNext={hasNext}
            />
          </div>

          {/* 子面板：版本历史 */}
          <AnimatePresence>
            {showVersionHistory && (
              <VersionHistoryPanel
                projectId={projectId}
                volume={volume}
                chapter={chapter}
                versions={versionList}
                logs={versionLogs}
                loading={versionLoading}
                currentVersionId={currentChapter?.current_version}
                onRestoreVersion={async (v) => {
                  try {
                    const r = await api.restoreVersion(projectId!, volume, chapter, v.version_id);
                    if (r.success) {
                      setVersionList([]);
                      await loadChapterContent(volume, chapter);
                      const res = await api.listVersions(projectId!, volume, chapter);
                      setVersionList((res.versions || []) as unknown as ChapterVersion[]);
                    }
                    return !!r.success;
                  } catch {
                    return false;
                  }
                }}
                onViewVersion={async (v) => {
                  try {
                    const r = await api.getVersionContent(projectId!, volume, chapter, v.version_id);
                    if (r.content) {
                      window.alert(r.content.slice(0, 500));
                    }
                  } catch {}
                }}
                onClose={() => setShowVersionHistory(false)}
              />
            )}
          </AnimatePresence>

          {/* 子面板：修改日志 */}
          <AnimatePresence>
            {showChapterLogs && (
              <ChapterLogsPanel
                projectId={projectId}
                volume={volume}
                chapter={chapter}
                onClose={() => setShowChapterLogs(false)}
              />
            )}
          </AnimatePresence>

          {/* 子面板：审阅报告 */}
          <AnimatePresence>
            {showReviewReport && (
              <ReviewReport
                chapter={currentChapter}
                result={reviewResult || undefined}
                loading={isReviewing}
                onClose={() => setShowReviewReport(false)}
                onApplyIssue={handleApplyIssue}
                onIgnoreIssue={handleIgnoreIssue}
                onApplyAll={handleApplyAll}
                onIgnoreAll={handleIgnoreAll}
              />
            )}
          </AnimatePresence>

          {/* 子面板：对话修改 */}
          <AnimatePresence>
            {showModifyPanel && (
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: 20 }}
                className="border-t border-[var(--border)] bg-[var(--muted)] p-4"
              >
                <div className="flex items-center justify-between mb-2">
                  <h3 className="font-medium text-sm">对话修改</h3>
                  <button
                    onClick={() => setShowModifyPanel(false)}
                    className="text-[var(--muted-foreground)] hover:text-[var(--foreground)] text-sm"
                  >
                    关闭
                  </button>
                </div>
                <textarea
                  value={modifyInstruction}
                  onChange={(e) => setModifyInstruction(e.target.value)}
                  placeholder="请输入修改要求，例如：把本章打斗场景写得更紧张一些，增加主角的心理描写..."
                  rows={3}
                  className="w-full p-3 text-sm rounded-lg border border-[var(--border)] bg-[var(--card)] focus:outline-none focus:ring-2 focus:ring-[var(--ring)] resize-y"
                />
                {modifyError && (
                  <p className="mt-1 text-sm text-red-500">{modifyError}</p>
                )}
                <div className="mt-2 flex justify-end gap-2">
                  <button
                    onClick={() => setShowModifyPanel(false)}
                    className="px-3 py-1.5 text-sm rounded-lg hover:bg-[var(--muted)] transition-colors"
                  >
                    取消
                  </button>
                  <button
                    onClick={handleSubmitModify}
                    disabled={isModifying || !modifyInstruction.trim()}
                    className="flex items-center gap-1 px-4 py-1.5 text-sm bg-[var(--accent)] text-[var(--accent-foreground)] hover:opacity-90 disabled:opacity-40 rounded-lg transition-colors"
                  >
                    {isModifying ? (
                      <>
                        <Loader2 size={14} className="animate-spin" />
                        修改中...
                      </>
                    ) : (
                      '提交修改'
                    )}
                  </button>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
}