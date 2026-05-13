"use client";

import React, { useMemo } from "react";
import { SplitSquareHorizontal, AlignLeft } from "lucide-react";

interface DiffLine {
  type: "added" | "removed" | "unchanged";
  content: string;
  lineNumber?: number;
  oldLineNumber?: number;
  newLineNumber?: number;
}

interface VersionComparePanelProps {
  oldVersion: {
    id: string;
    content: string;
    title?: string;
  };
  newVersion: {
    id: string;
    content: string;
    title?: string;
  };
  mode?: "side-by-side" | "inline";
  onModeChange?: (mode: "side-by-side" | "inline") => void;
  onClose?: () => void;
}

export const VersionComparePanel: React.FC<VersionComparePanelProps> = ({
  oldVersion,
  newVersion,
  mode = "side-by-side",
  onModeChange,
  onClose,
}) => {
  const { diffLines, stats } = useMemo(() => {
    return computeDiff(oldVersion.content, newVersion.content);
  }, [oldVersion.content, newVersion.content]);

  const renderSideBySide = () => (
    <div className="flex h-full">
      <div className="flex-1 border-r border-gray-200 dark:border-gray-700 overflow-auto">
        <div className="sticky top-0 bg-gray-100 dark:bg-gray-800 px-4 py-2 text-sm font-medium border-b border-gray-200 dark:border-gray-700">
          <span className="text-gray-500">旧版本:</span> {oldVersion.title || oldVersion.id}
        </div>
        <div className="font-mono text-sm">
          {diffLines
            .filter((line) => line.type !== "added")
            .map((line, idx) => (
              <div
                key={`old-${idx}`}
                className={`flex min-h-[24px] ${
                  line.type === "removed"
                    ? "bg-red-50 dark:bg-red-900/20"
                    : ""
                }`}
              >
                <span className="w-12 flex-shrink-0 text-right pr-2 text-gray-400 select-none border-r border-gray-200 dark:border-gray-700">
                  {line.oldLineNumber || ""}
                </span>
                <pre className="flex-1 px-2 whitespace-pre-wrap break-all">
                  {line.type === "removed" && "- "}
                  {line.content}
                </pre>
              </div>
            ))}
        </div>
      </div>

      <div className="flex-1 overflow-auto">
        <div className="sticky top-0 bg-gray-100 dark:bg-gray-800 px-4 py-2 text-sm font-medium border-b border-gray-200 dark:border-gray-700">
          <span className="text-gray-500">新版本:</span> {newVersion.title || newVersion.id}
        </div>
        <div className="font-mono text-sm">
          {diffLines
            .filter((line) => line.type !== "removed")
            .map((line, idx) => (
              <div
                key={`new-${idx}`}
                className={`flex min-h-[24px] ${
                  line.type === "added"
                    ? "bg-green-50 dark:bg-green-900/20"
                    : ""
                }`}
              >
                <span className="w-12 flex-shrink-0 text-right pr-2 text-gray-400 select-none border-r border-gray-200 dark:border-gray-700">
                  {line.newLineNumber || ""}
                </span>
                <pre className="flex-1 px-2 whitespace-pre-wrap break-all">
                  {line.type === "added" && "+ "}
                  {line.content}
                </pre>
              </div>
            ))}
        </div>
      </div>
    </div>
  );

  const renderInline = () => (
    <div className="h-full overflow-auto font-mono text-sm">
      <div className="sticky top-0 bg-gray-100 dark:bg-gray-800 px-4 py-2 text-sm font-medium border-b border-gray-200 dark:border-gray-700">
        行内对比 - {oldVersion.title || oldVersion.id} → {newVersion.title || newVersion.id}
      </div>
      {diffLines.map((line, idx) => (
        <div
          key={idx}
          className={`flex min-h-[24px] ${
            line.type === "added"
              ? "bg-green-50 dark:bg-green-900/20"
              : line.type === "removed"
              ? "bg-red-50 dark:bg-red-900/20"
              : ""
          }`}
        >
          <span className="w-12 flex-shrink-0 text-right pr-2 text-gray-400 select-none border-r border-gray-200 dark:border-gray-700">
            {line.lineNumber || ""}
          </span>
          <span
            className={`w-6 flex-shrink-0 text-center select-none ${
              line.type === "added"
                ? "text-green-600"
                : line.type === "removed"
                ? "text-red-600"
                : "text-gray-400"
            }`}
          >
            {line.type === "added" ? "+" : line.type === "removed" ? "-" : " "}
          </span>
          <pre className="flex-1 px-2 whitespace-pre-wrap break-all">
            {line.content}
          </pre>
        </div>
      ))}
    </div>
  );

  return (
    <div className="flex flex-col h-full">
      <div className="flex items-center justify-between px-4 py-3 border-b border-gray-200 dark:border-gray-700">
        <div className="flex items-center gap-4">
          <span className="font-medium">版本对比</span>
          <div className="flex items-center gap-2 text-xs">
            <span className="text-green-600">+{stats.added}行</span>
            <span className="text-red-600">-{stats.removed}行</span>
            <span className="text-gray-500">{stats.unchanged}行未变</span>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <div className="flex bg-gray-100 dark:bg-gray-800 rounded p-0.5">
            <button
              onClick={() => onModeChange?.("side-by-side")}
              className={`px-2 py-1 text-xs rounded flex items-center gap-1 ${
                mode === "side-by-side"
                  ? "bg-white dark:bg-gray-700 shadow"
                  : ""
              }`}
            >
              <SplitSquareHorizontal size={12} />
              左右
            </button>
            <button
              onClick={() => onModeChange?.("inline")}
              className={`px-2 py-1 text-xs rounded flex items-center gap-1 ${
                mode === "inline"
                  ? "bg-white dark:bg-gray-700 shadow"
                  : ""
              }`}
            >
              <AlignLeft size={12} />
              行内
            </button>
          </div>
          {onClose && (
            <button
              onClick={onClose}
              className="px-2 py-1 text-sm hover:bg-gray-100 dark:hover:bg-gray-700 rounded"
            >
              关闭
            </button>
          )}
        </div>
      </div>

      <div className="flex-1 overflow-hidden">
        {mode === "side-by-side" ? renderSideBySide() : renderInline()}
      </div>
    </div>
  );
};

