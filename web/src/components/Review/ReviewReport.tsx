"use client";

import React from "react";
import { Badge } from "@/components/ui/Badge";

export interface ReviewIssue {
  id?: string;
  type: "error" | "warning" | "suggestion";
  category: string;
  location: string;
  original: string;
  suggested: string;
  reason: string;
}

export interface ReviewResult {
  success: boolean;
  score?: number;
  issues?: ReviewIssue[];
  summary?: string;
  error?: string;
}

interface ReviewReportProps {
  result?: ReviewResult;
  chapter?: any;
  chapterId?: string;
  onClose?: () => void;
  onApplyIssue?: (issue: ReviewIssue) => void;
  onIgnoreIssue?: (issue: ReviewIssue) => void;
  onApplyAll?: () => void;
  onIgnoreAll?: () => void;
  loading?: boolean;
}

export const ReviewReport: React.FC<ReviewReportProps> = ({
  result,
  chapter,
  chapterId,
  onClose,
  onApplyIssue,
  onIgnoreIssue,
  onApplyAll,
  onIgnoreAll,
  loading,
}) => {
  if (loading) {
    return (
      <div className="p-4 text-center">
        <div className="text-[var(--primary)] mb-2">AI 审核中...</div>
        <p className="text-sm text-[var(--muted-foreground)]">正在分析章节内容，请稍候</p>
      </div>
    );
  }

  if (!result || !result.success) {
    return (
      <div className="p-4 text-center">
        <div className="text-red-500 mb-2">审核失败</div>
        <p className="text-sm text-[var(--muted-foreground)]">{result?.error || '暂无审核结果'}</p>
      </div>
    );
  }

  const issues = result.issues || [];
  const errorCount = issues.filter((i) => i.type === "error").length;
  const warningCount = issues.filter((i) => i.type === "warning").length;
  const suggestionCount = issues.filter((i) => i.type === "suggestion").length;

  const getScoreColor = (score: number) => {
    if (score >= 90) return "text-green-600 dark:text-green-400";
    if (score >= 75) return "text-yellow-600 dark:text-yellow-400";
    return "text-red-600 dark:text-red-400";
  };

  const getScoreBgColor = (score: number) => {
    if (score >= 90) return "bg-green-50 dark:bg-green-900/20";
    if (score >= 75) return "bg-yellow-50 dark:bg-yellow-900/20";
    return "bg-red-50 dark:bg-red-900/20";
  };

  const getTypeBadgeVariant = (type: string) => {
    switch (type) {
      case "error":
        return "error";
      case "warning":
        return "warning";
      default:
        return "info";
    }
  };

  return (
    <div className="flex flex-col h-full">
      <div className="flex items-center justify-between px-4 py-3 border-b border-[var(--border)]">
        <h3 className="font-medium">AI审核报告 {chapterId && `(${chapterId})`}</h3>
        <div className="flex gap-2">
          <button
            onClick={onIgnoreAll}
            disabled={loading || issues.length === 0}
            className="px-3 py-1.5 text-sm rounded-md bg-[var(--muted)] hover:bg-gray-300 dark:hover:bg-gray-600 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            全部忽略
          </button>
          <button
            onClick={onApplyAll}
            disabled={loading || issues.length === 0}
            className="px-3 py-1.5 text-sm rounded-md bg-[var(--primary)] text-[var(--primary-foreground)] hover:opacity-90 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            全部应用
          </button>
        </div>
      </div>

      <div className="p-4 border-b border-[var(--border)]">
        <div className={`flex items-center gap-6 p-4 rounded-lg ${getScoreBgColor(result.score || 0)}`}>
          <div className="text-center">
            <div className={`text-4xl font-bold ${getScoreColor(result.score || 0)}`}>
              {result.score || 0}
            </div>
            <div className="text-sm text-[var(--muted-foreground)]">质量评分</div>
          </div>
          <div className="flex-1">
            <div className="grid grid-cols-3 gap-4 text-center">
              <div>
                <div className="text-2xl font-semibold text-red-600">{errorCount}</div>
                <div className="text-xs text-[var(--muted-foreground)]">问题</div>
              </div>
              <div>
                <div className="text-2xl font-semibold text-yellow-600">{warningCount}</div>
                <div className="text-xs text-[var(--muted-foreground)]">警告</div>
              </div>
              <div>
                <div className="text-2xl font-semibold text-[var(--primary)]">{suggestionCount}</div>
                <div className="text-xs text-[var(--muted-foreground)]">建议</div>
              </div>
            </div>
          </div>
        </div>
        {result.summary && (
          <p className="mt-3 text-sm text-[var(--muted-foreground)]">
            {result.summary}
          </p>
        )}
      </div>

      <div className="flex-1 overflow-y-auto">
        {issues.length === 0 ? (
          <div className="flex items-center justify-center h-32 text-[var(--muted-foreground)]">
            未发现明显问题
          </div>
        ) : (
          <div className="divide-y divide-gray-100 dark:divide-gray-800">
            {issues.map((issue, idx) => (
              <div key={issue.id || idx} className="p-4">
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-start gap-2 flex-1">
                    <Badge variant={getTypeBadgeVariant(issue.type)}>
                      {issue.type === "error" ? "问题" : issue.type === "warning" ? "警告" : "建议"}
                    </Badge>
                    <span className="text-xs text-[var(--muted-foreground)]">{issue.category}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => onIgnoreIssue?.(issue)}
                      disabled={loading}
                      className="px-2 py-1 text-xs rounded hover:bg-gray-100 dark:hover:bg-gray-700 disabled:opacity-50"
                    >
                      忽略
                    </button>
                    <button
                      onClick={() => onApplyIssue?.(issue)}
                      disabled={loading}
                      className="px-2 py-1 text-xs rounded bg-[var(--primary)] text-[var(--primary-foreground)] hover:opacity-90 disabled:opacity-50"
                    >
                      应用
                    </button>
                  </div>
                </div>

                <p className="text-sm font-medium mt-2">{issue.location}</p>
                <p className="text-xs text-[var(--muted-foreground)] mt-1">
                  {issue.reason}
                </p>

                {issue.original && issue.suggested && (
                  <div className="mt-3 p-3 bg-[var(--muted)] dark:bg-gray-800 rounded text-xs">
                    <div className="mb-2">
                      <span className="text-[var(--muted-foreground)]">原文:</span>
                      <pre className="mt-1 p-2 bg-red-50 dark:bg-red-900/20 rounded text-red-700 dark:text-red-300 whitespace-pre-wrap">
                        {issue.original}
                      </pre>
                    </div>
                    <div>
                      <span className="text-[var(--muted-foreground)]">修改为:</span>
                      <pre className="mt-1 p-2 bg-green-50 dark:bg-green-900/20 rounded text-green-700 dark:text-green-300 whitespace-pre-wrap">
                        {issue.suggested}
                      </pre>
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};