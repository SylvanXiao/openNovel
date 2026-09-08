"use client";

import { useState, useCallback } from "react";
import { api } from "@/lib/api";
import type {
  ChapterVersion,
  VersionDiff,
  VersionCompareResult,
} from "@/types/workspace";

export type { ChapterVersion, VersionDiff, VersionCompareResult };

export interface UseChapterVersionsOptions {
  projectId?: string;
}

export function useChapterVersions(options: UseChapterVersionsOptions = {}) {
  const { projectId } = options;

  const [versions, setVersions] = useState<ChapterVersion[]>([]);
  const [currentVersion, setCurrentVersion] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [compareResult, setCompareResult] = useState<VersionCompareResult | null>(null);

  const loadVersions = useCallback(async (volume: number, chapter: number) => {
    if (!projectId) return;

    setIsLoading(true);
    try {
      const data = await api.listVersions(projectId, volume, chapter);
      setVersions((data.versions || []) as unknown as ChapterVersion[]);
      setCurrentVersion(data.current_version || null);
    } catch (err) {
      console.error("加载版本历史失败:", err);
    } finally {
      setIsLoading(false);
    }
  }, [projectId]);

  const createVersion = useCallback(async (
    volume: number,
    chapter: number,
    options: {
      action: string;
      description: string;
      creator_type: 'user' | 'ai' | 'system';
    }
  ) => {
    if (!projectId) return null;

    setIsLoading(true);
    try {
      const result = await api.createVersion(projectId, volume, chapter, options);
      if (result.version) {
        await loadVersions(volume, chapter);
        return result.version;
      }
      return null;
    } catch (err) {
      console.error("创建版本失败:", err);
      return null;
    } finally {
      setIsLoading(false);
    }
  }, [projectId, loadVersions]);

  const getVersionContent = useCallback(async (
    volume: number,
    chapter: number,
    version: string
  ): Promise<string | null> => {
    if (!projectId) return null;

    try {
      const data = await api.getVersionContent(projectId, volume, chapter, version);
      return data.content || null;
    } catch (err) {
      console.error("获取版本内容失败:", err);
      return null;
    }
  }, [projectId]);

  const compareVersions = useCallback(async (
    volume: number,
    chapter: number,
    fromVersion: string,
    toVersion: string
  ) => {
    if (!projectId) return null;

    setIsLoading(true);
    try {
      const data = await api.compareVersions(projectId, volume, chapter, fromVersion, toVersion);
      const result: VersionCompareResult = {
        from_version: fromVersion,
        to_version: toVersion,
        stats: (data.stats as unknown as VersionCompareResult["stats"]) || { added: 0, removed: 0, from_words: 0, to_words: 0 },
        diff: (data.diff || []) as unknown as VersionDiff[],
      };
      setCompareResult(result);
      return result;
    } catch (err) {
      console.error("版本对比失败:", err);
      return null;
    } finally {
      setIsLoading(false);
    }
  }, [projectId]);

  const rollbackToVersion = useCallback(async (
    volume: number,
    chapter: number,
    targetVersion: string,
    createBackup: boolean = true
  ): Promise<{ success: boolean; new_version?: string; message?: string }> => {
    if (!projectId) return { success: false, message: "项目ID不存在" };

    setIsLoading(true);
    try {
      const result = await api.rollbackVersion(projectId, volume, chapter, targetVersion, createBackup);
      if (result.success) {
        await loadVersions(volume, chapter);
      }
      return result;
    } catch (err) {
      console.error("版本回滚失败:", err);
      return { success: false, message: "回滚失败" };
    } finally {
      setIsLoading(false);
    }
  }, [projectId, loadVersions]);

  const clearCompareResult = useCallback(() => {
    setCompareResult(null);
  }, []);

  return {
    versions,
    currentVersion,
    isLoading,
    compareResult,
    loadVersions,
    createVersion,
    getVersionContent,
    compareVersions,
    rollbackToVersion,
    clearCompareResult,
  };
}

export function getVersionActionLabel(action: string): string {
  const labels: Record<string, string> = {
    save: "手动保存",
    optimize: "AI优化",
    revise: "AI审阅修订",
    chat_modify: "对话修改",
    initial: "初始版本",
    system: "系统自动",
  };
  return labels[action] || action;
}

export function getVersionActionColor(action: string): string {
  const colors: Record<string, string> = {
    save: "#3b82f6",
    optimize: "#22c55e",
    revise: "#f59e0b",
    chat_modify: "#8b5cf6",
    initial: "#999",
    system: "#666",
  };
  return colors[action] || "#999";
}
