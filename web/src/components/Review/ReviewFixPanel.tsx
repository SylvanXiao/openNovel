"use client";

import React, { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";

export interface ReviewFixItem {
  id: string;
  type: "error" | "warning" | "suggestion";
  category: string;
  location: string;
  original: string;
  suggested: string;
  reason: string;
}

interface ReviewFixPanelProps {
  fixes: ReviewFixItem[];
  onApply: (id: string) => void;
  onApplyAll: () => void;
  onIgnore: (id: string) => void;
  onIgnoreAll: () => void;
  loading?: boolean;
}

export const ReviewFixPanel: React.FC<ReviewFixPanelProps> = ({
  fixes,
  onApply,
  onApplyAll,
  onIgnore,
  onIgnoreAll,
  loading,
}) => {
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const handleToggle = (id: string) => {
    setExpandedId(expandedId === id ? null : id);
  };

  const getTypeIcon = (type: ReviewFixItem["type"]) => {
    switch (type) {
      case "error":
        return <span className="text-red-500">✕</span>;
      case "warning":
        return <span className="text-yellow-500">△</span>;
      case "suggestion":
        return <span className="text-[var(--primary)]">○</span>;
    }
  };

  const getTypeLabel = (type: ReviewFixItem["type"]) => {
    switch (type) {
      case "error":
        return "问题";
      case "warning":
        return "警告";
      case "suggestion":
        return "建议";
    }
  };

  return (
    <div className="flex flex-col h-full">
      <div className="flex items-center justify-between px-4 py-3 border-b border-[var(--border)]">
        <h3 className="font-medium">一键修复 ({fixes.length})</h3>
        <div className="flex gap-2">
          <Button
            size="sm"
            variant="secondary"
            onClick={onIgnoreAll}
            disabled={loading || fixes.length === 0}
          >
            全部忽略
          </Button>
          <Button
            size="sm"
            onClick={onApplyAll}
            disabled={loading || fixes.length === 0}
          >
            全部应用
          </Button>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto">
        {fixes.length === 0 ? (
          <div className="flex items-center justify-center h-32 text-[var(--muted-foreground)]">
            暂无修复项
          </div>
        ) : (
          <div className="divide-y divide-gray-100 dark:divide-gray-800">
            {fixes.map((fix) => (
              <div
                key={fix.id}
                className="p-4 hover:bg-[var(--muted)]/50"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-start gap-2 flex-1">
                    <span className="mt-0.5">{getTypeIcon(fix.type)}</span>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-1">
                        <Badge variant={fix.type === "error" ? "error" : fix.type === "warning" ? "warning" : "info"}>
                          {getTypeLabel(fix.type)}
                        </Badge>
                        <span className="text-xs text-[var(--muted-foreground)]">{fix.category}</span>
                      </div>
                      <p className="text-sm font-medium mb-1">{fix.location}</p>
                      <p className="text-xs text-[var(--muted-foreground)]">
                        {fix.reason}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => onIgnore(fix.id)}
                      disabled={loading}
                    >
                      忽略
                    </Button>
                    <Button
                      size="sm"
                      onClick={() => onApply(fix.id)}
                      disabled={loading}
                    >
                      应用
                    </Button>
                  </div>
                </div>

                <button
                  onClick={() => handleToggle(fix.id)}
                  className="mt-3 w-full text-xs text-left text-[var(--muted-foreground)] hover:text-gray-700 dark:hover:text-[var(--muted-foreground)]"
                >
                  {expandedId === fix.id ? "收起详情 ▲" : "查看详情 ▼"}
                </button>

                {expandedId === fix.id && (
                  <div className="mt-3 p-3 bg-[var(--muted)] rounded text-xs font-mono">
                    <div className="mb-2">
                      <span className="text-[var(--muted-foreground)]">原文:</span>
                      <pre className="mt-1 p-2 bg-red-50 dark:bg-red-900/20 rounded text-red-700 dark:text-red-300 whitespace-pre-wrap">
                        {fix.original}
                      </pre>
                    </div>
                    <div>
                      <span className="text-[var(--muted-foreground)]">修改为:</span>
                      <pre className="mt-1 p-2 bg-green-50 dark:bg-green-900/20 rounded text-green-700 dark:text-green-300 whitespace-pre-wrap">
                        {fix.suggested}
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