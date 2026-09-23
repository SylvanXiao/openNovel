import { useState, useCallback, useEffect } from 'react';
import { api } from '@/lib/api';

export interface ChapterMetadata {
  volume: number;
  chapter: number;
  title: string;
  status: 'draft' | 'reviewing' | 'completed';
  word_count: number;
  current_version?: string;
  review_score?: number;
  ai_summary?: string;
  foreshadows?: {
    planted: Array<{ description: string; chapter: number }>;
    resolved: Array<{ description: string; chapter: number }>;
  };
  characters?: string[];
  last_modified?: string;
  created_at?: string;
}

export interface ChapterContent {
  volume: number;
  chapter: number;
  title: string;
  content: string;
  word_count: number;
}

export interface UseChapterContextOptions {
  projectId?: string;
}

function getAuthHeaders(json = false): Record<string, string> {
  const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null;
  return {
    ...(json ? { 'Content-Type': 'application/json' } : {}),
    ...(token ? { 'Authorization': `Bearer ${token}` } : {}),
  };
}

export function useChapterContext(options: UseChapterContextOptions = {}) {
  const { projectId } = options;

  const [currentChapter, setCurrentChapter] = useState<ChapterMetadata | null>(null);
  const [chapterContent, setChapterContent] = useState<string>('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // 加载章节元数据
  const loadChapterMetadata = useCallback(async (volume: number, chapter: number) => {
    if (!projectId) return;

    setIsLoading(true);
    setError(null);

    try {
      const data = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8010'}/projects/${projectId}/chapters/${volume}/${chapter}/metadata`, { headers: getAuthHeaders() });
      const result = await data.json();

      if (result) {
        setCurrentChapter(result);
      } else {
        setError('章节不存在');
      }
    } catch (err) {
      console.error('加载章节元数据失败:', err);
      setError('加载失败');
    } finally {
      setIsLoading(false);
    }
  }, [projectId]);

  // 加载章节内容
  const loadChapterContent = useCallback(async (volume: number, chapter: number) => {
    if (!projectId) return;

    setIsLoading(true);
    setError(null);

    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8010';
      const response = await fetch(`${apiUrl}/projects/${projectId}/chapters/${volume}/${chapter}`, { headers: getAuthHeaders() });

      if (response.ok) {
        const result = await response.json();
        setChapterContent(result.content || '');
        setCurrentChapter(prev => prev ? {
          ...prev,
          volume,
          chapter,
          title: result.title || prev.title,
          word_count: result.word_count || result.content?.length || 0,
        } : {
          volume,
          chapter,
          title: result.title || '无标题',
          status: 'draft',
          word_count: result.word_count || result.content?.length || 0,
        });
      } else {
        setError('章节不存在');
      }
    } catch (err) {
      console.error('加载章节内容失败:', err);
      setError('加载失败');
    } finally {
      setIsLoading(false);
    }
  }, [projectId]);

  // 保存章节内容
  const saveChapterContent = useCallback(async (volume: number, chapter: number, content: string) => {
    if (!projectId) return;

    setIsLoading(true);
    setError(null);

    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8010';
      const response = await fetch(`${apiUrl}/projects/${projectId}/chapters/${volume}/${chapter}/content`, {
        method: 'PUT',
        headers: getAuthHeaders(true),
        body: JSON.stringify({ content }),
      });

      if (response.ok) {
        const result = await response.json();
        setChapterContent(result.content || content);
        return true;
      } else {
        const err = await response.json();
        setError(err.detail || '保存失败');
        return false;
      }
    } catch (err) {
      console.error('保存章节失败:', err);
      setError('保存失败');
      return false;
    } finally {
      setIsLoading(false);
    }
  }, [projectId]);

  // 更新章节状态
  const updateChapterStatus = useCallback((status: 'draft' | 'reviewing' | 'completed') => {
    setCurrentChapter(prev => prev ? { ...prev, status } : null);
  }, []);

  // 清除当前章节
  const clearChapter = useCallback(() => {
    setCurrentChapter(null);
    setChapterContent('');
    setError(null);
  }, []);

  return {
    // State
    currentChapter,
    chapterContent,
    isLoading,
    error,

    // Actions
    loadChapterMetadata,
    loadChapterContent,
    saveChapterContent,
    updateChapterStatus,
    clearChapter,
    setChapterContent,
  };
}

// 章节状态标签
export const CHAPTER_STATUS_LABELS = {
  draft: { label: '草稿', color: '#999' },
  reviewing: { label: '审核中', color: '#f59e0b' },
  completed: { label: '已完成', color: '#22c55e' },
} as const;

// 获取评分颜色
export function getScoreColor(score: number): string {
  if (score >= 85) return '#22c55e'; // 绿色
  if (score >= 70) return '#f59e0b'; // 橙色
  return '#ef4444'; // 红色
}