function computeDiff(oldText: string, newText: string) {
  const oldLines = oldText.split("\n");
  const newLines = newText.split("\n");

  const diffLines: DiffLine[] = [];
  const stats = { added: 0, removed: 0, unchanged: 0 };

  let oldLineNum = 1;
  let newLineNum = 1;

  const lcs = longestCommonSubsequence(oldLines, newLines);
  let lcsIdx = 0;
  let oldIdx = 0;
  let newIdx = 0;

  while (oldIdx < oldLines.length || newIdx < newLines.length) {
    if (lcsIdx < lcs.length && oldIdx < oldLines.length && newIdx < newLines.length &&
        oldLines[oldIdx] === lcs[lcsIdx] && newLines[newIdx] === lcs[lcsIdx]) {
      diffLines.push({
        type: "unchanged",
        content: oldLines[oldIdx],
        lineNumber: oldLineNum,
        oldLineNumber: oldLineNum,
        newLineNumber: newLineNum,
      });
      stats.unchanged++;
      oldIdx++;
      newIdx++;
      oldLineNum++;
      newLineNum++;
      lcsIdx++;
    } else {
      if (oldIdx < oldLines.length && (lcsIdx >= lcs.length || oldLines[oldIdx] !== lcs[lcsIdx])) {
        diffLines.push({
          type: "removed",
          content: oldLines[oldIdx],
          oldLineNumber: oldLineNum,
        });
        stats.removed++;
        oldIdx++;
        oldLineNum++;
      }

      if (newIdx < newLines.length && (lcsIdx >= lcs.length || newLines[newIdx] !== lcs[lcsIdx])) {
        diffLines.push({
          type: "added",
          content: newLines[newIdx],
          newLineNumber: newLineNum,
        });
        stats.added++;
        newIdx++;
        newLineNum++;
      }
    }
  }

  return { diffLines, stats };
}

function longestCommonSubsequence(a: string[], b: string[]): string[] {
  const m = a.length;
  const n = b.length;
  const dp: number[][] = Array(m + 1)
    .fill(null)
    .map(() => Array(n + 1).fill(0));

  for (let i = 1; i <= m; i++) {
    for (let j = 1; j <= n; j++) {
      if (a[i - 1] === b[j - 1]) {
        dp[i][j] = dp[i - 1][j - 1] + 1;
      } else {
        dp[i][j] = Math.max(dp[i - 1][j], dp[i][j - 1]);
      }
    }
  }

  const result: string[] = [];
  let i = m,
    j = n;
  while (i > 0 && j > 0) {
    if (a[i - 1] === b[j - 1]) {
      result.unshift(a[i - 1]);
      i--;
      j--;
    } else if (dp[i - 1][j] > dp[i][j - 1]) {
      i--;
    } else {
      j--;
    }
  }

  return result;
}