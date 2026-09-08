"use client";

import { useState, useCallback } from "react";
import { api } from "@/lib/api";
import type { ChatMessage, ChatAnnotation, ChapterVersion, ChapterLog } from "@/types/workspace";

export type { ChatAnnotation, ChapterVersion, ChapterLog, ChatMessage };

export interface UseChapterDialogOptions {
  projectId: string;
  chapterId?: string;
  onApplySuggestion?: (chapterId: string, suggestion: string, original: string) => Promise<void>;
  onIgnoreAnnotation?: (annotationId: string) => void;
}

export function useChapterDialog(options: UseChapterDialogOptions) {
  const { projectId, chapterId, onApplySuggestion, onIgnoreAnnotation } = options;

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [loading, setLoading] = useState(false);
  const [currentChapterId, setCurrentChapterId] = useState(chapterId);
  const [annotationStates, setAnnotationStates] = useState<Record<string, boolean>>({});

  const sendMessage = useCallback(async (content: string, targetChapterId?: string) => {
    const targetId = targetChapterId || currentChapterId;
    if (!targetId) return;

    const userMessage: ChatMessage = {
      id: `msg_${Date.now()}`,
      type: "user",
      content,
      timestamp: Date.now(),
      chapterId: targetId,
    };

    setMessages((prev) => [...prev, userMessage]);
    setLoading(true);

    try {
      const data = await api.chapterChat(projectId, {
        chapter_id: targetId,
        message: content,
      });

      const assistantMessage: ChatMessage = {
        id: `msg_${Date.now() + 1}`,
        type: "assistant",
        role: "笔墨",
        content: data.response || data.error || "处理失败",
        timestamp: Date.now(),
        chapterId: targetId,
        annotations: data.annotations as ChatAnnotation[] | undefined,
      };

      setMessages((prev) => [...prev, assistantMessage]);
    } catch (error) {
      const errorMessage: ChatMessage = {
        id: `msg_${Date.now() + 1}`,
        type: "system",
        content: "网络错误，请重试",
        timestamp: Date.now(),
        chapterId: targetId,
      };
      setMessages((prev) => [...prev, errorMessage]);
    } finally {
      setLoading(false);
    }
  }, [projectId, currentChapterId]);

  const applyAnnotation = useCallback(async (messageId: string, annotationId: string) => {
    const message = messages.find((m) => m.id === messageId);
    const annotation = message?.annotations?.find((a) => a.id === annotationId);

    if (!message || !annotation || !currentChapterId) return;

    setAnnotationStates((prev) => ({ ...prev, [annotationId]: true }));

    try {
      await onApplySuggestion?.(currentChapterId, annotation.content, "");

      setMessages((prev) =>
        prev.map((m) => {
          if (m.id === messageId) {
            return {
              ...m,
              annotations: m.annotations?.map((a) =>
                a.id === annotationId ? { ...a, resolved: true } : a
              ),
            };
          }
          return m;
        })
      );
    } catch (error) {
      setAnnotationStates((prev) => ({ ...prev, [annotationId]: false }));
    }
  }, [messages, currentChapterId, onApplySuggestion]);

  const ignoreAnnotation = useCallback((messageId: string, annotationId: string) => {
    onIgnoreAnnotation?.(annotationId);

    setMessages((prev) =>
      prev.map((m) => {
        if (m.id === messageId) {
          return {
            ...m,
            annotations: m.annotations?.map((a) =>
              a.id === annotationId ? { ...a, resolved: true } : a
            ),
          };
        }
        return m;
      })
    );
  }, [onIgnoreAnnotation]);

  const clearMessages = useCallback(() => {
    setMessages([]);
  }, []);

  const switchChapter = useCallback((newChapterId: string) => {
    setCurrentChapterId(newChapterId);
    setMessages([]);
  }, []);

  return {
    messages,
    loading,
    currentChapterId,
    sendMessage,
    applyAnnotation,
    ignoreAnnotation,
    clearMessages,
    switchChapter,
  };
}

interface UseChapterVersionsOptions {
  projectId: string;
}

export function useChapterVersions(options: UseChapterVersionsOptions) {
  const { projectId } = options;

  const [versions, setVersions] = useState<ChapterVersion[]>([]);
  const [logs, setLogs] = useState<ChapterLog[]>([]);
  const [loading, setLoading] = useState(false);

  const fetchVersions = useCallback(async (volume: number, chapter: number) => {
    setLoading(true);
    try {
      const data = await api.listVersions(projectId, volume, chapter);
      setVersions((data.versions || []) as unknown as ChapterVersion[]);
    } catch (error) {
      console.error("Failed to fetch versions:", error);
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  const fetchVersionContent = useCallback(async (volume: number, chapter: number, versionId: string) => {
    try {
      const data = await api.getVersionContent(projectId, volume, chapter, versionId);
      return data.content || null;
    } catch (error) {
      console.error("Failed to fetch version content:", error);
      return null;
    }
  }, [projectId]);

  const fetchLogs = useCallback(async (volume?: number, chapter?: number) => {
    try {
      const data = volume && chapter
        ? await api.listChapterLogs(projectId, volume, chapter)
        : await api.listProjectLogs(projectId);

      setLogs((data.logs || []) as unknown as ChapterLog[]);
    } catch (error) {
      console.error("Failed to fetch logs:", error);
    }
  }, [projectId]);

  const restoreVersion = useCallback(async (volume: number, chapter: number, versionId: string) => {
    try {
      const data = await api.restoreVersion(projectId, volume, chapter, versionId);
      return data.success;
    } catch (error) {
      console.error("Failed to restore version:", error);
      return false;
    }
  }, [projectId]);

  return {
    versions,
    logs,
    loading,
    fetchVersions,
    fetchVersionContent,
    fetchLogs,
    restoreVersion,
  };
}
