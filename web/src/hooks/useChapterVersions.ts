import { useState, useCallback } from 'react';
import { api } from '@/lib/api';

export interface ChapterVersion {
  version: string;
  timestamp: string;
  creator_type: 'ai' | 'user' | 'system';
  creator: string;
  action: 'save' | 'optimize' | 'revise' | 'chat_modify' | 'initial';
  description: string;
  changes: {
    added: number;
    removed: number;
    net: number;
  };
}

export interface VersionDiff {
  type: 'replace' | 'add' | 'remove';
  line: number;
  old_content?: string;
  new_content?: string;
  reason?: string;
}

export interface VersionCompareResult {
  from_version: string;
  to_version: string;
  stats: {
    added: number;
    removed: number;
    from_words: number;
    to_words: number;
  };
  diff: VersionDiff[];
}

export interface UseChapterVersionsOptions {
  projectId?: string;
}

export function useChapterVersions(options: UseChapterVersionsOptions = {}) {
  const { projectId } = options;

  const [versions, setVersions] = useState<ChapterVersion[]>([]);
  const [currentVersion, setCurrentVersion] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [compareResult, setCompareResult] = useState<VersionCompareResult | null>(null);

  // 加载版本列表
  const loadVersions = useCallback(async (volume: number, chapter: number) => {
    if (!projectId) return;

    setIsLoading(true);
    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8010';
      const response = await fetch(
        `${apiUrl}/projects/${projectId}/chapters/${volume}/${chapter}/versions`
      );

      if (response.ok) {
        const result = await response.json();
        setVersions(result.versions || []);
        setCurrentVersion(result.current_version);
      }
    } catch (err) {
      console.error('加载版本历史失败:', err);
    } finally {
      setIsLoading(false);
    }
  }, [projectId]);

  // 创建新版本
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
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8010';
      const response = await fetch(
        `${apiUrl}/projects/${projectId}/chapters/${volume}/${chapter}/versions`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(options),
        }
      );

      if (response.ok) {
        const result = await response.json();
        // 刷新版本列表
        await loadVersions(volume, chapter);
        return result.version;
      }
      return null;
    } catch (err) {
      console.error('创建版本失败:', err);
      return null;
    } finally {
      setIsLoading(false);
    }
  }, [projectId, loadVersions]);

  // 获取指定版本内容
  const getVersionContent = useCallback(async (
    volume: number,
    chapter: number,
    version: string
  ): Promise<string | null> => {
    if (!projectId) return null;

    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8010';
      const response = await fetch(
        `${apiUrl}/projects/${projectId}/chapters/${volume}/${chapter}/versions/${version}`
      );

      if (response.ok) {
        const result = await response.json();
        return result.content;
      }
      return null;
    } catch (err) {
      console.error('获取版本内容失败:', err);
      return null;
    }
  }, [projectId]);

  // 对比两个版本
  const compareVersions = useCallback(async (
    volume: number,
    chapter: number,
    fromVersion: string,
    toVersion: string
  ) => {
    if (!projectId) return null;

    setIsLoading(true);
    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8010';
      const response = await fetch(
        `${apiUrl}/projects/${projectId}/chapters/${volume}/${chapter}/versions/compare?from=${fromVersion}&to=${toVersion}`
      );

      if (response.ok) {
        const result = await response.json();
        setCompareResult(result);
        return result;
      }
      return null;
    } catch (err) {
      console.error('版本对比失败:', err);
      return null;
    } finally {
      setIsLoading(false);
    }
  }, [projectId]);

  // 回滚到指定版本
  const rollbackToVersion = useCallback(async (
    volume: number,
    chapter: number,
    targetVersion: string,
    createBackup: boolean = true
  ): Promise<{ success: boolean; new_version?: string; message?: string }> => {
    if (!projectId) return { success: false, message: '项目ID不存在' };

    setIsLoading(true);
    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8010';
      const response = await fetch(
        `${apiUrl}/projects/${projectId}/chapters/${volume}/${chapter}/versions/rollback`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ target_version: targetVersion, create_backup: createBackup }),
        }
      );

      const result = await response.json();

      if (response.ok && result.success) {
        // 刷新版本列表
        await loadVersions(volume, chapter);
      }

      return result;
    } catch (err) {
      console.error('版本回滚失败:', err);
      return { success: false, message: '回滚失败' };
    } finally {
      setIsLoading(false);
    }
  }, [projectId, loadVersions]);

  // 清除对比结果
  const clearCompareResult = useCallback(() => {
    setCompareResult(null);
  }, []);

  return {
    // State
    versions,
    currentVersion,
    isLoading,
    compareResult,

    // Actions
    loadVersions,
    createVersion,
    getVersionContent,
    compareVersions,
    rollbackToVersion,
    clearCompareResult,
  };
}

// 获取版本创建方式标签
export function getVersionActionLabel(action: string): string {
  const labels: Record<string, string> = {
    save: '手动保存',
    optimize: 'AI优化',
    revise: 'AI审阅修订',
    chat_modify: '对话修改',
    initial: '初始版本',
    system: '系统自动',
  };
  return labels[action] || action;
}

// 获取版本创建方式颜色
export function getVersionActionColor(action: string): string {
  const colors: Record<string, string> = {
    save: '#3b82f6',      // 蓝色 - 手动
    optimize: '#22c55e',   // 绿色 - AI优化
    revise: '#f59e0b',    // 橙色 - AI审阅修订
    chat_modify: '#8b5cf6', // 紫色 - 对话修改
    initial: '#999',       // 灰色 - 初始版本
    system: '#666',       // 深灰 - 系统自动
  };
  return colors[action] || '#999';
}