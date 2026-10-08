"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  MessageSquare, ListTodo, Rocket, BookOpen, Clock,
  TrendingUp, CheckCircle2, AlertTriangle, Sparkles, ArrowRight, Play
} from "lucide-react";
import { api } from "@/lib/api";
import type { WorkspaceChapter } from "@/types/workspace";

interface Props {
  projectId: string;
  projectName: string;
  chapters: WorkspaceChapter[];
  onContinue: (chapter?: WorkspaceChapter) => void;
}

interface TaskItem {
  task_id?: string;
  id?: string;
  title?: string;
  phase?: string;
  status?: string;
  progress?: number;
  assignee?: string;
}

export function WorkspaceDashboard({ projectId, projectName, chapters, onContinue }: Props) {
  const [progress, setProgress] = useState<{ words: number; chapters: number; percentage: number } | null>(null);
  const [phase, setPhase] = useState<string>("");
  const [completedPhases, setCompletedPhases] = useState<string[]>([]);
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [schedules, setSchedules] = useState<any[]>([]);
  const [onboardOpen, setOnboardOpen] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!projectId) return;
    let cancelled = false;
    (async () => {
      try {
        const [p, t, s] = await Promise.all([
          api.getProjectProgress(projectId).catch(() => null),
          api.listTasks(projectId).catch(() => []),
          api.listSchedules(projectId).catch(() => []),
        ]);
        if (cancelled) return;
        if (p) {
          setProgress(p.project_progress);
          setPhase(p.workflow_progress?.phase || "");
          setCompletedPhases(p.workflow_progress?.completed_phases || []);
        }
        setTasks(Array.isArray(t) ? t : []);
        setSchedules(Array.isArray(s) ? s : []);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    // 首次进入引导（可跳过）
    try {
      const closed = localStorage.getItem("opennovel_onboard_closed");
      if (closed !== "1") setOnboardOpen(true);
    } catch { /* ignore */ }
    return () => { cancelled = true; };
  }, [projectId]);

  const closeOnboard = () => {
    setOnboardOpen(false);
    try { localStorage.setItem("opennovel_onboard_closed", "1"); } catch { /* ignore */ }
  };

  const stats = useMemo(() => {
    const running = tasks.filter((t) => ["running", "进行中", "pending", "in_progress"].includes((t.status || "").toLowerCase())).length;
    const done = tasks.filter((t) => ["done", "completed", "已完成"].includes((t.status || "").toLowerCase())).length;
    const blocked = tasks.filter((t) => ["blocked", "阻塞"].includes((t.status || "").toLowerCase())).length;
    const schedRunning = schedules.filter((s) => s.status === "running" || s.enabled).length;
    return { running, done, blocked, schedRunning, schedTotal: schedules.length };
  }, [tasks, schedules]);

  const totalWords = progress?.words ?? chapters.reduce((a, c) => a + (c.word_count || 0), 0);
  const totalChapters = progress?.chapters ?? chapters.length;
  const percent = progress?.percentage ?? (totalChapters ? Math.min(100, Math.round((totalWords / 500000) * 100)) : 0);

  // 最近编辑章节（继续创作）
  const lastChapter = useMemo(() => {
    try {
      const saved = localStorage.getItem("opennovel_selected_chapter");
      if (saved && chapters.length) {
        const idx = Number(saved);
        if (!Number.isNaN(idx) && chapters[idx]) return chapters[idx];
      }
    } catch { /* ignore */ }
    return chapters[chapters.length - 1];
  }, [chapters]);

  // 创作流程 8 阶段
  const FLOW_STEPS = ["设定", "世界观", "大纲", "人物", "章节", "审校", "连载发布", "复盘"];
  const flowStep = useMemo(() => {
    const idx = FLOW_STEPS.findIndex((s) => s === phase);
    return idx >= 0 ? idx : Math.min(4, completedPhases.length);
  }, [phase, completedPhases]);

  const inProgressTasks = tasks.slice(0, 5);

  return (
    <div className="flex-1 overflow-y-auto" style={{ background: "var(--background)" }}>
      <div className="max-w-5xl mx-auto p-5 space-y-4">
        {/* 项目头 */}
        <div>
          <h1 className="text-xl font-semibold serif" style={{ color: "var(--foreground)" }}>{projectName}</h1>
          <p className="text-sm" style={{ color: "var(--muted-foreground)" }}>
            {totalChapters} 章 · 累计 {totalWords.toLocaleString()} 字 · 进度 {percent}%
          </p>
        </div>

        {/* onboarding 引导条 */}
        {onboardOpen && (
          <div className="flex items-center gap-3 px-4 py-3 rounded-lg border"
            style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}>
            <div className="flex-1 min-w-0">
              <b className="text-sm" style={{ color: "var(--foreground)" }}>欢迎来到 OpenNovel · 3 步开始创作</b>
              <span className="block text-xs mt-0.5" style={{ color: "var(--muted-foreground)" }}>
                ① 创建 / 选择项目 → ② 指派伙伴（默认创作团队）→ ③ 发起第一个任务；已有数据可从「设置 · 通用 → 导入数据」迁移。
              </span>
            </div>
            <button onClick={() => onContinue()} className="px-3 py-1.5 text-sm rounded-lg text-white hover:opacity-90"
              style={{ backgroundColor: "var(--primary)" }}>开始创作</button>
            <button onClick={closeOnboard} className="px-3 py-1.5 text-sm rounded-lg border hover:bg-[var(--muted)]"
              style={{ borderColor: "var(--border)", color: "var(--foreground)" }}>跳过</button>
          </div>
        )}

        {/* 快捷操作条 */}
        <div className="flex items-center gap-2 flex-wrap px-4 py-3 rounded-lg border"
          style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}>
          <span className="text-xs font-medium" style={{ color: "var(--muted-foreground)" }}>快捷操作</span>
          <Link href={`/dialogs?project=${projectId}`} className="px-3 py-1.5 text-sm rounded-lg text-white hover:opacity-90 inline-flex items-center gap-1"
            style={{ backgroundColor: "var(--primary)" }}><MessageSquare size={14} /> 新对话</Link>
          <Link href={`/tasks?project=${projectId}`} className="px-3 py-1.5 text-sm rounded-lg border hover:bg-[var(--muted)] inline-flex items-center gap-1"
            style={{ borderColor: "var(--border)", color: "var(--foreground)" }}><ListTodo size={14} /> 新任务</Link>
          <Link href={`/market?project=${projectId}`} className="px-3 py-1.5 text-sm rounded-lg border hover:bg-[var(--muted)] inline-flex items-center gap-1"
            style={{ borderColor: "var(--border)", color: "var(--foreground)" }}><Rocket size={14} /> 发布</Link>
          <Link href={`/market`} className="px-3 py-1.5 text-sm rounded-lg border hover:bg-[var(--muted)] inline-flex items-center gap-1"
            style={{ borderColor: "var(--border)", color: "var(--foreground)" }}><BookOpen size={14} /> 小说市场</Link>
          <Link href={`/schedules?project=${projectId}`} className="px-3 py-1.5 text-sm rounded-lg border hover:bg-[var(--muted)] inline-flex items-center gap-1"
            style={{ borderColor: "var(--border)", color: "var(--foreground)" }}><Clock size={14} /> 定时任务</Link>
          <span className="ml-auto text-xs" style={{ color: "var(--muted-foreground)" }}>工作台 = 项目速览 + 高频入口；完整功能在各 Tab</span>
        </div>

        {/* KPI 卡 */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="rounded-lg border p-4" style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}>
            <div className="text-xs flex items-center gap-1" style={{ color: "var(--muted-foreground)" }}>
              <TrendingUp size={13} /> 全书进度
            </div>
            <div className="mt-1 text-2xl font-semibold" style={{ color: "var(--foreground)" }}>
              {percent}<em className="text-sm not-italic font-normal" style={{ color: "var(--muted-foreground)" }}>%</em>
            </div>
            <div className="mt-2 h-1.5 rounded-full bg-[var(--muted)] overflow-hidden">
              <i className="block h-full rounded-full" style={{ width: `${Math.min(100, percent)}%`, backgroundColor: "var(--primary)" }} />
            </div>
            <div className="mt-2 text-xs flex justify-between" style={{ color: "var(--muted-foreground)" }}>
              <span>累计 {totalWords.toLocaleString()} 字</span><span>{totalChapters} 章</span>
            </div>
          </div>

          <div className="rounded-lg border p-4" style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}>
            <div className="text-xs flex items-center gap-1" style={{ color: "var(--muted-foreground)" }}>
              <ListTodo size={13} /> 进行中任务
            </div>
            <div className="mt-1 text-2xl font-semibold" style={{ color: "var(--foreground)" }}>
              {stats.running}<em className="text-sm not-italic font-normal" style={{ color: "var(--muted-foreground)" }}> 个</em>
            </div>
            <div className="mt-2 text-xs flex items-center gap-3" style={{ color: "var(--muted-foreground)" }}>
              <span className="flex items-center gap-1"><CheckCircle2 size={12} className="text-green-500" /> 已完成 {stats.done}</span>
              <span className="flex items-center gap-1"><AlertTriangle size={12} className="text-amber-500" /> 阻塞 {stats.blocked}</span>
            </div>
            <div className="mt-2 text-xs" style={{ color: "var(--muted-foreground)" }}>共 {tasks.length} 个任务</div>
          </div>

          <div className="rounded-lg border p-4" style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}>
            <div className="text-xs flex items-center gap-1" style={{ color: "var(--muted-foreground)" }}>
              <Clock size={13} /> 定时任务
            </div>
            <div className="mt-1 text-2xl font-semibold" style={{ color: "var(--foreground)" }}>
              {stats.schedRunning}<em className="text-sm not-italic font-normal" style={{ color: "var(--muted-foreground)" }}> 个运行中</em>
            </div>
            <div className="mt-2 text-xs" style={{ color: "var(--muted-foreground)" }}>共 {stats.schedTotal} 个任务计划</div>
            <div className="mt-2 text-xs" style={{ color: "var(--muted-foreground)" }}>
              {schedules.find((s) => s.enabled || s.status === "running")?.next_run
                ? <>下次执行 {String(schedules.find((s) => s.enabled || s.status === "running")?.next_run).replace("T", " ").slice(5, 16)}</>
                : "暂无运行中任务"}
            </div>
          </div>

          <div className="rounded-lg border p-4" style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}>
            <div className="text-xs flex items-center gap-1" style={{ color: "var(--muted-foreground)" }}>
              <Sparkles size={13} /> 创作阶段
            </div>
            <div className="mt-1 text-2xl font-semibold" style={{ color: "var(--foreground)" }}>
              {phase || "—"}
            </div>
            <div className="mt-2 text-xs" style={{ color: "var(--muted-foreground)" }}>
              已完成阶段 {completedPhases.length} / 8
            </div>
            <div className="mt-2 text-xs" style={{ color: "var(--muted-foreground)" }}>
              设定 · 世界观 · 大纲 · 人物 前置完成
            </div>
          </div>
        </div>

        {/* 继续创作 */}
        <div className="rounded-lg border" style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}>
          <div className="flex items-center px-4 py-3 border-b" style={{ borderColor: "var(--border)" }}>
            <h2 className="text-sm font-semibold serif" style={{ color: "var(--foreground)" }}>继续创作</h2>
            <span className="ml-2 px-1.5 py-0.5 text-[11px] rounded" style={{ backgroundColor: "color-mix(in srgb, var(--primary) 12%, transparent)", color: "var(--primary)" }}>
              {lastChapter ? `第 ${lastChapter.volume} 卷 · 第 ${lastChapter.chapter} 章` : "未开始"}
            </span>
            {lastChapter && <span className="ml-auto text-xs" style={{ color: "var(--muted-foreground)" }}>记忆上次编辑 · {lastChapter.title}</span>}
          </div>
          <div className="p-4">
            {lastChapter ? (
              <>
                <p className="text-sm" style={{ color: "var(--foreground)" }}>
                  <b>上次写到：</b>{lastChapter.title}（{lastChapter.word_count?.toLocaleString() || 0} 字）
                </p>
                <div className="mt-3 flex gap-2 flex-wrap">
                  <button onClick={() => onContinue(lastChapter)} className="px-3 py-1.5 text-sm rounded-lg text-white hover:opacity-90 inline-flex items-center gap-1"
                    style={{ backgroundColor: "var(--primary)" }}><Play size={14} /> 继续创作</button>
                  <Link href={`/tasks?project=${projectId}`} className="px-3 py-1.5 text-sm rounded-lg border hover:bg-[var(--muted)] inline-flex items-center gap-1"
                    style={{ borderColor: "var(--border)", color: "var(--foreground)" }}>审校本章</Link>
                </div>
              </>
            ) : (
              <p className="text-sm" style={{ color: "var(--muted-foreground)" }}>还没有章节，去「小说内容」发起第一个任务开始创作。</p>
            )}
          </div>
        </div>

        {/* 创作流程 8 阶段 */}
        <div className="rounded-lg border" style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}>
          <div className="flex items-center px-4 py-3 border-b" style={{ borderColor: "var(--border)" }}>
            <h2 className="text-sm font-semibold serif" style={{ color: "var(--foreground)" }}>创作流程</h2>
            <span className="ml-2 text-xs" style={{ color: "var(--muted-foreground)" }}>点击阶段筛选任务</span>
            <span className="ml-auto text-xs" style={{ color: "var(--muted-foreground)" }}>
              {phase ? `${phase} 阶段` : "章节阶段"} · 进度 {Math.round((flowStep / 8) * 100)}%
            </span>
          </div>
          <div className="flex items-center gap-1 px-4 py-4 overflow-x-auto">
            {FLOW_STEPS.map((s, i) => {
              const done = completedPhases.includes(s) || i < flowStep;
              const cur = !done && i === flowStep;
              return (
                <div key={s} className="flex items-center gap-1 shrink-0">
                  <div className={`flex flex-col items-center gap-1 px-2 py-1 rounded-lg ${cur ? "border" : ""}`}
                    style={cur ? { borderColor: "var(--primary)", backgroundColor: "color-mix(in srgb, var(--primary) 8%, transparent)" } : undefined}>
                    <span className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-medium ${
                      done ? "text-white" : cur ? "text-[var(--primary)]" : ""}`}
                      style={done ? { backgroundColor: "var(--primary)" } : cur ? { border: "1px solid var(--primary)" } : { backgroundColor: "var(--muted)", color: "var(--muted-foreground)" }}>
                      {done ? <CheckCircle2 size={14} /> : i + 1}
                    </span>
                    <span className="text-[11px]" style={{ color: done || cur ? "var(--foreground)" : "var(--muted-foreground)" }}>{s}</span>
                  </div>
                  {i < FLOW_STEPS.length - 1 && (
                    <span className="text-[var(--border)]"><ArrowRight size={14} /></span>
                  )}
                </div>
              );
            })}
          </div>
        </div>

        {/* 进行中任务表 */}
        <div className="rounded-lg border" style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}>
          <div className="flex items-center px-4 py-3 border-b" style={{ borderColor: "var(--border)" }}>
            <h2 className="text-sm font-semibold" style={{ color: "var(--foreground)" }}>进行中任务</h2>
            <Link href={`/tasks?project=${projectId}`} className="ml-auto text-xs hover:underline"
              style={{ color: "var(--primary)" }}>查看全部</Link>
          </div>
          {inProgressTasks.length ? (
            <div className="divide-y" style={{ borderColor: "var(--border)" }}>
              {inProgressTasks.map((t, idx) => (
                <div key={t.task_id || t.id || idx} className="flex items-center gap-3 px-4 py-3">
                  <span className="w-1.5 h-1.5 rounded-full shrink-0"
                    style={{ backgroundColor: ["running", "进行中"].includes((t.status || "").toLowerCase()) ? "var(--primary)" : "var(--muted-foreground)" }} />
                  <div className="flex-1 min-w-0">
                    <div className="text-sm truncate" style={{ color: "var(--foreground)" }}>{t.title || "未命名任务"}</div>
                    {t.phase && <div className="text-xs" style={{ color: "var(--muted-foreground)" }}>{t.phase}{t.assignee ? ` · ${t.assignee}` : ""}</div>}
                  </div>
                  <span className="text-xs px-1.5 py-0.5 rounded" style={{ backgroundColor: "var(--muted)", color: "var(--muted-foreground)" }}>
                    {t.status || "pending"}
                  </span>
                  {typeof t.progress === "number" && (
                    <div className="w-20 h-1.5 rounded-full bg-[var(--muted)] overflow-hidden">
                      <i className="block h-full rounded-full" style={{ width: `${Math.min(100, t.progress)}%`, backgroundColor: "var(--primary)" }} />
                    </div>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <div className="p-8 text-center text-sm" style={{ color: "var(--muted-foreground)" }}>
              {loading ? "加载中..." : "暂无任务，从快捷操作发起第一个任务。"}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
