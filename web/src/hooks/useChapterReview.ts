"use client";

import { useState, useCallback } from "react";

export interface ReviewIssue {
  id?: string;
  type: "error" | "warning" | "suggestion";
  category: string;
  location: string;
  original: string;
  suggested: string;
  reason: string;
}

export interface ReviewResult {
  success: boolean;
  score?: number;
  issues?: ReviewIssue[];
  summary?: string;
  error?: string;
}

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
      const response = await fetch(`/api/projects/${projectId}/chapter-review`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          volume,
          chapter,
          review_type: reviewType,
        }),
      });
      
      const data = await response.json();
      
      setState((prev) => ({
        ...prev,
        currentReview: data,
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
      const response = await fetch(`/api/projects/${projectId}/chapter-fix`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          volume,
          chapter,
          fixes: [{
            id: issue.id || "",
            action,
            original: issue.original,
            suggested: issue.suggested,
          }],
        }),
      });
      
      const data = await response.json();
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
      const response = await fetch(`/api/projects/${projectId}/chapter-fix`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          volume,
          chapter,
          fixes,
        }),
      });
      
      const data = await response.json();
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
      const response = await fetch(`/api/projects/${projectId}/chapter-fix`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          volume,
          chapter,
          fixes,
        }),
      });
      
      const data = await response.json();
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