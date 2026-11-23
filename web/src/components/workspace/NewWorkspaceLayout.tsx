"use client";

import React, { useState, useCallback, useEffect, useRef } from "react";
import { Send, Sparkles, MessageSquare, PenLine, Wand2, Lightbulb, Bookmark, BookmarkCheck, Trash2, LayoutDashboard, BarChart3, Volume2, Square, GitCompareArrows, X, MoreHorizontal, FileText } from "lucide-react";
import { useChapterContext } from "@/hooks/useChapterContext";
import { api } from "@/lib/api";
import { countEffectiveChars } from "@/components/workspace/workspaceUtils";
import { ChapterStatusBar } from "@/components/workspace/ChapterStatusBar";
import type { ChatMessage, ReviewData, ReviewIssue, WorkspaceChapter } from "@/types/workspace";

interface NewWorkspaceLayoutProps {
  projectId: string;
  projectName?: string;
  chapters: WorkspaceChapter[];
  onChapterSelect?: (volume: number, chapter: number) => void;
  chatMessages?: ChatMessage[];
  teamMessages?: ChatMessage[];
  onSendChat?: (content: string, chapterId?: string) => void;
  onSendTeamMessage?: (content: string) => void;
  onChapterChat?: (chapterId: string, message: string) => Promise<string>;
  onChapterReview?: (volume: number, chapter: number, force?: boolean) => Promise<ReviewData | null>;
  onApplySuggestion?: (chapterId: string, suggestion: string, original: string) => Promise<boolean>;
  /** v1.46：生成设定 / 大纲 / 章节后刷新章节与设定数据 */
  onChaptersChanged?: () => void;
  /** v1.53：外部（章节目录点击）请求切换章节 */
  externalRequest?: { volume: number; chapter: number; seq: number } | null;
}

type RightTab = "chapter" | "team";

