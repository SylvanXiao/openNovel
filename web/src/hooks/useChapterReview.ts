"use client";

import { useState, useCallback } from "react";
import { api } from "@/lib/api";
import type { ReviewIssue, ReviewResult } from "@/types/workspace";

export type { ReviewIssue, ReviewResult };

interface UseChapterReviewOptions {
  projectId: string;
}

interface ChapterReviewState {
  currentReview: ReviewResult | null;
  loading: boolean;
  reviewType: string;
}

export function useChapterReview(options: UseChapterReviewOptions) {
  const { projectId } = options;

  const [state, setState] = useState<ChapterReviewState>({
    currentReview: null,
    loading: false,
    reviewType: "all",
  });

  const startReview = useCallback(async (volume: number, chapter: number, reviewType: string = "all") => {
    setState((prev) => ({ ...prev, loading: true, reviewType }));

    try {
      const data = await api.chapterReview(projectId, {
        volume,
        chapter,
        review_type: reviewType,
      });

      setState((prev) => ({
        ...prev,
        currentReview: data as ReviewResult,
        loading: false,
      }));

      return data as ReviewResult;
    } catch (error) {
      const errorResult: ReviewResult = {
        success: false,
        error: "网络错误，请重试",
      };

      setState((prev) => ({
        ...prev,
        currentReview: errorResult,
        loading: false,
      }));

      return errorResult;
    }
  }, [projectId]);

  const applyFix = useCallback(async (
    volume: number,
    chapter: number,
    action: "apply" | "ignore",
    issue: ReviewIssue
  ) => {
    setState((prev) => ({ ...prev, loading: true }));

    try {
      const data = await api.chapterFix(projectId, {
        volume,
        chapter,
        fixes: [{
          id: issue.id || "",
          action,
          original: issue.original,
          suggested: issue.suggested,
        }],
      });

      setState((prev) => ({ ...prev, loading: false }));
      return data;
    } catch (error) {
      setState((prev) => ({ ...prev, loading: false }));
      return { success: false, error: "网络错误" };
    }
  }, [projectId]);

  const applyAllFixes = useCallback(async (volume: number, chapter: number, issues: ReviewIssue[]) => {
    setState((prev) => ({ ...prev, loading: true }));

    const fixes = issues.map((issue, idx) => ({
      id: issue.id || `issue_${idx}`,
      action: "apply" as const,
      original: issue.original,
      suggested: issue.suggested,
    }));

    try {
      const data = await api.chapterFix(projectId, {
        volume,
        chapter,
        fixes,
      });

      setState((prev) => ({ ...prev, loading: false }));
      return data;
    } catch (error) {
      setState((prev) => ({ ...prev, loading: false }));
      return { success: false, error: "网络错误" };
    }
  }, [projectId]);

  const ignoreAllFixes = useCallback(async (volume: number, chapter: number, issues: ReviewIssue[]) => {
    setState((prev) => ({ ...prev, loading: true }));

    const fixes = issues.map((issue, idx) => ({
      id: issue.id || `issue_${idx}`,
      action: "ignore" as const,
    }));

    try {
      const data = await api.chapterFix(projectId, {
        volume,
        chapter,
        fixes,
      });

      setState((prev) => ({ ...prev, loading: false }));
      return data;
    } catch (error) {
      setState((prev) => ({ ...prev, loading: false }));
      return { success: false, error: "网络错误" };
    }
  }, [projectId]);

  const clearReview = useCallback(() => {
    setState((prev) => ({
      ...prev,
      currentReview: null,
    }));
  }, []);

  const setReviewType = useCallback((type: string) => {
    setState((prev) => ({ ...prev, reviewType: type }));
  }, []);

  return {
    currentReview: state.currentReview,
    loading: state.loading,
    reviewType: state.reviewType,
    startReview,
    applyFix,
    applyAllFixes,
    ignoreAllFixes,
    clearReview,
    setReviewType,
  };
}
