"use client";

import { useState, useCallback, useEffect } from "react";
import { useAppStore } from "@/store";
import { api } from "@/lib/api";

export interface ChapterVersion {
  version_id: string;
  created_at: string;
  word_count: number;
  title: string;
}

export interface ChapterLog {
  timestamp: string;
  volume: number;
  chapter: number;
  action: string;
  original?: string;
  suggested?: string;
  user: string;
}

export interface ReviewData {
  score: number;
  issues: ReviewIssue[];
  summary: string;
}

export interface ReviewIssue {
  id: string;
  type: "error" | "warning" | "suggestion";
  category: string;
  location: string;
  original: string;
  suggested: string;
  reason: string;
}

export interface ChatMessage {
  id: string;
  type: "user" | "assistant" | "system";
  role?: string;
  content: string;
  timestamp: number;
  chapterId?: string;
}

export function useNewWorkspace(projectId: string) {
  const {
    chaptersList,
    loadChaptersList,
    currentProject,
    user,
  } = useAppStore();

  const [chapterMessages, setChapterMessages] = useState<ChatMessage[]>([]);
  const [teamMessages, setTeamMessages] = useState<ChatMessage[]>([]);
  const [loading, setLoading] = useState(false);

  const fetchChapters = useCallback(async () => {
    if (projectId) {
      await loadChaptersList(projectId);
    }
  }, [projectId, loadChaptersList]);

  useEffect(() => {
    fetchChapters();
  }, [fetchChapters]);

  const sendChapterChat = useCallback(async (chapterId: string, message: string) => {
    if (!projectId || !message.trim()) return "";

    const userMsg: ChatMessage = {
      id: `msg_${Date.now()}`,
      type: "user",
      content: message,
      timestamp: Date.now(),
      chapterId,
    };
    setChapterMessages((prev) => [...prev, userMsg]);

    setLoading(true);
    try {
      const token = localStorage.getItem("token");
      const response = await fetch(`/api/projects/${projectId}/chapter-chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({
          chapter_id: chapterId,
          message,
        }),
      });

      const data = await response.json();

      const assistantMsg: ChatMessage = {
        id: `msg_${Date.now() + 1}`,
        type: "assistant",
        role: "笔墨",
        content: data.response || data.error || "处理失败",
        timestamp: Date.now(),
        chapterId,
      };
      setChapterMessages((prev) => [...prev, assistantMsg]);

      return data.response || "";
    } catch (error) {
      const errorMsg: ChatMessage = {
        id: `msg_${Date.now() + 1}`,
        type: "system",
        content: "网络错误，请重试",
        timestamp: Date.now(),
        chapterId,
      };
      setChapterMessages((prev) => [...prev, errorMsg]);
      return "";
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  const startChapterReview = useCallback(async (volume: number, chapter: number): Promise<ReviewData | null> => {
    if (!projectId) return null;

    setLoading(true);
    try {
      const token = localStorage.getItem("token");
      const response = await fetch(`/api/projects/${projectId}/chapter-review`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({
          volume,
          chapter,
          review_type: "all",
        }),
      });

      const data = await response.json();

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

    const [volume, chapter] = chapterId.split("-").map(Number);

    try {
      const token = localStorage.getItem("token");
      const response = await fetch(`/api/projects/${projectId}/chapter-apply`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({
          chapter_id: chapterId,
          suggestion,
          original_text: original,
        }),
      });

      const data = await response.json();
      return data.success || false;
    } catch (error) {
      console.error("Apply suggestion error:", error);
      return false;
    }
  }, [projectId]);

  const sendTeamMessage = useCallback((content: string) => {
    const userMsg: ChatMessage = {
      id: `team_${Date.now()}`,
      type: "user",
      role: user?.username || "用户",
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
  }, [user]);

  const sendChat = useCallback((content: string, chapterId?: string) => {
    const userMsg: ChatMessage = {
      id: `msg_${Date.now()}`,
      type: "user",
      content,
      timestamp: Date.now(),
      chapterId,
    };
    setChapterMessages((prev) => [...prev, userMsg]);
  }, []);

  const clearChapterMessages = useCallback(() => {
    setChapterMessages([]);
  }, []);

  const clearTeamMessages = useCallback(() => {
    setTeamMessages([]);
  }, []);

  return {
    chapters: chaptersList,
    chapterMessages,
    teamMessages,
    loading,
    fetchChapters,
    sendChapterChat,
    startChapterReview,
    applySuggestion,
    sendTeamMessage,
    sendChat,
    clearChapterMessages,
    clearTeamMessages,
  };
}