export const NewWorkspaceLayout: React.FC<NewWorkspaceLayoutProps> = ({
  projectId,
  projectName,
  chapters,
  onChapterSelect,
  chatMessages: externalChatMessages,
  teamMessages: externalTeamMessages,
  onSendChat,
  onSendTeamMessage,
  onChapterChat,
  onChapterReview,
  onApplySuggestion,
  onChaptersChanged,
  externalRequest,
}) => {
  const [rightPanelCollapsed, setRightPanelCollapsed] = useState<boolean>(false);
  // 窄窗口（1280 笔记本全屏即是）下三栏并排会把右侧「章节对话」面板挤出视口：
  // 正文有 400px 最小宽度、面板不会被压缩，结果面板整个被裁在屏幕外，还滚不到。
  // 这里在窄窗口把右栏改成「浮层贴右边缘」，默认折叠成 40px 竖条，点箭头展开但不挤压正文。
  const [narrowViewport, setNarrowViewport] = useState(false);
  useEffect(() => {
    if (typeof window === "undefined") return;
    const sync = () => setNarrowViewport(window.innerWidth < 1280);
    sync();
    if (window.innerWidth < 1280) setRightPanelCollapsed(true);
    window.addEventListener("resize", sync);
    return () => window.removeEventListener("resize", sync);
  }, []);

  // 窄窗下工具面板（固定在右侧）与右栏浮层会互相叠压，对话被压成竖排。
  // 工具面板一打开就把右栏收起来，两者互斥。
  useEffect(() => {
    if (typeof window === "undefined") return;
    const onToolsOpened = () => setRightPanelCollapsed(true);
    window.addEventListener("novel:tools-opened", onToolsOpened);
    return () => window.removeEventListener("novel:tools-opened", onToolsOpened);
  }, []);
  const [activeTab, setActiveTab] = useState<RightTab>("chapter");
  // 审校是一次 1–3 分钟的长请求，原先按钮只有"审核中…"三个点，作者不知道是不是卡死了。
  // 这里本地计时，把已等多久直接显示出来。
  const [reviewElapsed, setReviewElapsed] = useState(0);
  const [rightWidth, setRightWidth] = useState(320);
  const [dragging, setDragging] = useState<"right" | null>(null);

  const [selectedChapter, setSelectedChapter] = useState<WorkspaceChapter | null>(null);
  const [chatInput, setChatInput] = useState("");
  const [chatModel, setChatModel] = useState("自动调度");
  const [chatModelOpen, setChatModelOpen] = useState(false);
  const [showChatSkills, setShowChatSkills] = useState(false);
  const [skillChips, setSkillChips] = useState<Record<string, boolean>>({
    叙事引擎: true, 书籍规划: false, 章节管理: false, 敏感词查重: true, 伏笔管理: true, 灵感策划: false,
    灵感宝库: true, 平台发布: false, 定时发布: false,
    设定库查询: true, 章节统计: true,
  });
  const [teamInput, setTeamInput] = useState("");
  const [teamMessagesLocal, setTeamMessagesLocal] = useState<ChatMessage[]>([]);
  const [currentReview, setCurrentReview] = useState<ReviewData | null>(null);
  const [reviewLoading, setReviewLoading] = useState(false);
  const [reviewError, setReviewError] = useState<string | null>(null);
  const [toolMoreOpen, setToolMoreOpen] = useState(false);
  const [chatLoading, setChatLoading] = useState(false);
  const [assistResult, setAssistResult] = useState<{ mode: "continue" | "polish"; text: string; saved?: boolean } | null>(null);
  const [assistLoading, setAssistLoading] = useState(false);
  const [assistError, setAssistError] = useState<string | null>(null);
  const [assistSelection, setAssistSelection] = useState<string>("");
  const [ideasOpen, setIdeasOpen] = useState(false);
  const [ideasLoading, setIdeasLoading] = useState(false);
  const [ideas, setIdeas] = useState<string[]>([]);
  const [marketTrends, setMarketTrends] = useState<string[]>([]);
  const [ideasSource, setIdeasSource] = useState<string>("");
  const [ideasError, setIdeasError] = useState<string | null>(null);
  const [quoteOpen, setQuoteOpen] = useState(false);
  const [quotes, setQuotes] = useState<any[]>([]);
  const [quotesLoading, setQuotesLoading] = useState(false);
  const [quoteMsg, setQuoteMsg] = useState<string | null>(null);
  const [dashboardOpen, setDashboardOpen] = useState(false);
  const [dashboard, setDashboard] = useState<any>(null);
  const [dashboardLoading, setDashboardLoading] = useState(false);
  const [ttsPlaying, setTtsPlaying] = useState(false);
  const [ttsRole, setTtsRole] = useState<"narration" | "male" | "female">("narration");

  // v1.60：正文划词浮动工具条（选中文字自动出现：润色 / 收藏选中 / 取消收藏）
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const [selToolbar, setSelToolbar] = useState<{ x: number; y: number; text: string; quoted: boolean } | null>(null);
  const [quotesLoaded, setQuotesLoaded] = useState(false);

  // v1.46：工作台直接发起「生成设定 / 大纲 / 章节 / 批量章节」
  const [genOpen, setGenOpen] = useState(false);
  const [genDialog, setGenDialog] = useState<null | "setting" | "chapter" | "batch">(null);
  const [genKind, setGenKind] = useState<"worldview" | "character" | "outline">("worldview");
  const [genVolume, setGenVolume] = useState(1);
  const [genChapter, setGenChapter] = useState(1);
  const [genStart, setGenStart] = useState(1);
  const [genCount, setGenCount] = useState(3);
  const [genInstruction, setGenInstruction] = useState("");
  const [genLoading, setGenLoading] = useState(false);
  const [genMsg, setGenMsg] = useState<string | null>(null);

  // 设定档案面板：集中查看各创作阶段生成内容（世界观 / 大纲 / 角色卡）
  const [materialsOpen, setMaterialsOpen] = useState(false);
  // kind 取值必须与后端 /setting-archive 一致：worldview / outline / character（单数）
  const [materialsTab, setMaterialsTab] = useState<'worldview' | 'outline' | 'character'>('worldview');
  const [materials, setMaterials] = useState<{ worldview?: string | null; outline?: string | null; characters?: Array<{ name: string; content: string }> } | null>(null);
  const [materialsLoading, setMaterialsLoading] = useState(false);
  const [materialsEdit, setMaterialsEdit] = useState(false);
  const [materialsDraft, setMaterialsDraft] = useState('');
  const [materialsSaving, setMaterialsSaving] = useState(false);
  const [materialsSavedMsg, setMaterialsSavedMsg] = useState<string | null>(null);
  const openMaterials = async () => {
    setMaterialsOpen(true);
    if (materials) return;
    setMaterialsLoading(true);
    try {
      const res = await api.getMaterials(projectId);
      setMaterials({ worldview: res.worldview, outline: res.outline, characters: res.characters || [] });
    } catch {
      setMaterials({ worldview: null, outline: null, characters: [] });
    } finally {
      setMaterialsLoading(false);
    }
  };
  const startMaterialsEdit = () => {
    setMaterialsSavedMsg(null);
    if (materialsTab === 'worldview') setMaterialsDraft(materials?.worldview || '');
    else if (materialsTab === 'outline') setMaterialsDraft(materials?.outline || '');
    else setMaterialsDraft(materials?.characters?.[0]?.content || '');
    setMaterialsEdit(true);
  };
  const saveMaterials = async () => {
    if (!materialsDraft.trim()) return;
    setMaterialsSaving(true);
    try {
      const res = await api.updateSettingArchive(projectId, { kind: materialsTab, content: materialsDraft });
      setMaterialsSavedMsg(`已保存到设定库/${res.file}（修改前已自动备份）`);
      setMaterialsEdit(false);
      // 就地更新已加载内容
      setMaterials((prev) => {
        if (!prev) return prev;
        if (materialsTab === 'character') {
          return { ...prev, characters: prev.characters?.length ? [{ ...prev.characters[0], content: materialsDraft }] : prev.characters };
        }
        return { ...prev, [materialsTab]: materialsDraft };
      });
    } catch {
      setMaterialsSavedMsg('保存失败，请重试');
    } finally {
      setMaterialsSaving(false);
    }
  };

  const runGen = async () => {
    setGenLoading(true);
    setGenMsg(null);
    try {
      if (genDialog === "setting") {
        const res = await api.executeIntent({ project_id: projectId, intent: { action: genKind, params: {} } });
        setGenMsg(res?.result_text || res?.error || "已执行");
        // 生成成功：关闭弹窗，自动打开设定档案并展示对应页签，让用户立即看到生成结果
        if (res?.success) {
          setGenDialog(null);
          try {
            const m = await api.getMaterials(projectId);
            setMaterials({ worldview: m.worldview, outline: m.outline, characters: m.characters || [] });
            setMaterialsTab(genKind as "worldview" | "outline" | "character");
            setMaterialsOpen(true);
          } catch {
            /* 面板保持关闭，提示信息仍可见 */
          }
        }
      } else if (genDialog === "chapter") {
        const res = await api.executeIntent({
          project_id: projectId,
          intent: { action: "write", params: { volume: genVolume, chapter: genChapter, instruction: genInstruction || "自然推进剧情，保持设定一致" } },
        });
        setGenMsg(res?.result_text || res?.error || "已执行");
        if (res?.success) onChaptersChanged?.();
      } else if (genDialog === "batch") {
        const res = await api.executeIntent({
          project_id: projectId,
          intent: { action: "batch_write", params: { volume: genVolume, start_chapter: genStart, count: genCount, instruction: genInstruction || "自然推进剧情，保持设定一致" } },
        });
        setGenMsg(res?.result_text || res?.error || "已执行");
        if (res?.success) onChaptersChanged?.();
      }
    } catch (e: any) {
      setGenMsg(`执行失败：${e?.message || String(e)}`);
    } finally {
      setGenLoading(false);
    }
  };

  // 版本对比 / 采纳（章节编辑面板内）
  const [showVersionsPanel, setShowVersionsPanel] = useState(false);
  const [versionsList, setVersionsList] = useState<Array<Record<string, unknown>>>([]);
  const [vLoading, setVLoading] = useState(false);
  const [vMsg, setVMsg] = useState<string | null>(null);
  const [fromSel, setFromSel] = useState<string | null>(null);
  const [toSel, setToSel] = useState<string | null>(null);
  const [vDiff, setVDiff] = useState<Array<{ type: string; line: string }> | null>(null);
  const [vDiffStats, setVDiffStats] = useState<any>(null);
  const [vDiffLoading, setVDiffLoading] = useState(false);

  const {
    chapterContent,
    isLoading: contentLoading,
    loadChapterContent,
    saveChapterContent,
    setChapterContent,
  } = useChapterContext({ projectId });

  // v1.54：正文可编辑 + 停顿 2s 自动保存（对齐原型 nbfoot 保存状态栏）
  const [editorDirty, setEditorDirty] = useState(false);
  const [lastSavedAt, setLastSavedAt] = useState<number | null>(null);
  const autosaveTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const handleEditorChange = useCallback((val: string) => {
    setChapterContent(val);
    setEditorDirty(true);
    if (autosaveTimer.current) clearTimeout(autosaveTimer.current);
    autosaveTimer.current = setTimeout(async () => {
      if (!selectedChapter) return;
      const ok = await saveChapterContent(selectedChapter.volume, selectedChapter.chapter, val);
      if (ok) { setEditorDirty(false); setLastSavedAt(Date.now()); }
    }, 2000);
  }, [selectedChapter, saveChapterContent, setChapterContent]);

  // 章节切换 / 卸载时取消未完成的自动保存
  useEffect(() => () => {
    if (autosaveTimer.current) clearTimeout(autosaveTimer.current);
  }, []);

  const fmtClock = (ts: number) => {
    const d = new Date(ts);
    const p = (n: number) => String(n).padStart(2, "0");
    return `${p(d.getHours())}:${p(d.getMinutes())}`;
  };

  const handleChapterClick = useCallback((chapter: WorkspaceChapter) => {
    setSelectedChapter(chapter);
    setCurrentReview(null);
    onChapterSelect?.(chapter.volume, chapter.chapter);
    loadChapterContent(chapter.volume, chapter.chapter);
    try {
      localStorage.setItem(`opennovel-selected-${projectId}`, JSON.stringify({ volume: chapter.volume, chapter: chapter.chapter }));
    } catch (e) {
      /* 忽略存储失败 */
    }
  }, [onChapterSelect, loadChapterContent, projectId]);

  // v1.53：响应外部章节目录点击（对齐原型：目录点章节 → 编辑区切换）
  useEffect(() => {
    if (!externalRequest || !externalRequest.seq) return;
    const match = chapters.find(
      (c) => c.volume === externalRequest.volume && c.chapter === externalRequest.chapter
    );
    if (match) handleChapterClick(match);
  }, [externalRequest, chapters, handleChapterClick]);

  // 初始加载团队对话（多设备同步）
  useEffect(() => {
    if (!projectId) return;
    api.getChats(projectId, "team").then((res) => {
      if (res.success && res.messages && res.messages.length > 0) {
        setTeamMessagesLocal(res.messages.map((m: any) => ({
          id: m.id || `team_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
          type: m.type === "system" ? "system" : (m.type === "user" ? "user" : "assistant"),
          role: m.role || (m.type === "user" ? "我" : "AI助手"),
          content: m.content || "",
          timestamp: m.timestamp ? Number(m.timestamp) : Date.now(),
        })));
      }
    }).catch(() => {});
  }, [projectId]);

  const handleSendChat = useCallback(async () => {
    if (!chatInput.trim() || !selectedChapter) return;

    const chapterId = `${selectedChapter.volume}-${selectedChapter.chapter}`;
    const content = chatInput.trim();
    setChatInput("");

    // onChapterChat 是完整通道（内部已添加用户消息 + AI 回复）；
    // 仅在未提供 onChapterChat 时兜底调用 onSendChat，避免用户消息重复渲染两次。
    if (onChapterChat) {
      setChatLoading(true);
      try {
        await onChapterChat(chapterId, content);
      } catch (error) {
        console.error("Chat error:", error);
      } finally {
        setChatLoading(false);
      }
    } else if (onSendChat) {
      onSendChat(content, chapterId);
    }
  }, [chatInput, selectedChapter, onSendChat, onChapterChat]);

  // 团队对话：本地管理 + 后端持久化
  // 之前这里用 setTimeout 在 1s 后塞一句「收到您的消息：「…」作为团队助手…」的固定模板，
  // 看起来像 AI 回复，实际跟问题毫无关系——作者问什么都是这一句。改成真的调后端对话接口。
  const handleSendTeamMessage = useCallback(() => {
    if (!teamInput.trim()) return;
    const content = teamInput.trim();
    setTeamInput("");
    const userMsg: ChatMessage = {
      id: `team_${Date.now()}`,
      type: "user",
      role: "我",
      content,
      timestamp: Date.now(),
    };
    setTeamMessagesLocal((prev) => {
      const next = [...prev, userMsg];
      api.saveChats(projectId, "team", next).catch(() => {});
      return next;
    });
    onSendTeamMessage?.(content);

    const assistantId = `team_ai_${Date.now()}`;
    setChatLoading(true);
    // 注意：不能在 setState updater 里改外部变量（StrictMode 会把 updater 跑两遍，
    // 第一遍置位、结果被丢弃，第二遍就只剩 map 找不到目标 → 消息凭空消失）。
    // 这里改成就地判断「是否存在该 id」，天然幂等。
    const upsertAssistant = (text: string) => {
      setTeamMessagesLocal((prev) => {
        const msg: ChatMessage = {
          id: assistantId,
          type: "assistant",
          role: "团队助手",
          content: text,
          timestamp: Date.now(),
        };
        if (!prev.some((m) => m.id === assistantId)) {
          return [...prev, msg];
        }
        return prev.map((m) => (m.id === assistantId ? msg : m));
      });
    };
    api
      .chapterChatStream(projectId, { chapter_id: "", message: content }, {
        onDelta: (_delta, full) => upsertAssistant(full),
      })
      .catch(() => upsertAssistant("（AI 暂时不可用，请稍后再试）"))
      .finally(() => {
        setChatLoading(false);
        setTeamMessagesLocal((prev) => {
          api.saveChats(projectId, "team", prev).catch(() => {});
          return prev;
        });
      });
  }, [teamInput, onSendTeamMessage, projectId]);

  const handleStartReview = useCallback(async () => {
    if (!selectedChapter || !onChapterReview) return;

    setReviewLoading(true);
    setReviewError(null);
    try {
      // 已经看过报告再点 = 想重跑（正文可能改了）；首次点先吃缓存，正文没变就秒回
      const result = await onChapterReview(selectedChapter.volume, selectedChapter.chapter, !!currentReview);
      if (result) {
        setCurrentReview(result);
      } else {
        setReviewError("审校没有返回结果（可能超时或模型不可用），可稍后重试。");
      }
    } catch (error: any) {
      // 长请求失败必须落到界面：原先只 console.error，作者看到"审核中…"结束后什么都没有
      setReviewError(`审校失败：${error?.message || "请求失败"}`);
    } finally {
      setReviewLoading(false);
    }
  }, [selectedChapter, onChapterReview, currentReview]);

  // 审校计时：1–3 分钟的长请求，界面要有可见的进展依据
  useEffect(() => {
    if (!reviewLoading) {
      setReviewElapsed(0);
      return;
    }
    const timer = setInterval(() => setReviewElapsed((v) => v + 1), 1000);
    return () => clearInterval(timer);
  }, [reviewLoading]);

  // v1.60：统一读取正文选区（textarea 优先，兼容非 textarea 场景）
  const getEditorSelection = useCallback((): string => {
    const ta = textareaRef.current;
    if (ta) {
      const s = ta.selectionStart ?? 0;
      const e = ta.selectionEnd ?? 0;
      const t = ta.value.slice(s, e).trim();
      if (t) return t;
    }
    return (window.getSelection()?.toString() || "").trim();
  }, []);

  const handleContinue = useCallback(async () => {
    if (!selectedChapter) return;
    setAssistLoading(true);
    setAssistError(null);
    try {
      const res = await api.chapterAssist(projectId, {
        volume: selectedChapter.volume,
        chapter: selectedChapter.chapter,
        mode: "continue",
      });
      if (res.success && res.text) {
        setAssistResult({ mode: "continue", text: res.text });
      } else {
        setAssistError(res.error || "续写失败，请重试");
      }
    } catch {
      setAssistError("AI 服务调用失败，请稍后重试");
    } finally {
      setAssistLoading(false);
    }
  }, [projectId, selectedChapter]);

  const handlePolish = useCallback(async (selOverride?: string) => {
    if (!selectedChapter) return;
    const sel = (selOverride ?? getEditorSelection()).trim();
    if (!sel) {
      setAssistError("请先在正文中选中要润色的段落（选中后会自动出现工具条）");
      return;
    }
    setAssistSelection(sel);
    setAssistLoading(true);
    setAssistError(null);
    try {
      const res = await api.chapterAssist(projectId, {
        volume: selectedChapter.volume,
        chapter: selectedChapter.chapter,
        mode: "polish",
        target_text: sel,
      });
      if (res.success && res.text) {
        setAssistResult({ mode: "polish", text: res.text, saved: res.saved });
      } else {
        setAssistError(res.error || "润色失败，请重试");
      }
    } catch {
      setAssistError("AI 服务调用失败，请稍后重试");
    } finally {
      setAssistLoading(false);
    }
  }, [projectId, selectedChapter, getEditorSelection]);

  const handleApplyAssist = useCallback(async () => {
    if (!selectedChapter || !assistResult) return;
    try {
      let newContent = chapterContent || "";
      if (assistResult.mode === "continue") {
        newContent = newContent.replace(/\s+$/, "") + "\n\n" + assistResult.text;
      } else {
        const sel = assistSelection.trim();
        if (sel) {
          newContent = newContent.replace(sel, assistResult.text);
        }
      }
      await saveChapterContent(selectedChapter.volume, selectedChapter.chapter, newContent);
      setAssistResult(null);
      setAssistSelection("");
      await loadChapterContent(selectedChapter.volume, selectedChapter.chapter);
    } catch {
      setAssistError("保存失败，请重试");
    }
  }, [projectId, selectedChapter, assistResult, chapterContent, assistSelection, saveChapterContent, loadChapterContent]);

  const handleGenerateIdeas = useCallback(async () => {
    setIdeasLoading(true);
    setIdeasError(null);
    try {
      const res = await api.generateIdeas(5, "");
      if (res.ideas && res.ideas.length > 0) {
        setIdeas(res.ideas);
        setMarketTrends(res.market_trends || []);
        setIdeasSource(res.source || "");
      } else {
        setIdeasError(res.error || "生成灵感失败，请重试");
      }
    } catch {
      setIdeasError("AI 服务调用失败，请稍后重试");
    } finally {
      setIdeasLoading(false);
    }
  }, []);

  const loadQuotes = useCallback(async (): Promise<any[]> => {
    setQuotesLoading(true);
    try {
      const res = await api.listQuotes(projectId);
      if (res.success) {
        setQuotes(res.quotes || []);
        setQuotesLoaded(true);
        return res.quotes || [];
      }
      return [];
    } catch {
      return [];
    } finally {
      setQuotesLoading(false);
    }
  }, [projectId]);

  const handleOpenQuotes = useCallback(() => {
    setQuoteOpen(true);
    loadQuotes();
  }, [loadQuotes]);

  const handleCollectSelection = useCallback(async (selOverride?: string) => {
    if (!selectedChapter) return;
    const sel = (selOverride ?? getEditorSelection()).trim();
    if (!sel) {
      setQuoteMsg("请先在正文中选中要收藏的句子（选中后会自动出现工具条）");
      setTimeout(() => setQuoteMsg(null), 2500);
      return;
    }
    try {
      await api.addQuote(projectId, sel, `第${selectedChapter.volume}卷 第${selectedChapter.chapter}章 ${selectedChapter.title || ""}`);
      setQuoteMsg("已收藏金句");
      setTimeout(() => setQuoteMsg(null), 2500);
      loadQuotes(); // 划词场景也刷新收藏态，便于下次选中显示「取消收藏」
    } catch {
      setQuoteMsg("收藏失败，请重试");
      setTimeout(() => setQuoteMsg(null), 2500);
    }
  }, [projectId, selectedChapter, quoteOpen, loadQuotes, getEditorSelection]);

  const handleDeleteQuote = useCallback(async (id: string) => {
    try {
      await api.deleteQuote(projectId, id);
      loadQuotes();
    } catch {
      /* 忽略 */
    }
  }, [projectId, loadQuotes]);

  // v1.60：按文本取消收藏（划词工具条「取消收藏」）
  const handleDeleteQuoteByText = useCallback(async (text: string) => {
    const q = quotes.find((x) => (x.text || "").trim() === text.trim());
    if (q) {
      await handleDeleteQuote(q.id);
      setQuotesLoaded(false); // 下次选中重新判断收藏态
    }
  }, [quotes, handleDeleteQuote]);

  // v1.60：正文选区变化 → 显示/隐藏划词工具条
  const handleTextSelection = useCallback(async () => {
    const ta = textareaRef.current;
    if (!ta) return;
    const s = ta.selectionStart ?? 0;
    const e = ta.selectionEnd ?? 0;
    const sel = ta.value.slice(s, e).trim();
    if (!sel) {
      setSelToolbar(null);
      return;
    }
    let list = quotes;
    if (!quotesLoaded) {
      try {
        list = await loadQuotes();
      } catch {
        /* 忽略 */
      }
    }
    const quoted = list.some((x) => (x.text || "").trim() === sel);
    const r = ta.getBoundingClientRect();
    setSelToolbar({
      x: Math.max(12, Math.min(r.left + 20, window.innerWidth - 240)),
      y: Math.max(8, r.top - 48),
      text: sel,
      quoted,
    });
  }, [quotesLoaded, quotes, loadQuotes]);

  const handleCollectIdea = useCallback(async (idea: string) => {
    try {
      await api.addQuote(projectId, idea, "AI灵感卡片");
      setQuoteMsg("灵感已收藏到金句库");
      setTimeout(() => setQuoteMsg(null), 2500);
    } catch {
      setQuoteMsg("收藏失败，请重试");
      setTimeout(() => setQuoteMsg(null), 2500);
    }
  }, [projectId]);

  const handleInsertIdea = useCallback(async (idea: string) => {
    if (!selectedChapter) return;
    try {
      const newContent = (chapterContent || "").replace(/\s+$/, "") + "\n\n" + idea;
      await saveChapterContent(selectedChapter.volume, selectedChapter.chapter, newContent);
      await loadChapterContent(selectedChapter.volume, selectedChapter.chapter);
    } catch {
      setIdeasError("插入失败，请重试");
    }
  }, [selectedChapter, chapterContent, saveChapterContent, loadChapterContent]);

  const handleOpenDashboard = useCallback(() => {
    setDashboardOpen(true);
    setDashboardLoading(true);
    api.getDashboard(projectId).then((res) => {
      if (res.success) setDashboard(res);
    }).catch(() => {}).finally(() => setDashboardLoading(false));
  }, [projectId]);

  // TTS 朗读：Web Speech API，按角色音色（旁白/男主/女主）
  const handleSpeak = useCallback(() => {
    if (!chapterContent || typeof window === "undefined" || !("speechSynthesis" in window)) {
      setAssistError("当前浏览器不支持语音朗读");
      return;
    }
    const synth = window.speechSynthesis;
    if (ttsPlaying) {
      synth.cancel();
      setTtsPlaying(false);
      return;
    }
    const utter = new SpeechSynthesisUtterance(chapterContent.replace(/^#{1,6}\s*/gm, ""));
    utter.lang = "zh-CN";
    const voices = synth.getVoices();
    const zh = voices.find((v) => v.lang === "zh-CN") || voices.find((v) => v.lang?.startsWith("zh"));
    if (zh) utter.voice = zh;
    if (ttsRole === "male") { utter.pitch = 0.7; utter.rate = 0.92; }
    else if (ttsRole === "female") { utter.pitch = 1.45; utter.rate = 1.02; }
    else { utter.pitch = 1.0; utter.rate = 1.0; }
    utter.onend = () => setTtsPlaying(false);
    utter.onerror = () => setTtsPlaying(false);
    synth.speak(utter);
    setTtsPlaying(true);
  }, [chapterContent, ttsPlaying, ttsRole]);

  // 预取语音列表（部分浏览器需要异步加载）
  useEffect(() => {
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.getVoices();
    }
  }, []);

  const handleApplySuggestion = useCallback(async (issue: ReviewIssue) => {
    if (!selectedChapter || !onApplySuggestion) return;

    const chapterId = `${selectedChapter.volume}-${selectedChapter.chapter}`;
    const success = await onApplySuggestion(chapterId, issue.suggested, issue.original);

    if (success) {
      setCurrentReview((prev) => {
        if (!prev) return null;
        return {
          ...prev,
          issues: prev.issues.filter((i) => i.id !== issue.id),
        };
      });
    }
  }, [selectedChapter, onApplySuggestion]);

  // 章节对话一次要 40–60s，原先气泡只有三个跳动圆点，作者看不出是在生成还是卡死。
  // 这里本地计时，气泡上直接写出已等多少秒。
  const [waitElapsed, setWaitElapsed] = useState(0);
  useEffect(() => {
    if (!(chatLoading || reviewLoading)) {
      setWaitElapsed(0);
      return;
    }
    const startedAt = Date.now();
    const timer = setInterval(() => setWaitElapsed(Math.floor((Date.now() - startedAt) / 1000)), 1000);
    return () => clearInterval(timer);
  }, [chatLoading, reviewLoading]);

  const loading = chatLoading || reviewLoading;

  // ============== 版本对比 / 采纳（章节编辑面板内） ==============
  const openVersionsPanel = async () => {
    if (!selectedChapter) return;
    setVMsg(null); setVDiff(null); setFromSel(null); setToSel(null);
    setShowVersionsPanel(true);
    setVLoading(true);
    try {
      const r = await api.listVersions(projectId, selectedChapter.volume, selectedChapter.chapter);
      setVersionsList((r.versions || []) as Array<Record<string, unknown>>);
    } catch (e: any) {
      setVMsg("版本列表读取失败：" + (e.message || e));
    } finally {
      setVLoading(false);
    }
  };

  const compareInPanel = async () => {
    if (!selectedChapter || !fromSel || !toSel) return;
    setVDiffLoading(true); setVMsg(null);
    try {
      const r = await api.compareVersions(projectId, selectedChapter.volume, selectedChapter.chapter, fromSel, toSel);
      const lines = (r.diff || []) as Array<{ type: string; line: string }>;
      // 折叠超过 7 行的连续相同块
      const shown: Array<{ type: string; line: string }> = [];
      let i = 0;
      while (i < lines.length) {
        if (lines[i].type !== "same") { shown.push(lines[i]); i++; continue; }
        let j = i;
        while (j + 1 < lines.length && lines[j + 1].type === "same") j++;
        const total = j - i + 1;
        if (total > 7) {
          for (let k = i; k < i + 3; k++) shown.push(lines[k]);
          shown.push({ type: "same", line: `…（${total - 6} 行相同内容已折叠）` });
          for (let k = j - 2; k <= j; k++) shown.push(lines[k]);
        } else {
          for (let k = i; k <= j; k++) shown.push(lines[k]);
        }
        i = j + 1;
      }
      setVDiff(shown);
      setVDiffStats(r.stats || null);
    } catch (e: any) {
      setVMsg("对比失败：" + (e.message || e));
    } finally {
      setVDiffLoading(false);
    }
  };

  const adoptVersion = async (vid: string) => {
    if (!selectedChapter) return;
    if (!confirm(`确认采纳版本 ${vid}？将把该版本内容写回 卷${selectedChapter.volume} 第${selectedChapter.chapter}章，当前正文会先自动备份。`)) return;
    try {
      const r = await api.restoreVersion(projectId, selectedChapter.volume, selectedChapter.chapter, vid);
      setVMsg((r as any).message || `已采纳版本 ${vid}`);
      // 重载章节内容
      await loadChapterContent(selectedChapter.volume, selectedChapter.chapter);
      const list = await api.listVersions(projectId, selectedChapter.volume, selectedChapter.chapter);
      setVersionsList((list.versions || []) as Array<Record<string, unknown>>);
      setVDiff(null); setFromSel(null); setToSel(null);
    } catch (e: any) {
      setVMsg("采纳失败：" + (e.message || e));
    }
  };

  // 刷新后恢复上次选中的章节；没有本地记录时默认定位到最后一章（最近连载章），
  // 避免未选章时工具/对话/审校回退到第 1 章造成错章操作。
  const restoredRef = useRef<Record<string, boolean>>({});
  useEffect(() => {
    if (!projectId || chapters.length === 0) return;
    if (restoredRef.current[projectId]) return;
    restoredRef.current[projectId] = true;
    let match: WorkspaceChapter | undefined;
    try {
      const raw = localStorage.getItem(`opennovel-selected-${projectId}`);
      if (raw) {
        const saved = JSON.parse(raw) as { volume?: number; chapter?: number };
        if (typeof saved.volume === "number" && typeof saved.chapter === "number") {
          match = chapters.find(
            (c) => c.volume === saved.volume && c.chapter === saved.chapter
          );
        }
      }
    } catch (e) {
      /* 本地记录损坏则按默认章节处理 */
    }
    if (match) {
      handleChapterClick(match);
      return;
    }
    // 记录缺失或对应章节已删除：回退到排序最后的章节，而不是留空或默认第 1 章
    const sorted = [...chapters].sort((a, b) => a.volume - b.volume || a.chapter - b.chapter);
    const fallback = sorted[sorted.length - 1];
    if (fallback) handleChapterClick(fallback);
  }, [projectId, chapters, handleChapterClick]);

  const handleMouseDown = useCallback((side: "right") => (e: React.MouseEvent) => {
    e.preventDefault();
    setDragging(side);
  }, []);

  const handleMouseMove = useCallback((e: MouseEvent) => {
    if (!dragging) return;
    setRightWidth(Math.max(200, Math.min(600, window.innerWidth - e.clientX)));
  }, [dragging]);

  const handleMouseUp = useCallback(() => {
    setDragging(null);
  }, []);

  React.useEffect(() => {
    if (dragging) {
      window.addEventListener("mousemove", handleMouseMove);
      window.addEventListener("mouseup", handleMouseUp);
      document.body.style.cursor = "col-resize";
      document.body.style.userSelect = "none";
      return () => {
        window.removeEventListener("mousemove", handleMouseMove);
        window.removeEventListener("mouseup", handleMouseUp);
        document.body.style.cursor = "";
        document.body.style.userSelect = "";
      };
    }
  }, [dragging, handleMouseMove, handleMouseUp]);

  return (
    <div className="flex h-full flex-1 min-w-0 relative">
      {/* 章节列表已并入左侧目录栏（Sidebar） */}

      <main className="flex-1 flex flex-col overflow-x-auto overflow-y-hidden" style={{ minWidth: 320 }}>
        <div className="p-3 border-b space-y-2" style={{ borderColor: "var(--border)" }}>
          <div className="flex items-center gap-2 min-w-0">
            {/* 对齐原型 nbhd：第 N 章 · 标题 + 状态 tag + 字数 */}
            {selectedChapter ? (
              <>
                <span className="font-medium shrink-0" style={{ fontFamily: "var(--font-serif)" }}>
                  第 {selectedChapter.chapter} 章 · {selectedChapter.title}
                </span>
                <span
                  className="text-[11px] px-1.5 py-0.5 rounded font-medium shrink-0"
                  style={{
                    backgroundColor: "color-mix(in_srgb, var(--primary) 12%, transparent)",
                    color: "var(--primary)",
                  }}
                >
                  {selectedChapter.status === 'reviewed' ? "已审校"
                    : selectedChapter.status === 'empty' ? "待写"
                      : selectedChapter.word_count > 0 ? "初稿" : "待写"}
                </span>
                <span className="text-xs opacity-60 shrink-0">
                  {selectedChapter.word_count.toLocaleString()} 字
                </span>
                <ChapterStatusBar
                  projectId={projectId}
                  volume={selectedChapter.volume}
                  chapter={selectedChapter.chapter}
                />
              </>
            ) : (
              <span className="font-medium shrink-0" style={{ fontFamily: "var(--font-serif)" }}>
                选择章节
              </span>
            )}
          </div>

          <div className="flex items-center gap-1.5 flex-nowrap min-w-0 justify-end overflow-visible">
            <button
              onClick={openMaterials}
              className="px-3 py-1.5 text-sm rounded-lg border hover:bg-[var(--muted)] flex items-center gap-1 shrink-0"
              title="查看世界观 / 大纲 / 角色档案"
            >
              <FileText size={14} />
              设定档案
            </button>
            <div className="relative">
              <button
                onClick={() => setGenOpen(!genOpen)}
                className="px-3 py-1.5 text-sm rounded-lg border hover:bg-[var(--muted)] flex items-center gap-1 shrink-0 whitespace-nowrap"
              >
                <Sparkles size={14} />
                生成
              </button>
              {genOpen && (
                <div
                  className="absolute left-0 top-full mt-1 z-50 w-44 rounded-lg border shadow-lg bg-[var(--card)] overflow-hidden"
                  style={{ borderColor: "var(--border)" }}
                >
                  {([
                    ["世界观", "setting", "worldview"],
                    ["角色档案", "setting", "character"],
                    ["故事大纲", "setting", "outline"],
                    ["章节", "chapter", null],
                    ["批量章节", "batch", null],
                  ] as const).map(([label, dlg, kind]) => (
                    <button
                      key={label}
                      className="w-full text-left px-3 py-2 text-sm hover:bg-[var(--muted)]"
                      onClick={() => {
                        setGenDialog(dlg);
                        setGenKind((kind as any) || genKind);
                        setGenOpen(false);
                      }}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              )}
            </div>
            <button
              onClick={handleContinue}
              disabled={!selectedChapter || assistLoading || contentLoading}
              className="px-3 py-1.5 text-sm rounded-lg text-white font-medium hover:opacity-90 disabled:opacity-50 flex items-center gap-1 shrink-0"
              style={{ backgroundColor: "var(--primary)" }}
            >
              <PenLine size={14} />
              {assistLoading ? "生成中..." : "继续创作"}
            </button>
            <button
              onClick={handleStartReview}
              disabled={!selectedChapter || reviewLoading}
              className="px-3 py-1.5 text-sm rounded-lg border hover:bg-[var(--muted)] disabled:opacity-50 flex items-center gap-1 shrink-0"
              title="全面审校：通常需要 1–3 分钟"
            >
              <Sparkles size={14} />
              {reviewLoading ? `审核中 ${reviewElapsed}s` : "审校"}
            </button>
            <button
              onClick={openVersionsPanel}
              disabled={!selectedChapter}
              className="px-3 py-1.5 text-sm rounded-lg border hover:bg-[var(--muted)] disabled:opacity-50 flex items-center gap-1 shrink-0"
              title="版本历史 · 对比 · 采纳"
            >
              <GitCompareArrows size={14} />
              版本
            </button>
            <div className="relative">
              <button
                onClick={() => setToolMoreOpen(!toolMoreOpen)}
                className="px-2.5 py-1.5 text-sm rounded-lg border hover:bg-[var(--muted)] flex items-center gap-1 shrink-0"
                title="更多工具"
              >
                <MoreHorizontal size={15} />
                更多
              </button>
              {toolMoreOpen && (
                <div
                  className="absolute right-0 top-full mt-1 z-50 w-52 rounded-lg border shadow-lg bg-[var(--card)] overflow-hidden py-1"
                  style={{ borderColor: "var(--border)" }}
                >
                  <button onClick={() => { setToolMoreOpen(false); setIdeasOpen(true); setIdeasError(null); }} className="w-full flex items-center gap-2 px-3 py-2 text-sm hover:bg-[var(--muted)]">
                    <Lightbulb size={14} /> 灵感
                  </button>
                  <button onClick={() => { setToolMoreOpen(false); handleOpenQuotes(); }} className="w-full flex items-center gap-2 px-3 py-2 text-sm hover:bg-[var(--muted)]">
                    <Bookmark size={14} /> 金句
                  </button>
                  <button onClick={() => { setToolMoreOpen(false); handleOpenDashboard(); }} className="w-full flex items-center gap-2 px-3 py-2 text-sm hover:bg-[var(--muted)]">
                    <BarChart3 size={14} /> 看板
                  </button>
                  <button
                    onClick={() => { setToolMoreOpen(false); handleSpeak(); }}
                    disabled={!selectedChapter || !chapterContent}
                    className="w-full flex items-center gap-2 px-3 py-2 text-sm hover:bg-[var(--muted)] disabled:opacity-50"
                  >
                    {ttsPlaying ? <Square size={14} /> : <Volume2 size={14} />}
                    {ttsPlaying ? "停止朗读" : "朗读"}
                  </button>
                  <div className="flex items-center justify-between px-3 py-2 text-sm">
                    <span className="flex items-center gap-2"><Volume2 size={14} /> 音色</span>
                    <select
                      value={ttsRole}
                      onChange={(e) => setTtsRole(e.target.value as any)}
                      disabled={!selectedChapter || ttsPlaying}
                      className="px-1.5 py-1 text-xs rounded-lg border bg-transparent outline-none disabled:opacity-50"
                      style={{ borderColor: "var(--border)", color: "var(--foreground)" }}
                      onClick={(e) => e.stopPropagation()}
                    >
                      <option value="narration">旁白</option>
                      <option value="male">男主</option>
                      <option value="female">女主</option>
                    </select>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>

        {reviewError && (
          <div className="mx-4 mt-3 px-3 py-2 rounded-lg text-xs flex items-center gap-2" style={{ backgroundColor: "#fee2e2", color: "#dc2626" }}>
            <span>{reviewError}</span>
            <button onClick={() => setReviewError(null)} className="ml-auto underline shrink-0">关闭</button>
          </div>
        )}

        <div className="flex-1 overflow-y-auto p-4">
          {!selectedChapter ? (
            <div className="flex items-center justify-center h-full text-[var(--muted-foreground)]">
              <div className="text-center">
                <MessageSquare size={48} className="mx-auto mb-2 opacity-30" />
                <p className="text-sm">从左侧选择一个章节开始</p>
              </div>
            </div>
          ) : currentReview ? (
            <ReviewPanel
              review={currentReview}
              onApply={(issue) => handleApplySuggestion(issue)}
              onDismiss={() => setCurrentReview(null)}
            />
          ) : assistError ? (
            <div className="flex items-start gap-2 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg p-3">
              <span className="text-sm text-red-700 dark:text-red-300">{assistError}</span>
              <button
                onClick={() => setAssistError(null)}
                className="ml-auto text-xs text-red-500 hover:underline"
              >
                关闭
              </button>
            </div>
          ) : assistResult ? (
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium">
                  {assistResult.mode === "continue" ? "续写结果" : "润色结果"}
                </span>
                <div className="flex gap-2">
                  <button
                    onClick={handleApplyAssist}
                    className="px-3 py-1.5 text-xs rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] hover:opacity-90"
                  >
                    {assistResult.mode === "continue" ? "插入文末" : "替换选中"}
                  </button>
                  <button
                    onClick={() => { setAssistResult(null); setAssistSelection(""); }}
                    className="px-3 py-1.5 text-xs rounded-lg border hover:bg-[var(--muted)]"
                  >
                    放弃
                  </button>
                </div>
              </div>
              <div className="whitespace-pre-wrap text-sm leading-relaxed bg-[var(--muted)] p-4 rounded-lg">
                {assistResult.text}
              </div>
              <p className="text-xs text-[var(--muted-foreground)]">
                共 {assistResult.text.length} 字，应用后将保存为新版本
                {assistResult.saved && <span style={{ color: "#059669", marginLeft: 8 }}>✓ 已存入章节审校记录</span>}
              </p>
            </div>
          ) : contentLoading ? (
            <div className="flex items-center justify-center h-full">
              <div className="animate-spin w-6 h-6 border-2 border-[var(--primary)] border-t-transparent rounded-full" />
            </div>
          ) : selectedChapter ? (
            <div className="flex flex-col max-w-3xl mx-auto w-full px-10 py-6 h-full">
              <textarea
                ref={textareaRef}
                value={chapterContent}
                onChange={(e) => handleEditorChange(e.target.value)}
                onMouseUp={handleTextSelection}
                onKeyUp={handleTextSelection}
                onBlur={() => setTimeout(() => setSelToolbar(null), 200)}
                spellCheck={false}
                placeholder="在这里直接编辑章节正文…"
                className="w-full flex-1 resize-none outline-none rounded-lg paper-card shadow-md text-[15px] leading-[2.05] p-6"
                style={{ backgroundColor: "var(--card)", color: "var(--foreground)", border: "1px solid var(--border)" }}
              />
              <div className="mt-2.5 flex items-center gap-2 text-xs pb-4" style={{ color: "var(--muted-foreground)" }}>
                <span
                  className="px-1.5 py-0.5 rounded text-[11px]"
                  style={editorDirty
                    ? { backgroundColor: "#fef3c7", color: "#b45309" }
                    : { backgroundColor: "color-mix(in srgb, #059669 10%, transparent)", color: "#059669" }}
                >
                  {editorDirty ? "未保存" : "已保存"}
                </span>
                <span>输入停顿 2s 自动保存{lastSavedAt ? ` · 最近保存 ${fmtClock(lastSavedAt)}` : ""}</span>
                <span className="px-1.5 py-0.5 rounded text-[11px] font-medium" style={{ backgroundColor: "color-mix(in srgb, var(--primary) 10%, transparent)", color: "var(--primary)" }}>
                  {countEffectiveChars(chapterContent || "").toLocaleString()} 字
                </span>
                <span className="ml-auto">本章修改可被章节对话引用</span>
              </div>
            </div>
          ) : (
            <div className="text-center py-8 text-[var(--muted-foreground)]">
              <p className="text-sm">选择章节后内容将在此显示</p>
              <p className="text-xs mt-1">点击「AI审核」开始章节审核</p>
              <p className="text-xs">或使用右侧对话与AI讨论章节内容</p>
            </div>
          )}
        </div>
        {ideasOpen && (
          <div className="fixed inset-0 bg-black/50 z-40 flex items-center justify-center" onClick={() => setIdeasOpen(false)}>
            <div
              className="w-[560px] max-w-[90vw] max-h-[70vh] overflow-y-auto rounded-xl shadow-2xl p-5 border"
              style={{ backgroundColor: "var(--card)", borderColor: "var(--border)" }}
              onClick={(e) => e.stopPropagation()}
            >
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2">
                  <Lightbulb size={18} style={{ color: "var(--primary)" }} />
                  <span className="font-semibold" style={{ color: "var(--foreground)" }}>AI 灵感卡片</span>
                  {ideasSource === "fallback" && (
                    <span className="text-[10px] px-1.5 py-0.5 rounded bg-amber-100 dark:bg-amber-900/30 text-amber-600 dark:text-amber-400">预设灵感</span>
                  )}
                </div>
                <button onClick={() => setIdeasOpen(false)} className="p-1 rounded hover:bg-[var(--muted)]" style={{ color: "var(--muted-foreground)" }}>✕</button>
              </div>
              <div className="flex items-center gap-2 mb-3">
                <button
                  onClick={handleGenerateIdeas}
                  disabled={ideasLoading}
                  className="px-3 py-1.5 text-sm rounded-lg text-white font-medium transition-colors hover:opacity-90 disabled:opacity-50 flex items-center gap-1"
                  style={{ backgroundColor: "var(--primary)" }}
                >
                  {ideasLoading ? "生成中..." : "生成灵感"}
                </button>
                <span className="text-xs" style={{ color: "var(--muted-foreground)" }}>
                  基于实时热门题材，由「世建」Agent 生成
                </span>
              </div>
              {ideasError && (
                <div className="text-sm mb-2 p-2 rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800" style={{ color: "var(--foreground)" }}>{ideasError}</div>
              )}
              {marketTrends.length > 0 && (
                <div className="mb-3 p-2 rounded-lg bg-amber-50 dark:bg-amber-900/20 border border-amber-200 dark:border-amber-800 text-xs">
                  <div className="font-medium mb-1 text-amber-700 dark:text-amber-300">当前热门题材</div>
                  {marketTrends.map((t, i) => (
                    <div key={i} className="text-amber-700 dark:text-amber-300">· {t}</div>
                  ))}
                </div>
              )}
              <div className="space-y-2">
                {ideas.map((idea, i) => (
                  <div key={i} className="p-3 rounded-lg border" style={{ borderColor: "var(--border)", backgroundColor: "var(--muted)" }}>
                    <div className="text-sm leading-relaxed whitespace-pre-wrap" style={{ color: "var(--foreground)" }}>{idea}</div>
                    <div className="flex gap-2 mt-2">
                      <button
                        onClick={() => handleInsertIdea(idea)}
                        className="text-xs px-2 py-1 rounded-lg text-white hover:opacity-90"
                        style={{ backgroundColor: "var(--primary)" }}
                      >插入文末</button>
                      <button
                        onClick={() => handleCollectIdea(idea)}
                        className="text-xs px-2 py-1 rounded-lg border hover:bg-[var(--muted)]"
                        style={{ borderColor: "var(--border)", color: "var(--foreground)" }}
                      >收藏</button>
                    </div>
                  </div>
                ))}
                {!ideasLoading && ideas.length === 0 && !ideasError && (
                  <p className="text-sm text-center py-4" style={{ color: "var(--muted-foreground)" }}>点击「生成灵感」获取创作点子</p>
                )}
              </div>
            </div>
          </div>
        )}
        {showVersionsPanel && (
          <div className="fixed inset-0 bg-black/50 z-40 flex items-center justify-center" onClick={() => setShowVersionsPanel(false)}>
            <div
              className="w-[760px] max-w-[92vw] max-h-[80vh] overflow-y-auto rounded-xl shadow-2xl p-5 border"
              style={{ backgroundColor: "var(--card)", borderColor: "var(--border)" }}
              onClick={(e) => e.stopPropagation()}
            >
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2">
                  <GitCompareArrows size={18} style={{ color: "var(--primary)" }} />
                  <span className="font-semibold" style={{ color: "var(--foreground)" }}>
                    版本对比 · {selectedChapter ? `卷${selectedChapter.volume} 第${selectedChapter.chapter}章` : ""}
                  </span>
                </div>
                <button onClick={() => setShowVersionsPanel(false)} className="p-1 rounded hover:bg-[var(--muted)]" style={{ color: "var(--muted-foreground)" }}>✕</button>
              </div>

              {vMsg && (
                <div className="text-sm mb-2 p-2 rounded-lg bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800" style={{ color: "var(--foreground)" }}>
                  {vMsg}
                </div>
              )}

              {vLoading ? (
                <p className="text-sm py-6 text-center" style={{ color: "var(--muted-foreground)" }}>版本加载中...</p>
              ) : versionsList.length === 0 ? (
                <p className="text-sm py-6 text-center" style={{ color: "var(--muted-foreground)" }}>
                  暂无版本记录（编辑保存 / 写入章节 / 采纳建议 / 恢复时会自动备份；同一章节 5 分钟内的连续保存合并为一个版本）
                </p>
              ) : (
                <>
                  <p className="text-xs mb-2" style={{ color: "var(--muted-foreground)" }}>
                    选择两个版本（先点「基础」再点「对照」）后可对比；任一行可点击「采纳」把该版本写回正文（当前正文自动备份）
                  </p>
                  <div className="space-y-1.5 max-h-[220px] overflow-y-auto mb-3">
                    {(versionsList as Array<Record<string, unknown>>).map((v: any) => (
                      <div key={v.version_id} className="flex items-center gap-2 text-xs p-2 rounded-lg border"
                        style={{ borderColor: "var(--border)", backgroundColor: "var(--muted)" }}>
                        <span className="font-mono">{v.version_id}</span>
                        <span style={{ color: "var(--muted-foreground)" }}>
                          {v.word_count} 字{v.is_backup ? " · 备份" : ""} · {(v.created_at || "").toString().slice(0, 19).replace("T", " ")}
                        </span>
                        <div className="ml-auto flex gap-1">
                          <button
                            onClick={() => { setFromSel(v.version_id); setVDiff(null); }}
                            className="px-2 py-0.5 rounded border text-[11px] hover:bg-[var(--muted)]"
                            style={{ borderColor: fromSel === v.version_id ? "var(--primary)" : "var(--border)", color: fromSel === v.version_id ? "var(--primary)" : "var(--foreground)" }}
                          >基础</button>
                          <button
                            onClick={() => { setToSel(v.version_id); setVDiff(null); }}
                            className="px-2 py-0.5 rounded border text-[11px] hover:bg-[var(--muted)]"
                            style={{ borderColor: toSel === v.version_id ? "#22c55e" : "var(--border)", color: toSel === v.version_id ? "#16a34a" : "var(--foreground)" }}
                          >对照</button>
                          <button
                            onClick={() => adoptVersion(v.version_id)}
                            className="px-2 py-0.5 rounded text-[11px] text-white hover:opacity-90"
                            style={{ backgroundColor: "var(--primary)" }}
                          >采纳</button>
                        </div>
                      </div>
                    ))}
                  </div>

                  <div className="flex items-center gap-2 mb-3">
                    <button
                      onClick={compareInPanel}
                      disabled={!fromSel || !toSel || fromSel === toSel}
                      className="px-3 py-1.5 text-sm rounded-lg text-white font-medium hover:opacity-90 disabled:opacity-40 flex items-center gap-1"
                      style={{ backgroundColor: "var(--primary)" }}
                    >
                      {vDiffLoading ? "对比中..." : "对比版本"}
                    </button>
                    {vDiffStats && (
                      <span className="text-xs" style={{ color: "var(--muted-foreground)" }}>
                        <span style={{ color: "#16a34a" }}>+{vDiffStats.added} 新增</span>
                        <span style={{ color: "#dc2626", marginLeft: 6 }}>−{vDiffStats.removed} 删除</span>
                        <span style={{ marginLeft: 6 }}>{vDiffStats.same} 相同</span>
                      </span>
                    )}
                  </div>

                  {vDiff && (
                    <div className="rounded-lg border overflow-auto max-h-[300px] text-xs leading-relaxed"
                      style={{ borderColor: "var(--border)", backgroundColor: "var(--muted)" }}>
                      {vDiff.map((d, i) => (
                        <div key={i} className="px-3 py-0.5 whitespace-pre-wrap font-mono"
                          style={{
                            backgroundColor: d.type === "added" ? "rgba(34,197,94,0.12)" : d.type === "removed" ? "rgba(239,68,68,0.10)" : "transparent",
                            color: d.type === "added" ? "#16a34a" : d.type === "removed" ? "#dc2626" : "var(--foreground)",
                            borderLeft: d.type === "added" ? "3px solid #22c55e" : d.type === "removed" ? "3px solid #ef4444" : "3px solid transparent",
                          }}
                        >
                          <span style={{ color: "var(--muted-foreground)", marginRight: 6, userSelect: "none" }}>{d.type === "added" ? "+" : d.type === "removed" ? "−" : " "}</span>
                          {d.line || "␣"}
                        </div>
                      ))}
                    </div>
                  )}
                </>
              )}
            </div>
          </div>
        )}
        {quoteOpen && (
          <div className="fixed inset-0 bg-black/50 z-40 flex items-center justify-center" onClick={() => setQuoteOpen(false)}>
            <div
              className="w-[560px] max-w-[90vw] max-h-[70vh] overflow-y-auto rounded-xl shadow-2xl p-5 border"
              style={{ backgroundColor: "var(--card)", borderColor: "var(--border)" }}
              onClick={(e) => e.stopPropagation()}
            >
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2">
                  <Bookmark size={18} style={{ color: "var(--primary)" }} />
                  <span className="font-semibold" style={{ color: "var(--foreground)" }}>金句收藏（{quotes.length}）</span>
                </div>
                <button onClick={() => setQuoteOpen(false)} className="p-1 rounded hover:bg-[var(--muted)]" style={{ color: "var(--muted-foreground)" }}>✕</button>
              </div>
              {quoteMsg && (
                <div className="text-sm mb-2 p-2 rounded-lg bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800" style={{ color: "var(--foreground)" }}>{quoteMsg}</div>
              )}
              {quotesLoading ? (
                <p className="text-sm text-center py-4" style={{ color: "var(--muted-foreground)" }}>加载中...</p>
              ) : quotes.length === 0 ? (
                <p className="text-sm text-center py-4" style={{ color: "var(--muted-foreground)" }}>暂无收藏。在正文中选中句子后点击「收藏选中」。</p>
              ) : (
                <div className="space-y-2">
                  {quotes.map((q) => (
                    <div key={q.id} className="p-3 rounded-lg border" style={{ borderColor: "var(--border)", backgroundColor: "var(--muted)" }}>
                      <div className="text-sm leading-relaxed whitespace-pre-wrap" style={{ color: "var(--foreground)" }}>{q.text}</div>
                      <div className="flex items-center justify-between mt-2">
                        <span className="text-xs" style={{ color: "var(--muted-foreground)" }}>
                          {q.source}{q.created_at ? ` · ${q.created_at.slice(0, 10)}` : ""}
                        </span>
                        <button onClick={() => handleDeleteQuote(q.id)} className="text-xs flex items-center gap-1 hover:underline" style={{ color: "#ef4444" }}>
                          <Trash2 size={12} /> 删除
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
        {dashboardOpen && (
          <div className="fixed inset-0 bg-black/50 z-40 flex items-center justify-center" onClick={() => setDashboardOpen(false)}>
            <div
              className="w-[680px] max-w-[92vw] max-h-[78vh] overflow-y-auto rounded-xl shadow-2xl p-5 border"
              style={{ backgroundColor: "var(--card)", borderColor: "var(--border)" }}
              onClick={(e) => e.stopPropagation()}
            >
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2">
                  <LayoutDashboard size={18} style={{ color: "var(--primary)" }} />
                  <span className="font-semibold" style={{ color: "var(--foreground)" }}>创作数据看板</span>
                </div>
                <button onClick={() => setDashboardOpen(false)} className="p-1 rounded hover:bg-[var(--muted)]" style={{ color: "var(--muted-foreground)" }}>✕</button>
              </div>
              {dashboardLoading && !dashboard ? (
                <p className="text-sm text-center py-8" style={{ color: "var(--muted-foreground)" }}>加载中...</p>
              ) : dashboard ? (
                <div className="space-y-5">
                  {/* 统计卡片 */}
                  <div className="grid grid-cols-3 gap-3">
                    <div className="p-3 rounded-lg border text-center" style={{ borderColor: "var(--border)", backgroundColor: "var(--muted)" }}>
                      <div className="text-2xl font-bold" style={{ color: "var(--primary)" }}>{dashboard.total_words?.toLocaleString()}</div>
                      <div className="text-xs mt-1" style={{ color: "var(--muted-foreground)" }}>总字数</div>
                    </div>
                    <div className="p-3 rounded-lg border text-center" style={{ borderColor: "var(--border)", backgroundColor: "var(--muted)" }}>
                      <div className="text-2xl font-bold" style={{ color: "#10b981" }}>{dashboard.total_chapters}</div>
                      <div className="text-xs mt-1" style={{ color: "var(--muted-foreground)" }}>章节数</div>
                    </div>
                    <div className="p-3 rounded-lg border text-center" style={{ borderColor: "var(--border)", backgroundColor: "var(--muted)" }}>
                      <div className="text-2xl font-bold" style={{ color: "#f59e0b" }}>{dashboard.total_quotes}</div>
                      <div className="text-xs mt-1" style={{ color: "var(--muted-foreground)" }}>金句收藏</div>
                    </div>
                  </div>

                  {/* 每章字数 */}
                  <div>
                    <div className="text-sm font-medium mb-2" style={{ color: "var(--foreground)" }}>各章字数</div>
                    <div className="space-y-1.5">
                      {(dashboard.chapters || []).map((c: any, idx: number) => {
                        const max = Math.max(...(dashboard.chapters || []).map((x: any) => x.words || 0), 1);
                        const pct = Math.max(4, Math.round(((c.words || 0) / max) * 100));
                        return (
                          <div key={idx} className="flex items-center gap-2">
                            <span className="text-xs w-24 flex-shrink-0 truncate" style={{ color: "var(--muted-foreground)" }}>第{c.volume}卷 第{c.chapter}章</span>
                            <div className="flex-1 h-3 rounded bg-[var(--muted)] overflow-hidden">
                              <div className="h-full rounded" style={{ width: `${pct}%`, backgroundColor: "var(--primary)", opacity: 0.85 }} />
                            </div>
                            <span className="text-xs w-16 text-right flex-shrink-0" style={{ color: "var(--muted-foreground)" }}>{c.words?.toLocaleString()}字</span>
                          </div>
                        );
                      })}
                    </div>
                  </div>

                  {/* 更新日历（近 30 天） */}
                  <div>
                    <div className="text-sm font-medium mb-2" style={{ color: "var(--foreground)" }}>近 {dashboard.recent_days || 0} 天更新</div>
                    <div className="flex flex-wrap gap-1.5">
                      {(dashboard.calendar || []).map((d: any, idx: number) => {
                        const max = Math.max(...(dashboard.calendar || []).map((x: any) => x.words || 0), 1);
                        const alpha = Math.max(0.12, Math.min(0.95, ((d.words || 0) / max) * 0.9 + 0.1));
                        return (
                          <div
                            key={idx}
                            title={`${d.date} · ${d.chapters} 章 · ${d.words?.toLocaleString()} 字`}
                            className="w-7 h-7 rounded flex items-center justify-center text-[10px] font-medium cursor-default"
                            style={{ backgroundColor: `rgba(16, 185, 129, ${alpha})`, color: alpha > 0.5 ? "#fff" : "#064e3b" }}
                          >
                            {Number(d.date.slice(8, 10))}
                          </div>
                        );
                      })}
                    </div>
                    <p className="text-xs mt-1" style={{ color: "var(--muted-foreground)" }}>颜色越深表示当天写作字数越多</p>
                  </div>
                </div>
              ) : (
                <p className="text-sm text-center py-8" style={{ color: "var(--muted-foreground)" }}>暂无数据</p>
              )}
            </div>
          </div>
        )}
      </main>

      <div
        className="w-1 cursor-col-resize flex-shrink-0 hover:bg-[var(--ring)] active:bg-[var(--ring)] transition-colors"
        onMouseDown={handleMouseDown("right")}
      />

      <aside
        className={`border-l flex flex-col flex-shrink-0 ${narrowViewport ? "absolute right-0 top-0 h-full z-30 shadow-xl" : ""}`}
        style={{ borderColor: "var(--border)", backgroundColor: "var(--card)", width: rightPanelCollapsed ? 40 : `min(${rightWidth}px, 38%)` }}
      >
        <div className="flex items-center border-b" style={{ borderColor: "var(--border)" }}>
          {!rightPanelCollapsed && (
            <div className="flex">
              <button
                onClick={() => setActiveTab("chapter")}
                className={`px-3 py-2 text-sm transition-colors ${
                  activeTab === "chapter" ? "bg-[color-mix(in_srgb,var(--primary)_10%,transparent)] font-medium" : ""
                }`}
              >
                章节对话
              </button>
              <button
                onClick={() => setActiveTab("team")}
                className={`px-3 py-2 text-sm transition-colors ${
                  activeTab === "team" ? "bg-[color-mix(in_srgb,var(--primary)_10%,transparent)] font-medium" : ""
                }`}
              >
                团队对话
              </button>
            </div>
          )}
          <button
            onClick={() => {
              const next = !rightPanelCollapsed;
              setRightPanelCollapsed(next);
              // 展开右栏时通知工具面板收起，避免两个右侧浮层叠压
              if (!next) window.dispatchEvent(new CustomEvent("novel:right-panel-opened"));
            }}
            className="ml-auto p-2 hover:bg-[var(--muted)]"
          >
            {rightPanelCollapsed ? "‹" : "›"}
          </button>
        </div>

        {rightPanelCollapsed && (
          <button
            onClick={() => {
              setRightPanelCollapsed(false);
              window.dispatchEvent(new CustomEvent("novel:right-panel-opened"));
            }}
            className="flex-1 flex items-center justify-center text-sm hover:bg-[var(--muted)]"
            style={{ writingMode: "vertical-rl", letterSpacing: "0.35em", color: "var(--muted-foreground)" }}
            title="展开对话栏"
          >
            对话
          </button>
        )}
        {!rightPanelCollapsed && (
          <>
            <div className="flex-1 overflow-y-auto p-3">
              {activeTab === "chapter" ? (
                <>
                  {/* v1.54：上下文注入横幅（对齐原型 ncinj「上下文已注入」） */}
                  {selectedChapter && (
                    <div
                      className="mb-2 px-2.5 py-1.5 rounded-lg border text-[11px]"
                      style={{ borderColor: "var(--border)", backgroundColor: "var(--muted)" }}
                    >
                      <span style={{ color: "var(--foreground)" }}>
                        上下文已注入：第 {selectedChapter.chapter} 章「{selectedChapter.title}」草稿 + 大纲 + 设定库
                      </span>
                    </div>
                  )}
                  {/* v1.53：编辑审校组（对齐原型 nchat） */}
                  <div className="flex items-center gap-1.5 mb-2 flex-wrap">
                    <span className="text-[11px] font-bold px-1.5 py-0.5 rounded" style={{ backgroundColor: "color-mix(in_srgb, var(--primary) 12%, transparent)", color: "var(--primary)" }}>编辑审校组</span>
                    {["单章调整", "润色", "查重", "统计"].map((s) => (
                      <span key={s} className="text-[11px] px-1.5 py-0.5 rounded-full border" style={{ borderColor: "var(--border)", backgroundColor: "var(--muted)" }}>{s}</span>
                    ))}
                  </div>
                  <p className="text-[11px] mb-2" style={{ color: "var(--muted-foreground)" }}>默认启用；批量 / 规划 / 发布默认关闭，可手动开启</p>
                  <ChapterChatView
                    messages={externalChatMessages || []}
                    loading={loading}
                    elapsed={waitElapsed}
                    loadingLabel={chatLoading ? "AI 正在回复" : "审校进行中"}
                  />
                </>
              ) : (
                <TeamChatView
                  messages={teamMessagesLocal}
                  loading={loading}
                  elapsed={waitElapsed}
                  loadingLabel={chatLoading ? "AI 正在回复" : "处理中"}
                />
              )}
            </div>

            <div className="p-3 border-t" style={{ borderColor: "var(--border)" }}>
              {activeTab === "chapter" ? (
                <>
                  <div className="flex gap-1.5">
                    {/* 对齐原型 composer：模型选择（自动调度） */}
                    <div className="relative flex-shrink-0">
                      <button
                        onClick={() => setChatModelOpen(!chatModelOpen)}
                        className="px-2 py-2 text-xs rounded-lg border flex items-center gap-1 hover:bg-[var(--muted)]"
                        style={{ borderColor: "var(--border)" }}
                        title="对话模型"
                      >
                        {chatModel}
                        <svg width="10" height="10" viewBox="0 0 256 256" fill="currentColor" className="opacity-60"><path d="M213.66,101.66a8,8,0,0,1-11.32,0L128,27.31,53.66,101.66a8,8,0,0,1-11.32-11.32l80-80a8,8,0,0,1,11.32,0l80,80A8,8,0,0,1,213.66,101.66Zm0,53.32-80,80a8,8,0,0,1-11.32,0l-80-80a8,8,0,0,1,11.32-11.32L128,228.69l74.34-74.35a8,8,0,0,1,11.32,11.32Z"/></svg>
                      </button>
                      {chatModelOpen && (
                        <div
                          className="absolute bottom-full left-0 mb-1 z-50 w-44 rounded-lg border shadow-lg bg-[var(--card)] overflow-hidden py-1"
                          style={{ borderColor: "var(--border)" }}
                        >
                          {["自动调度", "DeepSeek-V3", "DeepSeek-R1", "GPT-4o", "Gemini-2.5 Flash"].map((m) => (
                            <button
                              key={m}
                              onClick={() => { setChatModel(m); setChatModelOpen(false); }}
                              className="w-full text-left px-3 py-2 text-sm hover:bg-[var(--muted)]"
                            >
                              {m}
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                    {/* ✦ 能力：技能 / 插件 / MCP（对齐原型 skBtn2 + skPanelNovel） */}
                    <button
                      onClick={() => setShowChatSkills(!showChatSkills)}
                      className={`px-2 py-2 rounded-lg border flex-shrink-0 hover:bg-[var(--muted)] ${showChatSkills ? "bg-[color-mix(in_srgb,var(--primary)_10%,transparent)]" : ""}`}
                      style={{ borderColor: "var(--border)" }}
                      title="能力：技能 / 插件 / MCP"
                    >
                      ✦
                    </button>
                    <input
                      type="text"
                      value={chatInput}
                      onChange={(e) => setChatInput(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" && !e.shiftKey) {
                          e.preventDefault();
                          handleSendChat();
                        }
                      }}
                      placeholder={selectedChapter ? "在章节中对话：调整内容 / 续写 / 提问…" : "先选择章节"}
                      disabled={!selectedChapter || loading}
                      className="flex-1 px-3 py-2 text-sm rounded-lg border focus:outline-none focus:ring-2 focus:ring-[var(--ring)]"
                    />
                    <button
                      onClick={handleSendChat}
                      disabled={!chatInput.trim() || !selectedChapter || loading}
                      className="px-3 py-2 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] hover:opacity-90 disabled:opacity-50"
                    >
                      <Send size={16} />
                    </button>
                  </div>
                  {showChatSkills && (
                    <div className="mt-2 p-2 rounded-lg border" style={{ borderColor: "var(--border)" }}>
                      <p className="text-[11px] mb-1.5" style={{ color: "var(--muted-foreground)" }}>章节对话默认启用「编辑审校组」（单章调整 / 润色 / 查重 / 统计）；批量、规划与发布类默认关闭，可手动开启</p>
                      <div className="mb-1.5">
                        <b className="text-[11px]">技能</b>
                        <div className="flex flex-wrap gap-1 mt-1">
                          {["叙事引擎", "书籍规划", "章节管理", "敏感词查重", "伏笔管理", "灵感策划"].map((s) => (
                            <button
                              key={s}
                              onClick={() => setSkillChips((p) => ({ ...p, [s]: !p[s] }))}
                              className={`text-[11px] px-2 py-0.5 rounded-full border ${skillChips[s] ? "bg-[color-mix(in_srgb,var(--primary)_12%,transparent)]" : "opacity-60"}`}
                              style={{ borderColor: "var(--border)" }}
                            >
                              {s}
                            </button>
                          ))}
                        </div>
                      </div>
                      <div className="mb-1.5">
                        <b className="text-[11px]">插件</b>
                        <div className="flex flex-wrap gap-1 mt-1">
                          {["灵感宝库", "平台发布", "定时发布"].map((s) => (
                            <button
                              key={s}
                              onClick={() => setSkillChips((p) => ({ ...p, [s]: !p[s] }))}
                              className={`text-[11px] px-2 py-0.5 rounded-full border ${skillChips[s] ? "bg-[color-mix(in_srgb,var(--primary)_12%,transparent)]" : "opacity-60"}`}
                              style={{ borderColor: "var(--border)" }}
                            >
                              {s}
                            </button>
                          ))}
                        </div>
                      </div>
                      <div>
                        <b className="text-[11px]">MCP</b>
                        <div className="flex flex-wrap gap-1 mt-1">
                          {["设定库查询", "章节统计"].map((s) => (
                            <button
                              key={s}
                              onClick={() => setSkillChips((p) => ({ ...p, [s]: !p[s] }))}
                              className={`text-[11px] px-2 py-0.5 rounded-full border ${skillChips[s] ? "bg-[color-mix(in_srgb,var(--primary)_12%,transparent)]" : "opacity-60"}`}
                              style={{ borderColor: "var(--border)" }}
                            >
                              {s}
                            </button>
                          ))}
                        </div>
                      </div>
                    </div>
                  )}
                </>
              ) : (
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={teamInput}
                    onChange={(e) => setTeamInput(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" && !e.shiftKey) {
                        e.preventDefault();
                        handleSendTeamMessage();
                      }
                    }}
                    placeholder="团队消息..."
                    disabled={loading}
                    className="flex-1 px-3 py-2 text-sm rounded-lg border focus:outline-none focus:ring-2 focus:ring-[var(--ring)]"
                  />
                  <button
                    onClick={handleSendTeamMessage}
                    disabled={!teamInput.trim() || loading}
                    className="px-3 py-2 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] hover:opacity-90 disabled:opacity-50"
                  >
                    <Send size={16} />
                  </button>
                </div>
              )}
            </div>
          </>
        )}
      </aside>

      {/* v1.46：生成设定 / 大纲 / 章节 / 批量章节 弹窗 */}
      {genDialog && (
        <div className="fixed inset-0 z-[70] flex items-center justify-center bg-black/40" onClick={() => { if (!genLoading) setGenDialog(null); }}>
          <div
            className="w-[420px] rounded-xl border shadow-xl p-5 bg-[var(--card)]"
            style={{ borderColor: "var(--border)" }}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-medium">
                {genDialog === "setting"
                  ? `生成${genKind === "worldview" ? "世界观" : genKind === "character" ? "角色档案" : "故事大纲"}`
                  : genDialog === "chapter" ? "生成章节" : "批量生成章节"}
              </h3>
              <button onClick={() => setGenDialog(null)} className="opacity-60 hover:opacity-100">
                <X size={16} />
              </button>
            </div>

            {genDialog === "setting" && (
              <div className="space-y-2">
                <div className="flex gap-2">
                  {(["worldview", "character", "outline"] as const).map((k) => (
                    <button
                      key={k}
                      onClick={() => setGenKind(k)}
                      className={`flex-1 px-2 py-1.5 text-xs rounded-lg border ${genKind === k ? "bg-[var(--primary)] text-[var(--primary-foreground)]" : "hover:bg-[var(--muted)]"}`}
                    >
                      {k === "worldview" ? "世界观" : k === "character" ? "角色档案" : "故事大纲"}
                    </button>
                  ))}
                </div>
                <p className="text-xs opacity-60">
                  由伙伴「墨渊」真实生成并落盘到项目设定库（设定库/世界观.md · 角色.md · 大纲.md），后续章节生成自动注入遵循。
                </p>
              </div>
            )}

            {genDialog === "chapter" && (
              <div className="space-y-3">
                <div className="flex gap-3">
                  <label className="flex-1 text-xs">
                    卷
                    <input type="number" min={1} value={genVolume} onChange={(e) => setGenVolume(Math.max(1, +e.target.value || 1))} className="mt-1 w-full px-2 py-1.5 text-sm rounded-lg border" />
                  </label>
                  <label className="flex-1 text-xs">
                    章
                    <input type="number" min={1} value={genChapter} onChange={(e) => setGenChapter(Math.max(1, +e.target.value || 1))} className="mt-1 w-full px-2 py-1.5 text-sm rounded-lg border" />
                  </label>
                </div>
                <label className="block text-xs">
                  情节要求（可选）
                  <textarea
                    value={genInstruction}
                    onChange={(e) => setGenInstruction(e.target.value)}
                    rows={3}
                    placeholder="如：承接上一章，主角踏上驿道远行，遇到问路宗弟子，首次凝练路印"
                    className="mt-1 w-full px-2 py-1.5 text-sm rounded-lg border resize-none"
                  />
                </label>
                <p className="text-xs opacity-60">由伙伴「青鸾」生成并写入章节（旧版自动备份可回滚）；设定库与上一章前文自动注入。</p>
              </div>
            )}

            {genDialog === "batch" && (
              <div className="space-y-3">
                <div className="flex gap-3">
                  <label className="flex-1 text-xs">
                    卷
                    <input type="number" min={1} value={genVolume} onChange={(e) => setGenVolume(Math.max(1, +e.target.value || 1))} className="mt-1 w-full px-2 py-1.5 text-sm rounded-lg border" />
                  </label>
                  <label className="flex-1 text-xs">
                    起始章
                    <input type="number" min={1} value={genStart} onChange={(e) => setGenStart(Math.max(1, +e.target.value || 1))} className="mt-1 w-full px-2 py-1.5 text-sm rounded-lg border" />
                  </label>
                  <label className="flex-1 text-xs">
                    数量（≤10）
                    <input type="number" min={1} max={10} value={genCount} onChange={(e) => setGenCount(Math.min(10, Math.max(1, +e.target.value || 1)))} className="mt-1 w-full px-2 py-1.5 text-sm rounded-lg border" />
                  </label>
                </div>
                <label className="block text-xs">
                  情节要求（可选，各章通用）
                  <textarea
                    value={genInstruction}
                    onChange={(e) => setGenInstruction(e.target.value)}
                    rows={3}
                    placeholder="如：主角沿驿道西行，途中结识问路宗弟子，逐步揭开身世"
                    className="mt-1 w-full px-2 py-1.5 text-sm rounded-lg border resize-none"
                  />
                </label>
                <p className="text-xs opacity-60">逐章生成（每章约 800 字），每章衔接上一章结尾并注入设定库；已存在的章节自动备份可回滚。</p>
              </div>
            )}

            {genMsg && (
              <p className="mt-3 text-xs rounded-lg p-2 break-all" style={{ background: "var(--muted)" }}>
                {genMsg}
              </p>
            )}

            {genLoading && (
              <p className="mt-3 text-xs opacity-60 flex items-center gap-2">
                <span className="inline-block w-3 h-3 rounded-full border-2 border-[var(--primary)] border-t-transparent animate-spin" />
                正在生成，首次约需 30~60 秒，请勿关闭弹窗…
              </p>
            )}

            <div className="mt-4 flex justify-end gap-2">
              <button
                onClick={() => setGenDialog(null)}
                disabled={genLoading}
                className="px-3 py-1.5 text-sm rounded-lg border hover:bg-[var(--muted)] disabled:opacity-50"
              >
                取消
              </button>
              <button
                onClick={runGen}
                disabled={genLoading}
                className="px-3 py-1.5 text-sm rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] hover:opacity-90 disabled:opacity-50"
              >
                {genLoading ? "生成中..." : "开始生成"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 设定档案面板：集中查看各创作阶段生成内容 */}
      {materialsOpen && (
        <div
          onClick={() => setMaterialsOpen(false)}
          className="fixed inset-0 z-50 flex items-center justify-center p-6"
          style={{ backgroundColor: "rgba(0,0,0,.45)", backdropFilter: "blur(2px)" }}
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="rounded-xl shadow-2xl border flex flex-col"
            style={{ backgroundColor: "var(--card)", borderColor: "var(--border)", width: 780, maxWidth: "92vw", height: "82vh" }}
          >
            <div className="flex items-center px-5 py-4 border-b shrink-0" style={{ borderColor: "var(--border)" }}>
              <h3 className="text-base font-semibold" style={{ color: "var(--foreground)", fontFamily: "var(--font-serif)" }}>设定档案</h3>
              <span className="ml-2 text-xs" style={{ color: "var(--muted-foreground)" }}>各创作阶段生成的内容（世界观 / 大纲 / 角色）</span>
              {!materialsEdit && (
                <button
                  onClick={startMaterialsEdit}
                  disabled={materialsLoading || (materialsTab !== 'worldview' && materialsTab !== 'outline' && (!materials?.characters || materials.characters.length !== 1))}
                  className="ml-auto px-2.5 py-1 text-xs rounded-lg border hover:bg-[var(--muted)] disabled:opacity-40"
                  title={materialsTab === 'character' && materials?.characters && materials.characters.length > 1 ? '多角色档案暂不支持面板编辑，可在对话中说「修改角色设定：…」' : '修改当前设定并保存（修改前自动备份）'}
                >
                  编辑
                </button>
              )}
              {!materialsEdit && (
                <button onClick={() => setMaterialsOpen(false)} className="ml-2 p-1.5 rounded-lg hover:bg-[var(--muted)]">
                  <X size={16} />
                </button>
              )}
              {materialsEdit && (
                <button onClick={() => setMaterialsEdit(false)} className="ml-auto px-2.5 py-1 text-xs rounded-lg border hover:bg-[var(--muted)]">
                  取消
                </button>
              )}
            </div>
            <div className="flex gap-1 px-5 pt-3 shrink-0">
              {([
                ["worldview", "世界观"],
                ["outline", "大纲"],
                ["character", "角色档案"],
              ] as const).map(([k, label]) => (
                <button
                  key={k}
                  onClick={() => setMaterialsTab(k)}
                  className={`px-3 py-1.5 text-sm rounded-lg ${materialsTab === k ? "bg-[var(--primary)] text-[var(--primary-foreground)]" : "hover:bg-[var(--muted)]"}`}
                >
                  {label}
                </button>
              ))}
            </div>
            <div className="flex-1 overflow-y-auto p-5 min-h-0">
              {materialsLoading ? (
                <p className="text-sm" style={{ color: "var(--muted-foreground)" }}>加载中…</p>
              ) : materialsEdit ? (
                <div className="flex flex-col h-full">
                  <textarea
                    value={materialsDraft}
                    onChange={(e) => setMaterialsDraft(e.target.value)}
                    rows={18}
                    className="w-full flex-1 px-3 py-2 text-sm rounded-lg border resize-none font-mono leading-relaxed"
                    style={{ borderColor: "var(--border)", minHeight: 320 }}
                  />
                  {materialsSavedMsg && (
                    <p className="mt-2 text-xs rounded-lg p-2" style={{ background: "var(--muted)" }}>{materialsSavedMsg}</p>
                  )}
                  <div className="mt-3 flex items-center gap-2 justify-end">
                    <span className="text-xs mr-auto" style={{ color: "var(--muted-foreground)" }}>
                      保存将覆写设定库/{materialsTab === 'worldview' ? '世界观.md' : materialsTab === 'outline' ? '大纲.md' : '角色.md'}，修改前自动备份
                    </span>
                    <button
                      onClick={() => setMaterialsEdit(false)}
                      disabled={materialsSaving}
                      className="px-3 py-1.5 text-sm rounded-lg border hover:bg-[var(--muted)] disabled:opacity-50"
                    >
                      取消
                    </button>
                    <button
                      onClick={saveMaterials}
                      disabled={materialsSaving || !materialsDraft.trim()}
                      className="px-3 py-1.5 text-sm rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] hover:opacity-90 disabled:opacity-50"
                    >
                      {materialsSaving ? "保存中…" : "保存"}
                    </button>
                  </div>
                </div>
              ) : materialsTab === "worldview" ? (
                materials?.worldview ? (
                  <pre className="text-sm whitespace-pre-wrap font-sans leading-relaxed" style={{ color: "var(--foreground)" }}>{materials.worldview}</pre>
                ) : (
                  <p className="text-sm" style={{ color: "var(--muted-foreground)" }}>尚未生成世界观设定。可在右上角「生成 → 世界观」发起，或在对话中说“帮我构建世界观”。</p>
                )
              ) : materialsTab === "outline" ? (
                materials?.outline ? (
                  <pre className="text-sm whitespace-pre-wrap font-sans leading-relaxed" style={{ color: "var(--foreground)" }}>{materials.outline}</pre>
                ) : (
                  <p className="text-sm" style={{ color: "var(--muted-foreground)" }}>尚未生成大纲。可在右上角「生成 → 故事大纲」发起，或在对话中说“帮我规划大纲”。</p>
                )
              ) : (
                (materials?.characters && materials.characters.length > 0) ? (
                  <div className="space-y-4">
                    {materials.characters.map((c) => (
                      <div key={c.name} className="rounded-lg border p-4" style={{ borderColor: "var(--border)" }}>
                        <b className="text-sm" style={{ color: "var(--foreground)" }}>{c.name}</b>
                        <pre className="mt-2 text-sm whitespace-pre-wrap font-sans leading-relaxed" style={{ color: "var(--foreground)" }}>{c.content}</pre>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-sm" style={{ color: "var(--muted-foreground)" }}>尚未生成角色档案。可在右上角「生成 → 角色档案」发起，或在对话中说“设计主角 / 女主 / 反派”。</p>
                )
              )}
            </div>
          </div>
        </div>
      )}

      {/* v1.60：正文划词浮动工具条 —— 选中文字自动出现（润色 / 收藏选中 / 取消收藏） */}
      {selToolbar && (
        <div
          className="fixed z-[90] flex items-center gap-1 px-1.5 py-1 rounded-lg border shadow-xl bg-[var(--card)]"
          style={{ top: selToolbar.y, left: selToolbar.x, borderColor: "var(--border)" }}
          onMouseDown={(e) => e.preventDefault()}
        >
          <button
            onClick={() => { setSelToolbar(null); handlePolish(selToolbar.text); }}
            className="flex items-center gap-1.5 px-2.5 py-1 text-xs rounded-md hover:bg-[var(--muted)]"
          >
            <Wand2 size={13} /> 润色
          </button>
          {selToolbar.quoted ? (
            <button
              onClick={() => { handleDeleteQuoteByText(selToolbar.text); setSelToolbar(null); }}
              className="flex items-center gap-1.5 px-2.5 py-1 text-xs rounded-md hover:bg-[var(--muted)]"
            >
              <BookmarkCheck size={13} /> 取消收藏
            </button>
          ) : (
            <button
              onClick={() => { handleCollectSelection(selToolbar.text); setSelToolbar(null); }}
              className="flex items-center gap-1.5 px-2.5 py-1 text-xs rounded-md hover:bg-[var(--muted)]"
            >
              <Bookmark size={13} /> 收藏选中
            </button>
          )}
        </div>
      )}
    </div>
  );
};

interface ReviewPanelProps {
  review: ReviewData;
  onApply: (issue: ReviewIssue) => void;
  onDismiss: () => void;
}

const ReviewPanel: React.FC<ReviewPanelProps> = ({ review, onApply, onDismiss }) => {
  const getScoreColor = (score: number) => {
    if (score >= 90) return "text-green-600";
    if (score >= 75) return "text-yellow-600";
    return "text-red-600";
  };

  return (
    <div className="max-w-2xl mx-auto">
      <div className="flex items-center gap-3 mb-4">
        <h2 className="text-lg font-medium">AI审核报告</h2>
        {review.cached && (
          <span
            className="text-xs px-2 py-0.5 rounded"
            style={{ color: "var(--muted-foreground)", border: "1px solid var(--border)" }}
          >
            正文未改动 · 复用上次结果
          </span>
        )}
        <button
          onClick={onDismiss}
          className="ml-auto px-3 py-1 text-sm rounded-lg hover:bg-[var(--muted)]"
        >
          关闭
        </button>
      </div>

      <div className="p-4 rounded-lg bg-[var(--muted)] mb-4">
        <div className="text-center">
          <span className={`text-5xl font-bold ${getScoreColor(review.score)}`}>
            {review.score}
          </span>
          <p className="text-sm text-[var(--muted-foreground)] mt-1">质量评分</p>
        </div>
        <div className="grid grid-cols-3 gap-4 mt-4 text-center">
          <div>
            <div className="text-xl font-semibold text-red-600">
              {review.issues.filter((i) => i.type === "error").length}
            </div>
            <p className="text-xs text-[var(--muted-foreground)]">问题</p>
          </div>
          <div>
            <div className="text-xl font-semibold text-yellow-600">
              {review.issues.filter((i) => i.type === "warning").length}
            </div>
            <p className="text-xs text-[var(--muted-foreground)]">警告</p>
          </div>
          <div>
            <div className="text-xl font-semibold text-[var(--primary)]">
              {review.issues.filter((i) => i.type === "suggestion").length}
            </div>
            <p className="text-xs text-[var(--muted-foreground)]">建议</p>
          </div>
        </div>
        {review.summary && (
          <p className="mt-4 text-sm text-[var(--muted-foreground)]">
            {review.summary}
          </p>
        )}
      </div>

      <div className="space-y-3">
        {review.issues.map((issue, idx) => (
          <div key={issue.id || idx} className="p-4 rounded-lg border bg-[var(--card)]">
            <div className="flex items-center gap-2 mb-2">
              <span
                className={`px-2 py-0.5 text-xs rounded ${
                  issue.type === "error"
                    ? "bg-red-100 text-red-700"
                    : issue.type === "warning"
                    ? "bg-yellow-100 text-yellow-700"
                    : "bg-blue-100 text-blue-700"
                }`}
              >
                {issue.type === "error" ? "问题" : issue.type === "warning" ? "警告" : "建议"}
              </span>
              <span className="text-xs text-[var(--muted-foreground)]">{issue.category}</span>
            </div>
            <p className="text-sm font-medium mb-1">{issue.location}</p>
            <p className="text-xs text-[var(--muted-foreground)] mb-2">{issue.reason}</p>

            {issue.original && issue.suggested && (
              <div className="grid grid-cols-2 gap-2 text-xs">
                <div>
                  <p className="text-[var(--muted-foreground)] mb-1">原文:</p>
                  <div className="p-2 rounded bg-red-50 dark:bg-red-900/20 text-red-700 dark:text-red-300 whitespace-pre-wrap">
                    {issue.original}
                  </div>
                </div>
                <div>
                  <p className="text-[var(--muted-foreground)] mb-1">修改为:</p>
                  <div className="p-2 rounded bg-green-50 dark:bg-green-900/20 text-green-700 dark:text-green-300 whitespace-pre-wrap">
                    {issue.suggested}
                  </div>
                </div>
              </div>
            )}

            <div className="flex justify-end gap-2 mt-3">
              {(issue as any).applyable === false ? (
                // 后端标记：这条建议在正文里找不到原句，或本身就是创作指导，不是可替换文本。
                // 给它一个点了也没反应的"应用修改"按钮，只会让作者以为功能坏了。
                <span className="text-xs" style={{ color: "var(--muted-foreground)" }}>此条为整体建议，需按说明自行改写</span>
              ) : (
                <button
                  onClick={() => onApply(issue)}
                  className="px-3 py-1 text-xs rounded bg-[var(--primary)] text-[var(--primary-foreground)] hover:opacity-90"
                >
                  应用修改
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

interface ChatViewProps {
  messages: ChatMessage[];
  loading: boolean;
  /** 已等待秒数：一次回复要 40–60s，只给三个跳动圆点作者看不出是生成还是卡死 */
  elapsed?: number;
  loadingLabel?: string;
}

const ChapterChatView: React.FC<ChatViewProps> = ({ messages, loading, elapsed = 0, loadingLabel = "AI 正在回复" }) => {
  if (messages.length === 0) {
    return (
      <div className="text-center py-8 text-[var(--muted-foreground)]">
        <MessageSquare size={32} className="mx-auto mb-2 opacity-30" />
        <p className="text-sm">开始与AI讨论当前章节</p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {messages.slice(-50).map((msg) => {
        const contentText = typeof msg.content === "string" ? msg.content : JSON.stringify(msg.content);
        const isErrorLike = typeof msg.content === "string" && /expected .*got|NoneType|Traceback|Internal Server Error/.test(msg.content);
        return (
        <div
          key={msg.id}
          className={`flex ${msg.type === "user" ? "justify-end" : "justify-start"}`}
        >
          <div
            className={`max-w-[85%] rounded-lg px-3 py-2 ${
              msg.type === "user"
                ? "bg-[var(--primary)] text-[var(--primary-foreground)]"
                : isErrorLike
                ? "bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 text-xs"
                : msg.type === "system"
                ? "bg-[var(--muted)] text-xs"
                : "bg-[var(--muted)]"
            }`}
          >
            {msg.role && <div className="text-xs opacity-70 mb-1">{msg.role}</div>}
            {isErrorLike ? (
              <p className="text-xs text-red-600 dark:text-red-400">⚠ 该次调用未完成（后端返回异常，可重试或换一种说法）</p>
            ) : (
              <p className="text-sm whitespace-pre-wrap">{contentText}</p>
            )}
            <span className="text-xs opacity-50 mt-1 block">
              {new Date(msg.timestamp).toLocaleTimeString()}
            </span>
          </div>
        </div>
        );
      })}
      {loading && (
        <div className="flex justify-start">
          <div className="bg-[var(--muted)] rounded-lg px-3 py-2">
            <div className="flex items-center gap-2">
              <div className="flex items-center gap-1">
                <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" />
                <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce [animation-delay:0.2s]" />
                <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce [animation-delay:0.4s]" />
              </div>
              <span className="text-xs" style={{ color: "var(--muted-foreground)" }}>
                {loadingLabel}
                {elapsed > 0 ? ` · 已等 ${elapsed}s` : ""}…
              </span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

const TeamChatView: React.FC<ChatViewProps> = ({ messages, loading, elapsed = 0, loadingLabel = "AI 正在回复" }) => {
  if (messages.length === 0) {
    return (
      <div className="text-center py-8 text-[var(--muted-foreground)]">
        <MessageSquare size={32} className="mx-auto mb-2 opacity-30" />
        <p className="text-sm">团队对话空间</p>
        <p className="text-xs mt-1">与团队成员和AI协作讨论</p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {messages.slice(-50).map((msg) => (
        <div
          key={msg.id}
          className={`flex ${msg.type === "user" ? "justify-end" : "justify-start"}`}
        >
          <div
            className={`max-w-[85%] rounded-lg px-3 py-2 ${
              msg.type === "user"
                ? "bg-[var(--primary)] text-[var(--primary-foreground)]"
                : msg.type === "system"
                ? "bg-[var(--muted)] text-xs"
                : "bg-[var(--muted)]"
            }`}
          >
            {msg.role && (
              <div className="text-xs opacity-70 mb-1">
                {msg.role === "ai" ? "🤖" : ""} {msg.role}
              </div>
            )}
            <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
            <span className="text-xs opacity-50 mt-1 block">
              {new Date(msg.timestamp).toLocaleTimeString()}
            </span>
          </div>
        </div>
      ))}
      {loading && (
        <div className="flex justify-start">
          <div className="bg-[var(--muted)] rounded-lg px-3 py-2">
            <div className="flex items-center gap-2">
              <div className="flex items-center gap-1">
                <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" />
                <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce [animation-delay:0.2s]" />
                <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce [animation-delay:0.4s]" />
              </div>
              <span className="text-xs" style={{ color: "var(--muted-foreground)" }}>
                {loadingLabel}
                {elapsed > 0 ? ` · 已等 ${elapsed}s` : ""}…
              </span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
