"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  ListTodo, Clock,
  TrendingUp, CheckCircle2, AlertTriangle, ClipboardCheck, Sparkles, ArrowRight, Play, Users, Heart, BookOpen, UserCircle
} from "lucide-react";
import { api } from "@/lib/api";
import type { WorkspaceChapter } from "@/types/workspace";
import { TruthSuggestionPanel } from "@/components/workspace/TruthSuggestionPanel";

function fmtSaved(ts: number | string): string {
  const ms = typeof ts === "number" ? (ts > 1e12 ? ts : ts * 1000) : new Date(ts).getTime();
  if (Number.isNaN(ms)) return "";
  const d = new Date(ms);
  const p = (n: number) => String(n).padStart(2, "0");
  return `${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
}

interface Props {
  projectId: string;
  projectName: string;
  chapters: WorkspaceChapter[];
  onContinue: (chapter?: WorkspaceChapter) => void;
  targetWords?: number;
  onOpenMediaStudio?: () => void;
  /** 点击创作流程阶段 → 发起该阶段创作任务（父组件打开新建任务弹窗并预填阶段） */
  onStartPhase?: (phase: string) => void;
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

const AVATAR_COLORS = ['#C4633F', '#2E6B63', '#5B4BD1', '#B77A16', '#7C7262', '#B4485E', '#176C6B', '#8B5CF6', '#0E7490', '#B45309'];

export function WorkspaceDashboard({ projectId, projectName, chapters, onContinue, targetWords = 0, onOpenMediaStudio, onStartPhase }: Props) {
  const [progress, setProgress] = useState<{ words: number; chapters: number; percentage: number } | null>(null);
  const [phase, setPhase] = useState<string>("");
  const [completedPhases, setCompletedPhases] = useState<string[]>([]);
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [schedules, setSchedules] = useState<any[]>([]);
  const [partners, setPartners] = useState<Record<string, { role: string; model: string; tier: string }>>({});
  const [weekStats, setWeekStats] = useState<{ week: number; prev: number; days: number }>({ week: 0, prev: 0, days: 7 });
  const [modelStats, setModelStats] = useState<{ available: number; keyOk: number; mapping: number }>({ available: 0, keyOk: 0, mapping: 0 });
  const [onboardOpen, setOnboardOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [taskSeg, setTaskSeg] = useState("全部");
  const [healthData, setHealthData] = useState<any>(null);
  // 灵感要带 id：删除得真的打到后端 DELETE，否则刷新后"删掉"的灵感会复活
  const [ideas, setIdeas] = useState<{ id: any; content: string }[]>([]);
  const [newIdea, setNewIdea] = useState("");
  // 灵感箱失败必须让作者看见：原先只 console.error，输入框不清空也不提示，
  // 作者会以为"记下了"，实际一个字都没存（后端 404 时尤其如此）。
  const [ideaError, setIdeaError] = useState("");
  const [ideasBroken, setIdeasBroken] = useState(false);

  useEffect(() => {
    if (!projectId) return;
    let cancelled = false;
    (async () => {
      try {
        const [p, t, s, tm, ch, mc, hd, ideasRes] = await Promise.all([
          api.getProjectProgress(projectId).catch(() => null),
          api.listTasks(projectId).catch(() => []),
          api.listSchedules(projectId).catch(() => []),
          api.listPartners().catch(() => ({})),
          api.listChapters(projectId).catch(() => null),
          api.getModelConfig().catch(() => null),
          // 灵感箱 / 健康看板都在 story_tools 路由下，真实路径是 /projects/{id}/...，
          // 原先前端多加了 /story-tools 前缀，打到 404 后又 catch 成 null，静默失败。
          api.request(`/projects/${projectId}/health-dashboard`).catch(() => null),
          api.request(`/projects/${projectId}/ideas`).catch(() => null),
        ]);
        if (cancelled) return;
        if (p) {
          setProgress(p.project_progress);
          setPhase(p.workflow_progress?.phase || "");
          setCompletedPhases(p.workflow_progress?.completed_phases || []);
        }
        setTasks(Array.isArray(t) ? t : []);
        setSchedules(Array.isArray(s) ? s : []);
        setPartners((tm && typeof tm === 'object' ? tm : {}) as Record<string, { role: string; model: string; tier: string }>);
        setHealthData(hd);
        // N06 - 从后端加载灵感
        if (ideasRes && typeof ideasRes === 'object' && 'ideas' in ideasRes) {
          const ideasList = (ideasRes as any).ideas || [];
          setIdeas(ideasList.map((i: any) => ({ id: i.id, content: i.content })));
          setIdeasBroken(false);
        } else {
          // 拉取失败不要伪装成"0 条灵感"，否则作者会以为灵感箱是空的而不是坏了
          setIdeasBroken(true);
        }
        // 本周 / 上周产出（按章节 created_at 统计新增字数），自然周口径：本周一 00:00 起算
        if (ch?.chapters?.length) {
          const now = Date.now();
          const today = new Date(now);
          today.setHours(0, 0, 0, 0);
          const monday = new Date(today);
          monday.setDate(monday.getDate() - ((monday.getDay() + 6) % 7));
          const startTs = monday.getTime();
          const prevStartTs = startTs - 7 * 86400 * 1000;
          const elapsedDays = Math.min(7, Math.max(1, Math.floor((now - startTs) / 86400_000)) + 1);
          let week = 0, prev = 0;
          for (const c of ch.chapters) {
            const ts = typeof c.created_at === 'number' ? c.created_at * 1000 : new Date(c.created_at).getTime();
            if (Number.isNaN(ts)) continue;
            if (ts >= startTs && ts <= now) week += c.word_count || 0;
            else if (ts >= prevStartTs && ts < startTs) prev += c.word_count || 0;
          }
          setWeekStats({ week, prev, days: elapsedDays });
        }
        // 模型调度（可用模型 / Key 有效 / 角色映射）
        if (mc?.available_models?.length) {
          setModelStats({
            available: mc.available_models.length,
            keyOk: (mc.credentials || []).filter((c: any) => c.status === 'active').length,
            mapping: Object.keys(mc.role_mapping || {}).length,
          });
        }
        // 首次进入引导（可跳过）。已有章节或任务的老项目不再弹"3 步开始创作"：
        // 原先只看 localStorage，28 章的项目每次首次打开还会被当成新用户。
        try {
          const closed = localStorage.getItem("opennovel_onboard_closed");
          const hasWork = (ch?.chapters?.length || 0) > 0 || (Array.isArray(t) ? t.length : 0) > 0;
          if (!cancelled && closed !== "1" && !hasWork) setOnboardOpen(true);
        } catch { /* ignore */ }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => { cancelled = true; };
  }, [projectId]);

  const closeOnboard = () => {
    setOnboardOpen(false);
    try { localStorage.setItem("opennovel_onboard_closed", "1"); } catch { /* ignore */ }
  };

  // N06 - 灵感箱功能（调用后端API，存到项目文件）
  const addIdea = async () => {
    const text = newIdea.trim();
    if (!text) return;
    setIdeaError("");
    try {
      const res: any = await api.post(`/projects/${projectId}/ideas`, { content: text });
      const newId = res?.idea?.id ?? res?.id;
      setIdeas([{ id: newId, content: text }, ...ideas]);
      setNewIdea("");
      setIdeasBroken(false);
    } catch (e: any) {
      // 失败如实登记：内容留在输入框，条数不动，并说明"没存下来"
      setIdeaError(`这条灵感没有存下来：${e?.message || "请求失败"}。内容仍在输入框里，可重试。`);
    }
  };
  const deleteIdea = async (idx: number) => {
    const target = ideas[idx];
    if (!target) return;
    setIdeaError("");
    try {
      if (target.id !== undefined && target.id !== null) {
        await api.request(`/projects/${projectId}/ideas/${target.id}`, { method: 'DELETE' });
      }
      setIdeas(ideas.filter((_, i) => i !== idx));
    } catch (e: any) {
      // 删除失败如实登记，别把条目从列表里悄悄藏掉——刷新后它会回来，作者会更困惑
      setIdeaError(`这条灵感没有删掉：${e?.message || "请求失败"}`);
    }
  };

  const stats = useMemo(() => {
    // 后端任务状态用中文：待验收 / 阻塞 / 已完成。
    // 原实现只认 running/pending/in_progress，"待验收"整类被漏掉，9 条任务在摘要里看似不存在。
    const norm = (s?: string) => (s || "").trim().toLowerCase();
    const running = tasks.filter((t) => ["running", "进行中", "pending", "in_progress", "待验收", "review", "awaiting_review"].includes(norm(t.status))).length;
    const pendingReview = tasks.filter((t) => ["待验收", "review", "awaiting_review"].includes(norm(t.status))).length;
    const done = tasks.filter((t) => ["done", "completed", "已完成"].includes(norm(t.status))).length;
    const blocked = tasks.filter((t) => ["blocked", "阻塞"].includes(norm(t.status))).length;
    const schedRunning = schedules.filter((s) => s.status === "running" || s.enabled).length;
    return { running, pendingReview, done, blocked, schedRunning, schedTotal: schedules.length };
  }, [tasks, schedules]);

  // 今日触发次数（定时任务 last_run 落在今天的数量，对齐原型 KPI「今日触发」）
  const todayRuns = useMemo(() => {
    const today = new Date().toISOString().slice(0, 10);
    return schedules.filter((s) => {
      const lr = (s as any).last_run;
      return lr && String(lr).slice(0, 10) === today;
    }).length;
  }, [schedules]);

  const totalWords = progress?.words ?? chapters.reduce((a, c) => a + (c.word_count || 0), 0);
  const totalChapters = progress?.chapters ?? chapters.length;
  const percent = progress?.percentage ?? (totalChapters ? Math.min(100, Math.round((totalWords / 500000) * 100)) : 0);

  // N03 - 更新管理数据计算
  const updateStats = useMemo(() => {
    // 存稿数：已写完（word_count > 1000）的章节
    const drafts = chapters.filter((c) => (c.word_count || 0) > 1000);
    const draftCount = drafts.length;
    // 预计可断更天数（按日更 2 章算）
    const bufferDays = Math.floor(draftCount / 2);
    // 今日已写：今天修改过的章节的字数
    const today = new Date().toDateString();
    let todayWords = 0;
    for (const c of chapters) {
      const ts = typeof c.modified_at === 'number' ? c.modified_at * 1000 : new Date(c.modified_at || 0).getTime();
      if (Number.isNaN(ts)) continue;
      if (new Date(ts).toDateString() === today) {
        todayWords += c.word_count || 0;
      }
    }
    // 今日目标（默认 4000 字）
    const dailyGoal = 4000;
    const todayRemaining = Math.max(0, dailyGoal - todayWords);
    // 本周目标（默认 28000 字）
    const weekGoal = 28000;
    const weekProgress = Math.min(100, Math.round(((weekStats.week || 0) / weekGoal) * 100));
    return { draftCount, bufferDays, todayWords, dailyGoal, todayRemaining, weekGoal, weekProgress };
  }, [chapters, weekStats]);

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

  // 与上方统计卡（running/pending/待验收/review 都算进行中）保持同一口径：
  // 之前这里只认 running/pending，导致卡片写「3 个」而列表写「暂无任务」。
  const inProgressTasks = tasks.filter((t) =>
    ["running", "进行中", "pending", "in_progress", "待验收", "review", "awaiting_review", "阻塞", "blocked"]
      .includes((t.status || "").toLowerCase())
  );
  const filteredTasks = taskSeg === "全部"
    ? inProgressTasks
    : inProgressTasks.filter((t) => (t.phase || "") === taskSeg);

  return (
    <div className="flex-1 overflow-y-auto" style={{ background: "var(--background)" }}>
      <div className="max-w-[1720px] mx-auto px-6 py-5 space-y-4">
        {/* onboarding 引导条（项目头/章节信息已由顶部标题栏 + 概览栏承载） */}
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

        {/* N03 - 更新管理横幅 */}
        <div className="rounded-lg border p-4 mb-3" style={{ borderColor: "var(--border)", backgroundColor: "color-mix(in srgb, var(--primary) 5%, var(--card))" }}>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Clock size={16} style={{ color: "var(--primary)" }} />
              <h3 className="text-sm font-semibold" style={{ color: "var(--foreground)" }}>更新管理</h3>
            </div>
            <span className="text-xs" style={{ color: "var(--muted-foreground)" }}>日更 2 章 · 4000 字</span>
          </div>
          <div className="mt-3 grid grid-cols-2 sm:grid-cols-4 gap-4">
            <div>
              <div className="text-xs" style={{ color: "var(--muted-foreground)" }}>今日已写</div>
              <div className="text-xl font-bold mt-0.5" style={{ color: "var(--foreground)", fontFamily: "var(--font-serif)", fontVariantNumeric: "tabular-nums" }}>
                {updateStats.todayWords.toLocaleString()}
                <span className="text-xs font-normal ml-1" style={{ color: "var(--muted-foreground)" }}>字</span>
              </div>
              <div className="mt-1 h-1.5 rounded-full bg-[var(--muted)] overflow-hidden">
                <i className="block h-full rounded-full" style={{ width: `${Math.min(100, Math.round((updateStats.todayWords / updateStats.dailyGoal) * 100))}%`, backgroundColor: "var(--primary)" }} />
              </div>
              <div className="mt-1 text-[11px]" style={{ color: "var(--muted-foreground)" }}>
                {/* 这一格是「今日」进度，紧挨着却是「本周完成率 100%」，只写「还差 X 字」会被读成周目标没完成 */}
                {updateStats.todayRemaining > 0 ? `今日还差 ${updateStats.todayRemaining.toLocaleString()} 字` : "✅ 今日目标完成"}
              </div>
            </div>
            <div>
              <div className="text-xs" style={{ color: "var(--muted-foreground)" }}>存稿数</div>
              <div className="text-xl font-bold mt-0.5" style={{ color: "var(--foreground)", fontFamily: "var(--font-serif)", fontVariantNumeric: "tabular-nums" }}>
                {updateStats.draftCount}
                <span className="text-xs font-normal ml-1" style={{ color: "var(--muted-foreground)" }}>章</span>
              </div>
              <div className="mt-1 text-[11px]" style={{ color: "var(--muted-foreground)" }}>
                {updateStats.bufferDays > 0 ? `可断更 ${updateStats.bufferDays} 天` : "⚠️ 存稿不足"}
              </div>
            </div>
            <div>
              <div className="text-xs" style={{ color: "var(--muted-foreground)" }}>本周完成率</div>
              <div className="text-xl font-bold mt-0.5" style={{ color: "var(--foreground)", fontFamily: "var(--font-serif)", fontVariantNumeric: "tabular-nums" }}>
                {updateStats.weekProgress}
                <span className="text-xs font-normal ml-1" style={{ color: "var(--muted-foreground)" }}>%</span>
              </div>
              <div className="mt-1 h-1.5 rounded-full bg-[var(--muted)] overflow-hidden">
                <i className="block h-full rounded-full" style={{ width: `${updateStats.weekProgress}%`, backgroundColor: updateStats.weekProgress >= 80 ? "#22c55e" : updateStats.weekProgress >= 50 ? "#eab308" : "#ef4444" }} />
              </div>
              <div className="mt-1 text-[11px]" style={{ color: "var(--muted-foreground)" }}>
                目标 {updateStats.weekGoal.toLocaleString()} 字
              </div>
            </div>
            <div className="flex items-end">
              <button onClick={() => onContinue()} className="w-full px-3 py-2 text-sm rounded-lg text-white hover:opacity-90"
                style={{ backgroundColor: "var(--primary)" }}>
                继续写作
              </button>
            </div>
          </div>
        </div>

        {/* N02 - 全书健康度仪表盘 */}
        {healthData && (
          <div className="rounded-lg border p-4 mb-3" style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}>
            <div className="flex items-center gap-2 mb-3">
              <Heart size={16} style={{ color: "var(--primary)" }} />
              <h3 className="text-sm font-semibold" style={{ color: "var(--foreground)" }}>全书健康度</h3>
              <span className="ml-auto text-xs px-2 py-0.5 rounded" style={{ 
                backgroundColor: healthData.overview.health_score >= 80 ? "#22c55e20" : healthData.overview.health_score >= 60 ? "#eab30820" : "#ef444420",
                color: healthData.overview.health_score >= 80 ? "#22c55e" : healthData.overview.health_score >= 60 ? "#eab308" : "#ef4444"
              }}>
                {healthData.overview.health_score} 分 · {healthData.overview.level}
              </span>
            </div>
            {Array.isArray(healthData.overview.health_deductions) && healthData.overview.health_deductions.length > 0 && (
              <div className="mb-3 text-[11px] leading-relaxed" style={{ color: "var(--muted-foreground)" }}>
                <p className="mb-1">扣分明细（满分 100）：</p>
                {healthData.overview.health_deductions.map((d: string, i: number) => (
                  <p key={i}>· {d}</p>
                ))}
              </div>
            )}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              {/* 总览 */}
              <div className="p-3 rounded-lg" style={{ backgroundColor: "var(--muted)" }}>
                <div className="flex items-center gap-1 text-xs mb-2" style={{ color: "var(--muted-foreground)" }}>
                  <BookOpen size={12} /> 总览
                </div>
                <div className="text-sm" style={{ color: "var(--foreground)" }}>
                  <div>总章节：<b>{healthData.overview.total_chapters}</b> 章</div>
                  <div className="mt-1">总字数：<b>{healthData.overview.total_words.toLocaleString()}</b> 字</div>
                </div>
              </div>
              {/* 伏笔健康度 */}
              <div className="p-3 rounded-lg" style={{ backgroundColor: "var(--muted)" }}>
                <div className="flex items-center gap-1 text-xs mb-2" style={{ color: "var(--muted-foreground)" }}>
                  <Sparkles size={12} /> 伏笔健康度
                </div>
                <div className="text-sm" style={{ color: "var(--foreground)" }}>
                  <div>已埋：<b>{healthData.foreshadow.total}</b> 个 · 已回收：<b>{healthData.foreshadow.resolved}</b> 个</div>
                  <div className="mt-1" style={{ color: healthData.foreshadow.status === '健康' ? "#22c55e" : "#eab308" }}>
                    状态：{healthData.foreshadow.status}（逾期 {healthData.foreshadow.overdue} 个）
                  </div>
                </div>
              </div>
              {/* 角色活跃度 */}
              <div className="p-3 rounded-lg" style={{ backgroundColor: "var(--muted)" }}>
                <div className="flex items-center gap-1 text-xs mb-2" style={{ color: "var(--muted-foreground)" }}>
                  <UserCircle size={12} /> 角色活跃度
                </div>
                <div className="text-sm" style={{ color: "var(--foreground)" }}>
                  <div>活跃角色：<b>{healthData.characters.active.length}</b> 个</div>
                  <div className="mt-1" style={{ color: "#eab308" }}>
                    太久没出场：{healthData.characters.inactive.slice(0, 3).join('、') || '无'}
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* P0-2 真相建议回填队列（人工确认） */}
        <TruthSuggestionPanel projectId={projectId} />

        {/* N06 - 灵感快速捕捉 */}
        <div className="rounded-lg border p-4 mb-3" style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}>
          <div className="flex items-center gap-2 mb-3">
            <Sparkles size={16} style={{ color: "var(--primary)" }} />
            <h3 className="text-sm font-semibold" style={{ color: "var(--foreground)" }}>灵感箱</h3>
            <span className="ml-auto text-xs" style={{ color: ideasBroken ? "#dc2626" : "var(--muted-foreground)" }}>
              {ideasBroken ? "灵感箱读取失败" : `${ideas.length} 条灵感`}
            </span>
          </div>
          <div className="flex gap-2 mb-3">
            <input
              type="text"
              value={newIdea}
              onChange={(e) => setNewIdea(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && addIdea()}
              placeholder="💡 突然想到的剧情、人物、金句... 回车快速记录"
              className="flex-1 px-3 py-2 text-sm border rounded-lg"
              style={{ borderColor: "var(--border)", backgroundColor: "var(--muted)", color: "var(--foreground)" }}
            />
            <button
              onClick={addIdea}
              className="px-4 py-2 text-sm rounded-lg text-white hover:opacity-90"
              style={{ backgroundColor: "var(--primary)" }}
            >
              记录
            </button>
          </div>
          {ideaError && (
            <div className="mb-2 px-3 py-2 rounded-lg text-xs" style={{ backgroundColor: "#fee2e2", color: "#dc2626" }}>
              {ideaError}
            </div>
          )}
          {ideas.length > 0 && (
            <div className="space-y-1.5 max-h-32 overflow-y-auto">
              {ideas.map((idea, idx) => (
                <div key={idea.id ?? idx} className="flex items-start gap-2 p-2 rounded-lg text-sm" style={{ backgroundColor: "var(--muted)" }}>
                  <span className="flex-1" style={{ color: "var(--foreground)" }}>{idea.content}</span>
                  <button
                    onClick={() => deleteIdea(idx)}
                    className="text-xs hover:text-red-500"
                    style={{ color: "var(--muted-foreground)" }}
                  >
                    删除
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* KPI 卡（对齐原型：本周产出 / 进行中任务 / 定时任务 / 模型调度） */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-[1.4fr_1fr_1fr_1fr] gap-3">
          <div className="rounded-lg border p-4" style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}>
            <div className="text-xs flex items-center gap-1" style={{ color: "var(--muted-foreground)" }}>
              <TrendingUp size={13} /> 本周产出
              <span className="ml-auto">日均 <b className="num">{Math.round((weekStats.week || 0) / (weekStats.days || 7))}</b> 字</span>
            </div>
            <div className="mt-1 text-[30px] font-bold" style={{ color: "var(--foreground)", fontFamily: "var(--font-serif)", fontVariantNumeric: "tabular-nums", lineHeight: 1.2 }}>
              {(weekStats.week || 0).toLocaleString()}<em className="text-sm not-italic font-normal" style={{ color: "var(--muted-foreground)" }}> 字</em>
              {weekStats.prev > 0 && (
                <span className={`ml-2 text-xs font-normal ${weekStats.week >= weekStats.prev ? "" : ""}`}
                  style={{ color: weekStats.week >= weekStats.prev ? "var(--primary)" : "#e05d44" }}>
                  {weekStats.week >= weekStats.prev ? "▲" : "▼"} {Math.abs(Math.round(((weekStats.week - weekStats.prev) / weekStats.prev) * 100))}%
                </span>
              )}
            </div>
            <div className="mt-2 h-1.5 rounded-full bg-[var(--muted)] overflow-hidden">
              <i className="block h-full rounded-full" style={{ width: `${Math.min(100, targetWords ? Math.round((totalWords / targetWords) * 100) : 0)}%`, backgroundColor: "var(--primary)" }} />
            </div>
            <div className="mt-2 text-xs flex justify-between" style={{ color: "var(--muted-foreground)" }}>
              <span>累计 {totalWords.toLocaleString()} 字</span><span>目标 {targetWords ? targetWords.toLocaleString() : "—"} 字</span>
            </div>
            <div className="mt-1 text-[10px] leading-relaxed" style={{ color: "var(--muted-foreground)", opacity: 0.8 }}>
              本周数字按章节落盘时间归集整章存量字数，非当日新增产出；增量写作记录待后续版本补齐。
            </div>
          </div>

          <div className="rounded-lg border p-4" style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}>
            <div className="text-xs flex items-center gap-1" style={{ color: "var(--muted-foreground)" }}>
              <ListTodo size={13} /> 进行中任务
              <span className="ml-auto">共 <b className="num">{tasks.length}</b> 个任务</span>
            </div>
            <div className="mt-1 text-[30px] font-bold" style={{ color: "var(--foreground)", fontFamily: "var(--font-serif)", fontVariantNumeric: "tabular-nums", lineHeight: 1.2 }}>
              {stats.running}<em className="text-sm not-italic font-normal" style={{ color: "var(--muted-foreground)" }}> 个</em>
            </div>
            <div className="mt-2 text-xs flex items-center gap-3" style={{ color: "var(--muted-foreground)" }}>
              <span className="flex items-center gap-1"><ClipboardCheck size={12} className="text-amber-600" /> 待验收 {stats.pendingReview}</span>
              <span className="flex items-center gap-1"><CheckCircle2 size={12} className="text-green-500" /> 已完成 {stats.done}</span>
              <span className="flex items-center gap-1"><AlertTriangle size={12} className="text-amber-500" /> 阻塞 {stats.blocked}</span>
            </div>
          </div>

          <div className="rounded-lg border p-4" style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}>
            <div className="text-xs flex items-center gap-1" style={{ color: "var(--muted-foreground)" }}>
              <Clock size={13} /> 定时任务
              <span className="ml-auto">正在运行 <b className="num">{stats.schedRunning}</b> 个</span>
            </div>
            <div className="mt-1 text-[30px] font-bold" style={{ color: "var(--foreground)", fontFamily: "var(--font-serif)", fontVariantNumeric: "tabular-nums", lineHeight: 1.2 }}>
              {stats.schedRunning}<em className="text-sm not-italic font-normal" style={{ color: "var(--muted-foreground)" }}> 个正常</em>
            </div>
            <div className="mt-2 text-xs" style={{ color: "var(--muted-foreground)" }}>
              今日触发 <b className="num">{todayRuns}</b> 次 · 共 {stats.schedTotal} 个任务计划
            </div>
            <div className="mt-2 text-xs" style={{ color: "var(--muted-foreground)" }}>
              {schedules.find((s) => s.enabled || s.status === "running")?.next_run
                ? <>下次执行 {String(schedules.find((s) => s.enabled || s.status === "running")?.next_run).replace("T", " ").slice(5, 16)}</>
                : "暂无运行中任务"}
            </div>
          </div>

          <div className="rounded-lg border p-4" style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}>
            <div className="text-xs flex items-center gap-1" style={{ color: "var(--muted-foreground)" }}>
              <Sparkles size={13} /> 模型可用性
              <span className="ml-auto">可调度</span>
            </div>
            <div className="mt-1 text-[30px] font-bold" style={{ color: "var(--foreground)", fontFamily: "var(--font-serif)", fontVariantNumeric: "tabular-nums", lineHeight: 1.2 }}>
              {modelStats.available}<em className="text-sm not-italic font-normal" style={{ color: "var(--muted-foreground)" }}> 个可用</em>
            </div>
            <div className="mt-2 text-xs flex items-center gap-3" style={{ color: "var(--muted-foreground)" }}>
              <span className="flex items-center gap-1"><CheckCircle2 size={12} className="text-green-500" /> Key 有效 {modelStats.keyOk}</span>
              <span className="flex items-center gap-1"><Users size={12} /> 角色映射 {modelStats.mapping}/7</span>
            </div>
            <div className="mt-2 text-xs" style={{ color: "var(--muted-foreground)" }}>自动调度 · 按任务档位回退</div>
          </div>
        </div>

        {/* 继续创作 */}
        <div className="rounded-lg border" style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}>
          <div className="flex items-center px-4 py-3 border-b" style={{ borderColor: "var(--border)" }}>
            <h2 className="text-sm font-semibold serif" style={{ color: "var(--foreground)" }}>继续创作</h2>
            <span className="ml-2 px-1.5 py-0.5 text-[11px] rounded" style={{ backgroundColor: "color-mix(in srgb, var(--primary) 12%, transparent)", color: "var(--primary)" }}>
              {lastChapter ? ((lastChapter as any).status === "reviewed" ? "已审校" : "初稿") : "未开始"}
            </span>
            {lastChapter && <span className="ml-auto text-xs" style={{ color: "var(--muted-foreground)" }}>记忆上次编辑 · {lastChapter.title}</span>}
          </div>
          <div className="p-4">
            {lastChapter ? (
              <>
                <p className="text-sm" style={{ color: "var(--foreground)" }}>
                  <b>上次写到：</b>第 {lastChapter.chapter} 章 {lastChapter.title}（{lastChapter.word_count?.toLocaleString() || 0} 字）
                </p>
                <p className="mt-1 text-xs" style={{ color: "var(--muted-foreground)" }}>
                   {(lastChapter as any).status === "reviewed" ? "已审校" : "初稿"} {lastChapter.word_count?.toLocaleString() || 0} 字{lastChapter.modified_at ? ` · 最近保存 ${fmtSaved(lastChapter.modified_at)}` : ""} · 本章修改可被章节对话引用
                </p>
                <div className="mt-3 flex gap-2 flex-wrap">
                  <button onClick={() => onContinue(lastChapter)} className="px-3 py-1.5 text-sm rounded-lg text-white hover:opacity-90 inline-flex items-center gap-1"
                    style={{ backgroundColor: "var(--primary)" }}><Play size={14} /> 继续创作</button>
                  <Link href={`/tasks?project=${projectId}`} className="px-3 py-1.5 text-sm rounded-lg border hover:bg-[var(--muted)] inline-flex items-center gap-1"
                    style={{ borderColor: "var(--border)", color: "var(--foreground)" }}>审校本章</Link>
                  <button onClick={() => onStartPhase?.("大纲")} className="px-3 py-1.5 text-sm rounded-lg border hover:bg-[var(--muted)] inline-flex items-center gap-1"
                    style={{ borderColor: "var(--border)", color: "var(--foreground)" }}>章节大纲</button>
                </div>
              </>
            ) : (
              <div className="text-center py-6">
                <p className="text-sm mb-4" style={{ color: "var(--muted-foreground)" }}>还没有章节，从这里开始你的创作之旅</p>
                <button
                  onClick={() => onStartPhase?.("章节")}
                  className="px-6 py-3 text-base rounded-lg text-white hover:opacity-90 inline-flex items-center gap-2 font-medium"
                  style={{ backgroundColor: "var(--primary)", boxShadow: "0 4px 14px color-mix(in srgb, var(--primary) 30%, transparent)" }}
                >
                  <Sparkles size={18} /> 一键生成第一章
                </button>
                <p className="mt-3 text-xs" style={{ color: "var(--muted-foreground)" }}>
                  AI 团队协同：世界观 → 角色 → 大纲 → 3000 字初稿
                </p>
              </div>
            )}
          </div>
        </div>

        {/* 创作流程 8 阶段 */}
        <div className="rounded-lg border" style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}>
          <div className="flex items-center px-4 py-3 border-b" style={{ borderColor: "var(--border)" }}>
            <h2 className="text-sm font-semibold serif" style={{ color: "var(--foreground)" }}>创作流程</h2>
            <span className="ml-2 text-xs" style={{ color: "var(--muted-foreground)" }}>点击阶段发起创作任务</span>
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
                  <button
                    type="button"
                    onClick={() => onStartPhase?.(s)}
                    title={`发起「${s}」创作任务`}
                    className={`flex flex-col items-center gap-1 px-2 py-1 rounded-lg transition-colors cursor-pointer hover:bg-[var(--muted)] ${cur ? "border" : ""}`}
                    style={cur ? { borderColor: "var(--primary)", backgroundColor: "color-mix(in srgb, var(--primary) 8%, transparent)" } : undefined}
                  >
                    <span className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-medium ${
                      done ? "text-white" : cur ? "text-[var(--primary)]" : ""}`}
                      style={done ? { backgroundColor: "var(--primary)" } : cur ? { border: "1px solid var(--primary)" } : { backgroundColor: "var(--muted)", color: "var(--muted-foreground)" }}>
                      {done ? <CheckCircle2 size={14} /> : i + 1}
                    </span>
                    <span className="text-[11px]" style={{ color: done || cur ? "var(--foreground)" : "var(--muted-foreground)" }}>{s}</span>
                  </button>
                  {i < FLOW_STEPS.length - 1 && (
                    <span className="text-[var(--border)]"><ArrowRight size={14} /></span>
                  )}
                </div>
              );
            })}
          </div>
          <div className="px-4 pb-4">
            <div className="flex items-center gap-3">
              <span className="text-xs" style={{ color: "var(--muted-foreground)" }}>全书进度</span>
              <div className="flex-1 h-1.5 rounded-full bg-[var(--muted)] overflow-hidden">
                <i className="block h-full rounded-full" style={{ width: `${Math.min(100, targetWords ? Math.round((totalWords / targetWords) * 100) : 0)}%`, backgroundColor: "var(--primary)" }} />
              </div>
              <span className="text-xs" style={{ color: "var(--muted-foreground)" }}>{Math.min(100, targetWords ? Math.round((totalWords / targetWords) * 100) : 0)}%</span>
            </div>
          </div>
        </div>

        {/* 进行中任务表 + 创作小队（对齐原型 duo 双栏） */}
        <div className="grid grid-cols-1 lg:grid-cols-[1fr_320px] gap-4 items-start">
          <div className="rounded-lg border" style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}>
            <div className="flex items-center gap-3 px-4 py-3 border-b" style={{ borderColor: "var(--border)" }}>
              <h2 className="text-sm font-semibold" style={{ color: "var(--foreground)" }}>进行中任务</h2>
              <div className="flex rounded-lg overflow-hidden border" style={{ borderColor: "var(--border)" }}>
                {["全部", "章节", "审校", "设定"].map((s) => (
                  <button key={s} onClick={() => setTaskSeg(s)} className="px-2.5 py-1 text-xs"
                    style={taskSeg === s
                      ? { backgroundColor: "var(--primary)", color: "#fff" }
                      : { color: "var(--muted-foreground)", backgroundColor: "transparent" }}>
                    {s}
                  </button>
                ))}
              </div>
              <Link href={`/tasks?project=${projectId}`} className="ml-auto text-xs hover:underline"
                style={{ color: "var(--primary)" }}>查看全部任务 →</Link>
            </div>
            {filteredTasks.length ? (
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-left text-xs" style={{ color: "var(--muted-foreground)" }}>
                    <th className="px-4 py-2 font-medium" style={{ width: "36%" }}>任务</th>
                    <th className="px-2 py-2 font-medium">负责伙伴</th>
                    <th className="px-2 py-2 font-medium">状态</th>
                    <th className="px-2 py-2 font-medium">进度</th>
                    <th className="w-10"></th>
                  </tr>
                </thead>
                <tbody className="divide-y" style={{ borderColor: "var(--border)" }}>
                  {filteredTasks.map((t, idx) => {
                    const running = ["running", "进行中"].includes((t.status || "").toLowerCase());
                    const pct = typeof t.progress === "number" ? Math.min(100, Math.max(0, t.progress)) : null;
                    return (
                      <tr key={t.task_id || t.id || idx}>
                        <td className="px-4 py-2.5">
                          <div className="text-sm truncate max-w-[240px]" style={{ color: "var(--foreground)" }}>{t.title || "未命名任务"}</div>
                          {(t as any).brief ? <div className="text-[11px] truncate max-w-[260px]" style={{ color: "var(--muted-foreground)" }}>{(t as any).brief}</div> : null}
                        </td>
                        <td className="px-2 py-2.5 text-xs" style={{ color: "var(--muted-foreground)" }}>{(t as any).assign_to_display || (t as any).assign_to || "—"}</td>
                        <td className="px-2 py-2.5">
                          <span className="text-xs px-1.5 py-0.5 rounded"
                            style={running
                              ? { backgroundColor: "color-mix(in srgb, var(--primary) 12%, transparent)", color: "var(--primary)" }
                              : { backgroundColor: "var(--muted)", color: "var(--muted-foreground)" }}>
                            {t.status || "pending"}
                          </span>
                        </td>
                        <td className="px-2 py-2.5">
                          {pct !== null ? (
                            <div className="flex items-center gap-2">
                              <div className="w-16 h-1.5 rounded-full bg-[var(--muted)] overflow-hidden">
                                <i className="block h-full rounded-full" style={{ width: `${pct}%`, backgroundColor: "var(--primary)" }} />
                              </div>
                              <span className="text-xs" style={{ color: "var(--muted-foreground)" }}>{pct}%</span>
                            </div>
                          ) : <span className="text-xs" style={{ color: "var(--muted-foreground)" }}>—</span>}
                        </td>
                        <td className="w-10 px-2 py-2.5"><ArrowRight size={14} style={{ color: "var(--muted-foreground)" }} /></td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            ) : (
              <div className="p-8 text-center text-sm" style={{ color: "var(--muted-foreground)" }}>
                {loading ? "加载中..." : "暂无任务，从快捷操作发起第一个任务。"}
              </div>
            )}
          </div>

          {/* 创作小队：平台级伙伴的当前项目使用视图（配置入口在 能力 → 伙伴） */}
          <div className="rounded-lg border" style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}>
            <div className="flex items-center px-4 py-3 border-b" style={{ borderColor: "var(--border)" }}>
              <h2 className="text-sm font-semibold serif" style={{ color: "var(--foreground)" }}>创作小队</h2>
              <span className="ml-2 text-xs" style={{ color: "var(--muted-foreground)" }}>
                {Object.keys(partners).length ? `${Object.keys(partners).length} 位伙伴 · 全员就绪` : "—"}
              </span>
              <Link href="/abilities?tab=team" className="ml-auto px-2 py-1 text-xs rounded-lg border hover:bg-[var(--muted)]"
                style={{ borderColor: "var(--border)", color: "var(--foreground)" }}>配置伙伴</Link>
            </div>
            <div className="grid grid-cols-2 gap-2 p-4">
              {Object.entries(partners).slice(0, 8).map(([name, p], idx) => (
                <div key={name} className="flex items-center gap-2 rounded-lg px-2 py-2" style={{ backgroundColor: "var(--muted)" }}>
                  <span className="relative w-7 h-7 rounded-full flex items-center justify-center text-xs font-semibold text-white shrink-0"
                    style={{ backgroundColor: AVATAR_COLORS[idx % AVATAR_COLORS.length] }}>
                    {name.charAt(0)}
                    <i className="absolute -top-0.5 -right-0.5 w-2 h-2 rounded-full border"
                      style={{ backgroundColor: "#22c55e", borderColor: "var(--card)" }} />
                  </span>
                  <div className="min-w-0">
                    <div className="text-xs font-medium truncate" style={{ color: "var(--foreground)" }}>{name}</div>
                    <div className="text-[11px] truncate" style={{ color: "var(--muted-foreground)" }}>{p?.role || "伙伴"}</div>
                  </div>
                </div>
              ))}
              {!Object.keys(partners).length && (
                <div className="col-span-2 py-6 text-center text-xs" style={{ color: "var(--muted-foreground)" }}>
                  {loading ? "加载中..." : "暂无伙伴，去「能力 → 伙伴」新增"}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
