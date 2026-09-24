"use client";

import React, { useState, useCallback } from "react";
import { History, RotateCcw, Eye, ChevronDown, ChevronUp } from "lucide-react";

export interface ChapterVersion {
  version_id: string;
  filename: string;
  created_at: string;
  word_count: number;
  title: string;
  content?: string;
}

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

interface VersionHistoryPanelProps {
  projectId?: string;
  volume?: number;
  chapter?: number;
  onClose?: () => void;
  versions?: ChapterVersion[];
  logs?: ChapterLog[];
  onViewVersion?: (version: ChapterVersion) => void;
  onRestoreVersion?: (version: ChapterVersion) => Promise<boolean>;
  onViewLog?: (log: ChapterLog) => void;
  currentVersionId?: string;
  loading?: boolean;
}

export const VersionHistoryPanel: React.FC<VersionHistoryPanelProps> = ({
  projectId,
  volume,
  chapter,
  onClose,
  versions = [],
  logs = [],
  onViewVersion,
  onRestoreVersion,
  onViewLog,
  currentVersionId,
  loading,
}) => {
  const [expandedVersion, setExpandedVersion] = useState<string | null>(null);
  const [restoringId, setRestoringId] = useState<string | null>(null);
  const [viewMode, setViewMode] = useState<"list" | "compare">("list");
  const [compareVersions, setCompareVersions] = useState<[string | null, string | null]>([null, null]);

  const handleRestore = useCallback(async (version: ChapterVersion) => {
    if (restoringId) return;
    
    const confirmed = window.confirm(`确定要恢复到版本「${version.version_id}」吗？\n当前版本将自动备份。`);
    if (!confirmed) return;

    setRestoringId(version.version_id);
    try {
      if (!onRestoreVersion) {
        alert("暂不支持版本恢复");
        return;
      }
      const success = await onRestoreVersion(version);
      if (success) {
        alert("版本已恢复");
      } else {
        alert("恢复失败");
      }
    } finally {
      setRestoringId(null);
    }
  }, [onRestoreVersion, restoringId]);

  const toggleExpand = useCallback((versionId: string) => {
    setExpandedVersion((prev) => (prev === versionId ? null : versionId));
  }, []);

  const formatDate = (dateStr: string) => {
    const date = new Date(dateStr);
    return date.toLocaleString("zh-CN", {
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
  };

  const formatWordCount = (count: number) => {
    if (count >= 10000) {
      return `${(count / 10000).toFixed(1)}万字`;
    }
    return `${count.toLocaleString()}字`;
  };

  const getActionLabel = (action: string) => {
    const labels: Record<string, string> = {
      apply_suggestion: "应用建议",
      restore_version: "恢复版本",
      batch_fix: "批量修复",
      manual_edit: "手动编辑",
    };
    return labels[action] || action;
  };

  const getActionColor = (action: string) => {
    const colors: Record<string, string> = {
      apply_suggestion: "bg-blue-100 text-blue-700",
      restore_version: "bg-purple-100 text-purple-700",
      batch_fix: "bg-green-100 text-green-700",
      manual_edit: "bg-gray-100 text-gray-700",
    };
    return colors[action] || "bg-gray-100 text-gray-700";
  };

  const getVersionChange = (index: number) => {
    if (index >= versions.length - 1) return null;
    const current = versions[index];
    const previous = versions[index + 1];
    const diff = current.word_count - previous.word_count;
    return diff;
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
          <History size={16} />
          <span className="font-medium">版本历史</span>
          <span className="text-xs text-[var(--muted-foreground)]">({versions.length})</span>
        </div>
        <div className="flex gap-1">
          <button
            onClick={() => setViewMode("list")}
            className={`px-2 py-1 text-xs rounded ${
              viewMode === "list"
                ? "bg-blue-100 text-blue-700"
                : "hover:bg-gray-100 dark:hover:bg-gray-700"
            }`}
          >
            列表
          </button>
          <button
            onClick={() => setViewMode("compare")}
            className={`px-2 py-1 text-xs rounded ${
              viewMode === "compare"
                ? "bg-blue-100 text-blue-700"
                : "hover:bg-gray-100 dark:hover:bg-gray-700"
            }`}
          >
            对比
          </button>
        </div>
      </div>

      {versions.length === 0 ? (
        <div className="flex flex-col items-center justify-center h-32 text-[var(--muted-foreground)]">
          <History size={32} className="mb-2 opacity-30" />
          <p className="text-sm">暂无版本记录</p>
        </div>
      ) : viewMode === "list" ? (
        <div className="flex-1 overflow-y-auto">
          {versions.map((version, index) => {
            const change = getVersionChange(index);
            const isExpanded = expandedVersion === version.version_id;
            const isRestoring = restoringId === version.version_id;
            const isCurrent = version.version_id === currentVersionId;

            return (
              <div
                key={version.version_id}
                className={`border-b border-gray-100 dark:border-gray-800 ${
                  isCurrent ? "bg-[color-mix(in_srgb,var(--primary)_10%,transparent)]" : ""
                }`}
              >
                <div className="flex items-center justify-between p-3 hover:bg-[var(--muted)]/50">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-medium truncate">
                        {version.version_id}
                      </span>
                      {isCurrent && (
                        <span className="px-1.5 py-0.5 text-xs bg-[var(--primary)] text-[var(--primary-foreground)] rounded">
                          当前
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-3 mt-1 text-xs text-[var(--muted-foreground)]">
                      <span>{formatDate(version.created_at)}</span>
                      <span>{formatWordCount(version.word_count)}</span>
                      {change !== null && (
                        <span className={change > 0 ? "text-green-600" : "text-red-600"}>
                          {change > 0 ? "+" : ""}{change}
                        </span>
                      )}
                    </div>
                  </div>
                  <div className="flex items-center gap-1">
                    <button
                      onClick={() => toggleExpand(version.version_id)}
                      className="p-1.5 rounded hover:bg-gray-100 dark:hover:bg-gray-700"
                      title="查看详情"
                    >
                      {isExpanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                    </button>
                    <button
                      onClick={() => onViewVersion?.(version)}
                      className="p-1.5 rounded hover:bg-gray-100 dark:hover:bg-gray-700"
                      title="查看内容"
                    >
                      <Eye size={14} />
                    </button>
                    {!isCurrent && (
                      <button
                        onClick={() => handleRestore(version)}
                        disabled={isRestoring}
                        className="p-1.5 rounded hover:bg-gray-100 dark:hover:bg-gray-700 disabled:opacity-50"
                        title="恢复此版本"
                      >
                        {isRestoring ? (
                          <div className="w-3.5 h-3.5 border border-gray-300 border-t-gray-600 rounded-full animate-spin" />
                        ) : (
                          <RotateCcw size={14} />
                        )}
                      </button>
                    )}
                  </div>
                </div>

                {isExpanded && (
                  <div className="px-3 pb-3 text-xs text-[var(--muted-foreground)]">
                    <p>文件: {version.filename}</p>
                    <p>标题: {version.title}</p>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      ) : (
        <CompareView
          versions={versions}
          onSelectVersion={(v) => {
            if (!compareVersions[0]) {
              setCompareVersions([v.version_id, null]);
            } else if (!compareVersions[1]) {
              setCompareVersions([compareVersions[0], v.version_id]);
            } else {
              setCompareVersions([v.version_id, compareVersions[1]]);
            }
          }}
          selectedVersions={compareVersions}
          onViewVersion={onViewVersion}
        />
      )}

      {logs.length > 0 && (
        <div className="border-t border-[var(--border)]">
          <div className="px-4 py-2 bg-[var(--muted)] dark:bg-gray-800">
            <span className="text-sm font-medium">修改记录</span>
          </div>
          <div className="max-h-48 overflow-y-auto">
            {logs.map((log, idx) => (
              <div
                key={idx}
                className="px-4 py-2 border-b border-gray-100 dark:border-gray-800 hover:bg-[var(--muted)]/50 cursor-pointer"
                onClick={() => onViewLog?.(log)}
              >
                <div className="flex items-center justify-between">
                  <span className={`px-1.5 py-0.5 text-xs rounded ${getActionColor(log.action)}`}>
                    {getActionLabel(log.action)}
                  </span>
                  <span className="text-xs text-[var(--muted-foreground)]">
                    {formatDate(log.timestamp)}
                  </span>
                </div>
                <p className="text-xs text-[var(--muted-foreground)] mt-1 truncate">
                  {log.user}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

interface CompareViewProps {
  versions: ChapterVersion[];
  onSelectVersion: (version: ChapterVersion) => void;
  selectedVersions: [string | null, string | null];
  onViewVersion?: (version: ChapterVersion) => void;
}

const CompareView: React.FC<CompareViewProps> = ({
  versions,
  onSelectVersion,
  selectedVersions,
  onViewVersion,
}) => {
  const leftVersion = versions.find((v) => v.version_id === selectedVersions[0]);
  const rightVersion = versions.find((v) => v.version_id === selectedVersions[1]);

  return (
    <div className="flex-1 overflow-hidden">
      <div className="flex h-10 border-b border-[var(--border)]">
        <div className="flex-1 p-2 text-center text-sm font-medium border-r border-[var(--border)]">
          {leftVersion ? leftVersion.version_id : "选择版本A"}
        </div>
        <div className="flex-1 p-2 text-center text-sm font-medium">
          {rightVersion ? rightVersion.version_id : "选择版本B"}
        </div>
      </div>

      <div className="flex flex-1 overflow-hidden">
        <div className="flex-1 overflow-y-auto p-2 border-r border-[var(--border)]">
          <div className="space-y-1">
            {versions.slice(0, 10).map((version) => (
              <button
                key={version.version_id}
                onClick={() => onSelectVersion(version)}
                className={`w-full p-2 text-left text-sm rounded ${
                  selectedVersions[0] === version.version_id
                    ? "bg-[color-mix(in_srgb,var(--primary)_14%,transparent)]"
                    : "hover:bg-gray-100 dark:hover:bg-gray-700"
                }`}
              >
                {version.version_id}
              </button>
            ))}
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-2">
          {rightVersion ? (
            <div className="space-y-1">
              {versions.map((version) => (
                <button
                  key={version.version_id}
                  onClick={() => onSelectVersion(version)}
                  className={`w-full p-2 text-left text-sm rounded ${
                    selectedVersions[1] === version.version_id
                      ? "bg-[color-mix(in_srgb,var(--primary)_14%,transparent)]"
                      : "hover:bg-gray-100 dark:hover:bg-gray-700"
                  }`}
                >
                  {version.version_id}
                </button>
              ))}
            </div>
          ) : (
            <div className="flex items-center justify-center h-full text-[var(--muted-foreground)] text-sm">
              从左侧选择一个版本
            </div>
          )}
        </div>
      </div>

      {leftVersion && rightVersion && onViewVersion && (
        <div className="p-2 border-t border-[var(--border)]">
          <button
            onClick={() => onViewVersion(leftVersion)}
            className="w-full p-2 text-sm bg-[var(--primary)] text-[var(--primary-foreground)] rounded hover:bg-blue-600"
          >
            查看对比
          </button>
        </div>
      )}
    </div>
  );
};