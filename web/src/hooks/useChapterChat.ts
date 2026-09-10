"use client";

import { useState, useCallback } from "react";
import { api } from "@/lib/api";
import type { ChatMessage, ChatAnnotation, ReviewData } from "@/types/workspace";

interface UseChapterChatOptions {
  projectId: string;
  chapterId?: string;
}

export function useChapterChat(options: UseChapterChatOptions) {
  const { projectId } = options;

  const [chapterMessages, setChapterMessages] = useState<ChatMessage[]>([]);
  const [teamMessages, setTeamMessages] = useState<ChatMessage[]>([]);
  const [loading, setLoading] = useState(false);
  const [currentChapterId, setCurrentChapterId] = useState(options.chapterId);
  const [annotationStates, setAnnotationStates] = useState<Record<string, boolean>>({});

  const sendMessage = useCallback(async (content: string, targetChapterId?: string) => {
    const targetId = targetChapterId || currentChapterId;
    if (!projectId || !content.trim() || !targetId) return "";

    const userMsg: ChatMessage = {
      id: `msg_${Date.now()}`,
      type: "user",
      content,
      timestamp: Date.now(),
      chapterId: targetId,
    };
    setChapterMessages((prev) => [...prev, userMsg]);
    setLoading(true);

    // 先插入空的助手气泡，流式增量到达时逐字填充
    const assistantId = `msg_${Date.now() + 1}`;
    const assistantMsg: ChatMessage = {
      id: assistantId,
      type: "assistant",
      role: "笔墨",
      content: "",
      timestamp: Date.now(),
      chapterId: targetId,
    };
    setChapterMessages((prev) => [...prev, assistantMsg]);
    const patchAssistant = (patch: Partial<ChatMessage>) => {
      setChapterMessages((prev) =>
        prev.map((m) => (m.id === assistantId ? { ...m, ...patch } : m))
      );
    };

    try {
      // 优先走 SSE 流式接口
      const data = await api.chapterChatStream(
        projectId,
        { chapter_id: targetId, message: content },
        {
          onDelta: (_delta, full) => patchAssistant({ content: full }),
        }
      );
      patchAssistant({
        content: data.response || "（没有收到回复）",
        annotations: data.annotations as ChatAnnotation[] | undefined,
      });
      return data.response || "";
    } catch (streamError) {
      // 流式不可用时降级到非流式接口
      console.warn("流式对话失败，降级为非流式:", streamError);
      try {
        const data = await api.chapterChat(projectId, {
          chapter_id: targetId,
          message: content,
        });
        patchAssistant({
          content: data.response || data.error || "处理失败",
          annotations: data.annotations as ChatAnnotation[] | undefined,
        });
        return data.response || "";
      } catch (error) {
        patchAssistant({ content: "网络错误，请重试" });
        return "";
      }
    } finally {
      setLoading(false);
    }
  }, [projectId, currentChapterId]);

  const applyAnnotation = useCallback(async (messageId: string, annotationId: string) => {
    const message = chapterMessages.find((m) => m.id === messageId);
    const annotation = message?.annotations?.find((a) => a.id === annotationId);
    if (!message || !annotation || !currentChapterId) return;

    setAnnotationStates((prev) => ({ ...prev, [annotationId]: true }));

    try {
      await api.chapterApply(projectId, {
        chapter_id: currentChapterId,
        suggestion: annotation.content,
        original_text: "",
      });

      setChapterMessages((prev) =>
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
  }, [chapterMessages, currentChapterId, projectId]);

  const ignoreAnnotation = useCallback((messageId: string, annotationId: string) => {
    setChapterMessages((prev) =>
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
  }, []);

  const sendTeamMessage = useCallback((content: string) => {
    const userMsg: ChatMessage = {
      id: `team_${Date.now()}`,
      type: "user",
      role: "用户",
      content,
      timestamp: Date.now(),
    };
    setTeamMessages((prev) => [...prev, userMsg]);

    setTimeout(() => {
      const aiMsg: ChatMessage = {
        id: `team_${Date.now() + 1}`,
        type: "assistant",
        role: "AI助手",
        content: `收到您的消息：「${content}」\n\n作为团队助手，我可以帮您协调AI创作团队、查询项目状态、管理章节等。请问有什么可以帮您？`,
        timestamp: Date.now(),
      };
      setTeamMessages((prev) => [...prev, aiMsg]);
    }, 1000);
  }, []);

  const startReview = useCallback(async (volume: number, chapter: number): Promise<ReviewData | null> => {
    if (!projectId) return null;
    setLoading(true);

    try {
      const data = await api.chapterReview(projectId, {
        volume,
        chapter,
        review_type: "all",
      });

      if (data.success) {
        const reviewData: ReviewData = {
          score: data.score || 0,
          issues: (data.issues || []).map((issue: any, idx: number) => ({
            id: issue.id || `issue_${idx}`,
            type: issue.type || "suggestion",
            category: issue.category || "其他",
            location: issue.location || "",
            original: issue.original || "",
            suggested: issue.suggested || "",
            reason: issue.reason || "",
          })),
          summary: data.summary || "",
        };
        return reviewData;
      }
      return null;
    } catch (error) {
      console.error("Review error:", error);
      return null;
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  const applySuggestion = useCallback(async (
    chapterId: string,
    suggestion: string,
    original: string
  ): Promise<boolean> => {
    if (!projectId) return false;

    try {
      const data = await api.chapterApply(projectId, {
        chapter_id: chapterId,
        suggestion,
        original_text: original,
      });
      return data.success || false;
    } catch (error) {
      console.error("Apply suggestion error:", error);
      return false;
    }
  }, [projectId]);

  const switchChapter = useCallback((newChapterId: string) => {
    setCurrentChapterId(newChapterId);
    setChapterMessages([]);
  }, []);

  const clearChapterMessages = useCallback(() => {
    setChapterMessages([]);
  }, []);

  const clearTeamMessages = useCallback(() => {
    setTeamMessages([]);
  }, []);

  return {
    chapterMessages,
    teamMessages,
    loading,
    currentChapterId,
    sendMessage,
    applyAnnotation,
    ignoreAnnotation,
    sendTeamMessage,
    startReview,
    applySuggestion,
    switchChapter,
    clearChapterMessages,
    clearTeamMessages,
  };
}
