"use client";

import { useState, useCallback } from "react";
import { api } from "@/lib/api";
import type { ChapterLog } from "@/types/workspace";

export type { ChapterLog };

interface UseChapterLogsOptions {
  projectId: string;
}

export function useChapterLogs(options: UseChapterLogsOptions) {
  const { projectId } = options;

  const [chapterLogs, setChapterLogs] = useState<ChapterLog[]>([]);
  const [allLogs, setAllLogs] = useState<ChapterLog[]>([]);
  const [loading, setLoading] = useState(false);

  const fetchChapterLogs = useCallback(async (volume: number, chapter: number) => {
    if (!projectId) return;

    setLoading(true);
    try {
      const data = await api.listChapterLogs(projectId, volume, chapter);
      setChapterLogs((data.logs || []) as unknown as ChapterLog[]);
    } catch (error) {
      console.error("Failed to fetch chapter logs:", error);
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  const fetchAllLogs = useCallback(async () => {
    if (!projectId) return;

    setLoading(true);
    try {
      const data = await api.listProjectLogs(projectId);
      setAllLogs((data.logs || []) as unknown as ChapterLog[]);
    } catch (error) {
      console.error("Failed to fetch project logs:", error);
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  const clearLogs = useCallback(() => {
    setChapterLogs([]);
    setAllLogs([]);
  }, []);

  return {
    chapterLogs,
    allLogs,
    loading,
    fetchChapterLogs,
    fetchAllLogs,
    clearLogs,
  };
}
