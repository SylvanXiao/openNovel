"use client";

import React, { useState } from "react";
import { FileText, Filter, ChevronRight, User, Clock, CheckCircle, XCircle } from "lucide-react";

export interface ChapterLog {
  timestamp: string;
  volume: number;
  chapter: number;
  action: string;
  original?: string;
  suggested?: string;
  reason?: string;
  version_id?: string;
  user: string;
}

interface ChapterLogsPanelProps {
  projectId?: string;
  volume?: number;
  chapter?: number;
  onClose?: () => void;
  logs?: ChapterLog[];
  onViewDetail?: (log: ChapterLog) => void;
  onFilterChange?: (filter: LogFilter) => void;
  loading?: boolean;
}

interface LogFilter {
  action?: string;
  user?: string;
  volume?: number;
  chapter?: number;
}

export const ChapterLogsPanel: React.FC<ChapterLogsPanelProps> = ({
  projectId,
  volume,
  chapter,
  onClose,
  logs = [],
  onViewDetail,
  onFilterChange,
  loading,
}) => {
  const [filter, setFilter] = useState<LogFilter>({});
  const [expandedLog, setExpandedLog] = useState<number | null>(null);

  const filteredLogs = logs.filter((log) => {
    if (filter.action && log.action !== filter.action) return false;
    if (filter.user && log.user !== filter.user) return false;
    if (filter.volume && log.volume !== filter.volume) return false;
    if (filter.chapter && log.chapter !== filter.chapter) return false;
    return true;
  });

  const uniqueActions = [...new Set(logs.map((l) => l.action))];
  const uniqueUsers = [...new Set(logs.map((l) => l.user))];

  const getActionInfo = (action: string) => {
    const infoMap: Record<string, { label: string; icon: React.ReactNode; color: string }> = {
      apply_suggestion: {
        label: "应用建议",
        icon: <CheckCircle size={14} />,
        color: "text-green-600 bg-green-50 dark:bg-green-900/20",
      },
      restore_version: {
        label: "恢复版本",
        icon: <Clock size={14} />,
        color: "text-purple-600 bg-purple-50 dark:bg-purple-900/20",
      },
      batch_fix: {
        label: "批量修复",
        icon: <CheckCircle size={14} />,
        color: "text-[var(--primary)] bg-[color-mix(in_srgb,var(--primary)_10%,transparent)]",
      },
      manual_edit: {
        label: "手动编辑",
        icon: <FileText size={14} />,
        color: "text-gray-600 bg-[var(--muted)] dark:bg-gray-800",
      },
      ignore_suggestion: {
        label: "忽略建议",
        icon: <XCircle size={14} />,
        color: "text-orange-600 bg-orange-50 dark:bg-orange-900/20",
      },
    };
    return infoMap[action] || {
      label: action,
      icon: <FileText size={14} />,
      color: "text-gray-600 bg-[var(--muted)]",
    };
  };

  const formatDate = (dateStr: string) => {
    const date = new Date(dateStr);
    return date.toLocaleString("zh-CN", {
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
  };

  const handleFilterChange = (key: keyof LogFilter, value: any) => {
    const newFilter = { ...filter, [key]: value || undefined };
    setFilter(newFilter);
    onFilterChange?.(newFilter);
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-32">
        <div className="flex items-center gap-2 text-[var(--muted-foreground)]">
          <div className="w-4 h-4 border-2 border-gray-300 border-t-gray-600 rounded-full animate-spin" />
          加载中...
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full">
      <div className="flex items-center justify-between px-4 py-3 border-b border-[var(--border)]">
        <div className="flex items-center gap-2">
          <FileText size={16} />
          <span className="font-medium">修改记录</span>
          <span className="text-xs text-[var(--muted-foreground)]">({filteredLogs.length})</span>
        </div>
        <button
          onClick={() => setFilter({})}
          className="text-xs text-[var(--primary)] hover:underline"
        >
          清除筛选
        </button>
      </div>

      <div className="px-4 py-2 border-b border-gray-100 dark:border-gray-800 bg-[var(--muted)] dark:bg-gray-800/50">
        <div className="flex items-center gap-2 text-xs">
          <Filter size={12} className="text-[var(--muted-foreground)]" />
          <select
            value={filter.action || ""}
            onChange={(e) => handleFilterChange("action", e.target.value)}
            className="px-2 py-1 rounded border bg-white dark:bg-gray-700"
          >
            <option value="">全部操作</option>
            {uniqueActions.map((action) => (
              <option key={action} value={action}>
                {getActionInfo(action).label}
              </option>
            ))}
          </select>
          <select
            value={filter.user || ""}
            onChange={(e) => handleFilterChange("user", e.target.value)}
            className="px-2 py-1 rounded border bg-white dark:bg-gray-700"
          >
            <option value="">全部用户</option>
            {uniqueUsers.map((user) => (
              <option key={user} value={user}>
                {user}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto">
        {filteredLogs.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-32 text-[var(--muted-foreground)]">
            <FileText size={32} className="mb-2 opacity-30" />
            <p className="text-sm">暂无修改记录</p>
          </div>
        ) : (
          <div className="divide-y divide-gray-100 dark:divide-gray-800">
            {filteredLogs.map((log, idx) => {
              const actionInfo = getActionInfo(log.action);
              const isExpanded = expandedLog === idx;

              return (
                <div
                  key={idx}
                  className="hover:bg-[var(--muted)]/50"
                >
                  <div
                    className="flex items-center justify-between p-3 cursor-pointer"
                    onClick={() => setExpandedLog(isExpanded ? null : idx)}
                  >
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2">
                        <span
                          className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs ${actionInfo.color}`}
                        >
                          {actionInfo.icon}
                          {actionInfo.label}
                        </span>
                        <span className="text-xs text-[var(--muted-foreground)]">
                          第{log.volume}卷第{log.chapter}章
                        </span>
                      </div>
                      <div className="flex items-center gap-3 mt-1 text-xs text-[var(--muted-foreground)]">
                        <span className="flex items-center gap-1">
                          <User size={10} />
                          {log.user}
                        </span>
                        <span className="flex items-center gap-1">
                          <Clock size={10} />
                          {formatDate(log.timestamp)}
                        </span>
                      </div>
                    </div>
                    <ChevronRight
                      size={16}
                      className={`text-[var(--muted-foreground)] transition-transform ${
                        isExpanded ? "rotate-90" : ""
                      }`}
                    />
                  </div>

                  {isExpanded && (
                    <div
                      className="px-4 pb-4 text-sm"
                      onClick={() => onViewDetail?.(log)}
                    >
                      <div className="space-y-2">
                        <div className="grid grid-cols-2 gap-2 text-xs">
                          <div className="p-2 bg-[var(--muted)] dark:bg-gray-800 rounded">
                            <div className="text-[var(--muted-foreground)] mb-1">时间</div>
                            <div>{formatDate(log.timestamp)}</div>
                          </div>
                          <div className="p-2 bg-[var(--muted)] dark:bg-gray-800 rounded">
                            <div className="text-[var(--muted-foreground)] mb-1">操作者</div>
                            <div>{log.user}</div>
                          </div>
                        </div>

                        {log.original && (
                          <div>
                            <div className="text-xs text-[var(--muted-foreground)] mb-1">原文:</div>
                            <div className="p-2 bg-red-50 dark:bg-red-900/20 rounded text-xs text-red-700 dark:text-red-300 whitespace-pre-wrap max-h-24 overflow-y-auto">
                              {log.original}
                            </div>
                          </div>
                        )}

                        {log.suggested && (
                          <div>
                            <div className="text-xs text-[var(--muted-foreground)] mb-1">修改为:</div>
                            <div className="p-2 bg-green-50 dark:bg-green-900/20 rounded text-xs text-green-700 dark:text-green-300 whitespace-pre-wrap max-h-24 overflow-y-auto">
                              {log.suggested}
                            </div>
                          </div>
                        )}

                        {log.reason && (
                          <div>
                            <div className="text-xs text-[var(--muted-foreground)] mb-1">原因:</div>
                            <div className="text-xs">{log.reason}</div>
                          </div>
                        )}

                        {log.version_id && (
                          <div className="text-xs text-[var(--muted-foreground)]">
                            版本ID: {log.version_id}
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};