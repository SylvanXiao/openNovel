"use client";

import { useState, useCallback } from "react";

export interface ChatMessage {
  id: string;
  type: "user" | "assistant" | "system";
  role?: string;
  content: string;
  timestamp: number;
  chapterId?: string;
  annotations?: ChatAnnotation[];
}

export interface ChatAnnotation {
  id: string;
  type: "suggestion" | "question" | "reference";
  start: number;
  end: number;
  content: string;
  resolved?: boolean;
}

interface UseChapterDialogOptions {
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
      const response = await fetch(`/api/projects/${projectId}/chapter-chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          chapter_id: targetId,
          message: content,
        }),
      });

      const data = await response.json();

      const assistantMessage: ChatMessage = {
        id: `msg_${Date.now() + 1}`,
        type: "assistant",
        role: "笔墨",
        content: data.response || data.error || "处理失败",
        timestamp: Date.now(),
        chapterId: targetId,
        annotations: data.annotations || [],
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

export function useChapterVersions(options: UseChapterVersionsOptions) {
  const { projectId } = options;

  const [versions, setVersions] = useState<ChapterVersion[]>([]);
  const [logs, setLogs] = useState<ChapterLog[]>([]);
  const [loading, setLoading] = useState(false);

  const fetchVersions = useCallback(async (volume: number, chapter: number) => {
    setLoading(true);
    try {
      const response = await fetch(
        `/api/projects/${projectId}/chapters/${volume}/${chapter}/versions`
      );
      const data = await response.json();
      setVersions(data.versions || []);
    } catch (error) {
      console.error("Failed to fetch versions:", error);
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  const fetchVersionContent = useCallback(async (volume: number, chapter: number, versionId: string) => {
    try {
      const response = await fetch(
        `/api/projects/${projectId}/chapters/${volume}/${chapter}/versions/${versionId}`
      );
      const data = await response.json();
      return data.content;
    } catch (error) {
      console.error("Failed to fetch version content:", error);
      return null;
    }
  }, [projectId]);

  const fetchLogs = useCallback(async (volume?: number, chapter?: number) => {
    try {
      const url = volume && chapter
        ? `/api/projects/${projectId}/chapters/${volume}/${chapter}/logs`
        : `/api/projects/${projectId}/logs`;
      
      const response = await fetch(url);
      const data = await response.json();
      setLogs(data.logs || []);
    } catch (error) {
      console.error("Failed to fetch logs:", error);
    }
  }, [projectId]);

  const restoreVersion = useCallback(async (volume: number, chapter: number, versionId: string) => {
    try {
      const response = await fetch(
        `/api/projects/${projectId}/chapters/${volume}/${chapter}/versions/restore`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ version_id: versionId }),
        }
      );
      const data = await response.json();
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