'use client';

import {
  PanelLeftClose,
  PanelLeft,
  Brain,
  Loader2,
  LogOut,
  User,
  Settings,
  Globe,
  Target,
  RefreshCw,
  Clapperboard,
  Image as ImageIcon,
} from 'lucide-react';
import { useAppStore, WORKFLOW_PHASES, PHASE_ORDER, WorkflowPhase } from '@/store';
import { StatusBar } from '@/components/layout/StatusBar';
import { ChapterCatalog } from '@/components/workspace/ChapterCatalog';
import { StoryToolsPanel } from '@/components/workspace/StoryToolsPanel';
import { ChapterReadingModal } from '@/components/ChapterReading/ChapterReadingModal';
import { motion } from 'framer-motion';
import { PlatformSidebar } from '@/components/layout/PlatformSidebar';
import { ModelSettings } from '@/components/layout/ModelSettings';
// 页内 Tab：任务 / 发布 / 定时任务（内嵌模式复用同一套侧栏与顶部，不整页跳转）
import TasksPage from '@/app/tasks/page';
import SchedulesPage from '@/app/schedules/page';
import PublishTab from '@/components/workspace/PublishTab';

// 能力面板默认启用项（场景 B：小说内容 tab · 章节内对话 · 编辑审校组）
// 编辑审校组：单章调整/润色/查重/统计/设定检索/灵感检索 默认开启；
// 书籍规划与章节管理属批量/全局操作、灵感策划属新卡生成，与单章编辑偏离，默认关闭；发布类（外部副作用）始终默认关闭
const CHAPTER_CHAT_ABILITIES = [
  'skill:叙事引擎技能',
  'skill:敏感词查重',
  'skill:伏笔管理',
  'mcp:设定库查询',
  'mcp:章节统计',
  'plugin:灵感宝库',
];
import { MediaStudio } from '@/components/MediaStudio/MediaStudio';

import { useState, useEffect, useRef, useCallback } from 'react';
import { useRouter, usePathname } from 'next/navigation';
import Link from 'next/link';
import { api, Project } from '@/lib/api';

import dynamic from 'next/dynamic';
// 路由级懒加载：工作台布局组件独立分包
const NewWorkspaceLayout = dynamic(
  () => import('@/components/workspace/NewWorkspaceLayout').then((m) => m.NewWorkspaceLayout),
  { ssr: true, loading: () => <div className="flex-1 flex items-center justify-center text-sm text-gray-500">加载工作台...</div> }
);
const WorkspaceDashboard = dynamic(
  () => import('@/components/workspace/WorkspaceDashboard').then((m) => m.WorkspaceDashboard),
  { ssr: true, loading: () => <div className="flex-1 flex items-center justify-center text-sm text-gray-500">加载工作台速览...</div> }
);
import type { WorkspaceChapter } from '@/types/workspace';
import { COORDINATOR, generateMessageId, API_URL } from '@/components/workspace/workspaceUtils';
import { TruthFilePanel } from '@/components/workspace/TruthFilePanel';

// 项目状态标签（副标题与项目概览栏共用，对齐原型「第5章写作中」语义）
const STATUS_LABELS: Record<string, string> = {
  init: '待初始化',
  book_name: '确定书名',
  world_building: '世界观构建',
  character_design: '角色设计',
  outline: '大纲规划',
  writing: '写作中',
  review: '审核中',
  completed: '已完成',
};


/**
 * 将底层 AI/网络错误转成用户可读的提示，避免把后端异常文本直接暴露在对话里
 */
function friendlyChatError(raw: unknown): string {
  const msg = raw instanceof Error ? raw.message : String(raw ?? "");
  const lower = msg.toLowerCase();
  if (!msg) return "AI 回复失败，请重试";
  if (/nonetype|traceback|internal server error|500|exception/i.test(lower)) {
    return "AI 服务暂时不可用，请稍后重试";
  }
  if (/api[ _-]?key|invalid key|authentication|未配置/i.test(lower)) {
    return "AI 服务配置异常，请检查 API Key 设置";
  }
  if (/timeout|超时/i.test(lower)) {
    return "AI 响应超时，请稍后重试";
  }
  if (/network|connection|failed to fetch|网络/i.test(lower)) {
    return "网络连接失败，请检查网络后重试";
  }
  return `AI 回复失败：${msg.slice(0, 80)}`;
}

export default function WorkspacePage() {
  const router = useRouter();
  const pathname = usePathname();
  const { 
    sidebarCollapsed,
    toggleSidebar,
    agents,
    messages,
    rightPanelTab,
    currentProject,
    projects,
    loadProjects,
    loadProject,
    isLoading,
    addMessage,
    updateMessage,
    updateAgentStatus,
    user,
    isAuthenticated,
    logout,
    rehydrate,
    createProject,
    currentPhase,
    isWorkflowCompleted,
    setCurrentPhase,
    completeWorkflow,
    loadChaptersList,
    chaptersList,
  } = useAppStore();

  const [inputValue, setInputValue] = useState('');
  const [inputHistory, setInputHistory] = useState<string[]>([]);
  const [historyIndex, setHistoryIndex] = useState(-1);
  const [isWriting, setIsWriting] = useState(false);
  const [chapterContent, setChapterContent] = useState('');
  const [isCreatingProject, setIsCreatingProject] = useState(false);
  const [bookNameSuggestions, setBookNameSuggestions] = useState<any[]>([]);
  const [finalBookNames, setFinalBookNames] = useState<any[]>([]);
  const [discussionLog, setDiscussionLog] = useState<string[]>([]);
  const [isDiscussing, setIsDiscussing] = useState(false);

  // ── 封面：生成 / 上传 / URL / 移除（v1.55） ──
  const [coverMenu, setCoverMenu] = useState(false);
  const [coverBusy, setCoverBusy] = useState(false);
  const coverSrc = currentProject?.cover ? api.resolveAsset(currentProject.cover) : '';
  const refreshProject = async () => {
    if (currentProject?.project_id) {
      try { await loadProject(currentProject.project_id); } catch { /* 忽略 */ }
    }
  };
  const [coverToast, setCoverToast] = useState<string>('');
  const showCoverToast = (t: string, ms = 2500) => {
    setCoverToast(t);
    if (ms > 0) window.setTimeout(() => setCoverToast(''), ms);
  };
  const doGenerateCover = async () => {
    if (!currentProject?.project_id) return;
    setCoverBusy(true); setCoverMenu(false);
    showCoverToast('正在生成封面…', 0);
    try {
      const r = await api.generateCover(currentProject.project_id);
      await refreshProject();
      const note = `封面已生成（${r.source === 'ai' ? 'AI 文生图' : '本地排版'}）`;
      showCoverToast(note);
      addMessage({ id: generateMessageId(), fromAgent: COORDINATOR.name, content: `🎨 ${note}：${r.cover}`, timestamp: new Date(), type: 'notification' });
    } catch (e: any) {
      showCoverToast(`封面生成失败：${e.message || e}`);
      addMessage({ id: generateMessageId(), fromAgent: COORDINATOR.name, content: `❌ 封面生成失败：${e.message || e}`, timestamp: new Date(), type: 'notification' });
    } finally { setCoverBusy(false); }
  };
  const doRemoveCover = async () => {
    if (!currentProject?.project_id) return;
    setCoverMenu(false);
    try {
      await api.setCoverUrl(currentProject.project_id, '');
      await refreshProject();
      showCoverToast('封面已移除');
    } catch (e: any) {
      showCoverToast(`移除封面失败：${e.message || e}`);
      addMessage({ id: generateMessageId(), fromAgent: COORDINATOR.name, content: `❌ 移除封面失败：${e.message || e}`, timestamp: new Date(), type: 'notification' });
    }
  };
  const onCoverFile = async (f: File | null) => {
    if (!f || !currentProject?.project_id) return;
    setCoverBusy(true); setCoverMenu(false);
    try {
      await api.uploadCover(currentProject.project_id, f);
      await refreshProject();
      showCoverToast('封面已更换为上传图片');
      addMessage({ id: generateMessageId(), fromAgent: COORDINATOR.name, content: `🖼️ 封面已更换为上传图片`, timestamp: new Date(), type: 'notification' });
    } catch (e: any) {
      showCoverToast(`上传封面失败：${e.message || e}`);
      addMessage({ id: generateMessageId(), fromAgent: COORDINATOR.name, content: `❌ 上传封面失败：${e.message || e}`, timestamp: new Date(), type: 'notification' });
    } finally { setCoverBusy(false); }
  };
  
  // 新建项目对话流程状态
  const [newProjectStep, setNewProjectStep] = useState<'idle' | 'idea' | 'genre' | 'style' | 'confirm'>('idle');
  const [pendingProject, setPendingProject] = useState<{
    idea: string;
    genre: string;
    style: string;
  }>({ idea: '', genre: '', style: '' });
  const [isProcessing, setIsProcessing] = useState(false);
  const abortControllerRef = useRef<AbortController | null>(null);
  
  // 停止当前处理
  const stopProcessing = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort(new DOMException('用户取消操作', 'AbortError'));
      abortControllerRef.current = null;
    }
    setIsProcessing(false);
    setIsWriting(false);
    setIsDiscussing(false);
    // 重置所有 Agent 状态为待命
    agents.forEach(agent => {
      if (agent.status === 'working') {
        updateAgentStatus(agent.id, 'idle');
      }
    });
    addMessage({
      id: generateMessageId(),
      fromAgent: COORDINATOR.name,
      content: `⏹️ 已停止当前操作。`,
      timestamp: new Date(),
      type: 'notification',
    });
  };
  
  // 模型设置弹窗
  const [showModelSettings, setShowModelSettings] = useState(false);
  const [activeWorkTab, setActiveWorkTab] = useState<'workbench' | 'content' | 'tasks' | 'publish' | 'schedules'>('workbench');
  const [showToolsPanel, setShowToolsPanel] = useState(false); // 默认隐藏工具面板，对话驱动

  // 窄窗（<1280）下左栏 240 + 章节目录 224 + 工具面板 288 会把正文挤到 200px 左右，
  // 文字整列被裁。窄窗里把工具面板改成贴右浮层，不再挤占正文宽度。
  const [isNarrowViewport, setIsNarrowViewport] = useState(false);
  useEffect(() => {
    if (typeof window === "undefined") return;
    const sync = () => setIsNarrowViewport(window.innerWidth < 1280);
    sync();
    window.addEventListener("resize", sync);
    return () => window.removeEventListener("resize", sync);
  }, []);

  // 窄窗下「工具面板」与右栏「章节/团队对话」都是贴右边的浮层，同时开会互相叠压，
  // 对话消息被压成一列竖排、无法阅读。这里做互斥：右栏展开时自动收起工具面板。
  useEffect(() => {
    const onRightPanelOpened = () => setShowToolsPanel(false);
    window.addEventListener("novel:right-panel-opened", onRightPanelOpened);
    return () => window.removeEventListener("novel:right-panel-opened", onRightPanelOpened);
  }, []);
  // v1.53：章节目录点击 → 通知编辑区切换章节
  const [externalChapterRequest, setExternalChapterRequest] = useState<{ volume: number; chapter: number; seq: number } | null>(null);
  // v1.54：目录高亮跟随实际编辑章节（编辑区/目录点击都会更新）
  const [editingChapter, setEditingChapter] = useState<{ volume: number; chapter: number } | null>(null);
  // v1.54fix：回调保持稳定引用，避免引起 NewWorkspaceLayout「恢复上次章节」effect 无限循环
  const handleChapterSelect = useCallback((volume: number, chapter: number) => {
    setEditingChapter({ volume, chapter });
  }, []);
  // 状态栏数据：总字数 / 当前模型
  const totalWords = chaptersList.reduce((s, c) => s + (Number(c.word_count) || 0), 0);
  // 项目概览（对齐原型工作台信息行：卷数 · 章数 · 累计字数 · 进度 · 状态）
  const totalChapters = chaptersList.length;
  const totalVolumes = new Set(chaptersList.map((c) => c.volume)).size;
  const bookPercent = currentProject?.target_words ? Math.min(100, Math.round((totalWords / Number(currentProject.target_words)) * 100)) : 0;
  const projectStatusLabel = currentProject?.status ? (STATUS_LABELS as Record<string, string>)[currentProject.status] || currentProject.status : '';
  const modelName = useAppStore(s => s.modelConfig)?.['笔墨']?.model || 'glm-5';
  const [showMediaStudio, setShowMediaStudio] = useState(false);
  
  // 资源面板状态
  const [resourcePanel, setResourcePanel] = useState<{
    type: 'characters' | 'worldview' | 'outline' | null;
    data: any;
    loading: boolean;
  }>({ type: null, data: null, loading: false });
  
  // 章节阅读弹窗
  const [readingChapter, setReadingChapter] = useState<{
    volume: number;
    chapter: number;
    title: string;
    content: string;
    wordCount: number;
  } | null>(null);
  const [chapterLoading, setChapterLoading] = useState(false);
  
  // 章节重命名弹窗
  const [renameChapter, setRenameChapter] = useState<{
    volume: number;
    chapter: number;
    currentTitle: string;
  } | null>(null);
  const [newTitle, setNewTitle] = useState('');
  
  // 附件上传状态
  const [uploadedFiles, setUploadedFiles] = useState<File[]>([]);
  const [isUploading, setIsUploading] = useState(false);
  
  // 语音输入状态
  const [isRecording, setIsRecording] = useState(false);
  const [recognition, setRecognition] = useState<any>(null);
  
  // 引导式工作流本地状态
  const [phaseConfirmed, setPhaseConfirmed] = useState(false);
  const [phaseOutput, setPhaseOutput] = useState<string | null>(null);
  const [currentBookName, setCurrentBookName] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  
  // 最近审核结果存储（用于AI角色之间共享上下文）
  const [lastReviewResult, setLastReviewResult] = useState<{
    volume: number;
    chapter: number;
    score: number;
    issues: string[];
    reviewContent: string;
    timestamp: number;
  } | null>(null);
  
  // 所有审核结果列表（用于审核面板展示）
  const [reviewResultsList, setReviewResultsList] = useState<Array<{
    volume: number;
    chapter: number;
    score: number;
    issues: string[];
    reviewContent: string;
    timestamp: number;
  }>>([]);
  
  // 超时和重试状态
  const [taskTimeout, setTaskTimeout] = useState(false);
  const [lastTaskParams, setLastTaskParams] = useState<{
    type: 'write' | 'review' | 'worldview' | 'character' | 'outline';
    params: any;
  } | null>(null);
  const TASK_TIMEOUT = 120; // 120秒超时
  
  // 修订预览状态
  const [revisionPreview, setRevisionPreview] = useState<{
    volume: number;
    chapter: number;
    originalContent: string;
    revisedContent: string;
    originalWordCount: number;
    revisedWordCount: number;
    reviewScore: number;
    loading: boolean;
  } | null>(null);
  
  // 项目初始化状态：'auth-checking' | 'checking' | 'select' | 'create' | 'ready'
  const [initState, setInitState] = useState<'auth-checking' | 'checking' | 'select' | 'create' | 'ready'>('auth-checking');
  // 新手引导
  const [showGuide, setShowGuide] = useState(false);
  const [showPhaseGuide, setShowPhaseGuide] = useState(false); // 阶段引导弹窗
  const [guideStep, setGuideStep] = useState(0);
  // 指定对话的Agent
  const [talkingToAgent, setTalkingToAgent] = useState<string | null>(null);
  
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const projectLoadedRef = useRef(false); // 跟踪项目是否已加载（防止重复加载）

  // 认证检查和水合
  useEffect(() => {
    rehydrate();
  }, [rehydrate]);

  // 对话历史持久化 - 保存到 localStorage
  // 进入章节时 messages 会连续变化（加载历史、插入「设定注入」提示、AI 流式增量），
  // 原实现每次变化都把最近 100 条全量 POST 一次，一次进页面能连发十几条同内容请求。
  // 这里 800ms 防抖 + 内容指纹去重，只在内容稳定后同步一次。
  const chatsSyncTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const lastChatsFingerprint = useRef<string>("");
  useEffect(() => {
    if (typeof window !== 'undefined' && currentProject?.project_id && messages.length > 0) {
      const key = `chat_history_${currentProject.project_id}`;
      // 只保存最近100条消息
      const savedMessages = messages.slice(-100).map(m => ({
        ...m,
        timestamp: m.timestamp.toISOString(),
      }));
      localStorage.setItem(key, JSON.stringify(savedMessages));
      const payload = savedMessages.map((m: any) => ({
        id: m.id,
        type: m.type === 'notification' ? 'system' : m.type,
        role: m.fromAgent || '',
        content: m.content || '',
        timestamp: new Date(m.timestamp).getTime() || Date.now(),
        chapter_id: m.chapterId || '',
      }));
      const fingerprint = JSON.stringify(payload);
      if (chatsSyncTimer.current) clearTimeout(chatsSyncTimer.current);
      chatsSyncTimer.current = setTimeout(() => {
        if (fingerprint === lastChatsFingerprint.current) return;
        lastChatsFingerprint.current = fingerprint;
        api.saveChats(currentProject.project_id, 'chapter', payload).catch(() => {});
      }, 800);
    }
  }, [messages, currentProject?.project_id]);

  // 对话历史恢复 - 从后端（优先）或 localStorage 加载
  useEffect(() => {
    if (typeof window !== 'undefined' && currentProject?.project_id && messages.length === 0) {
      const key = `chat_history_${currentProject.project_id}`;
      // 去重：同一 role + 内容且时间差 < 5s 视为重复写入（早期版本曾重复落库），只保留首条
      const dedupe = (arr: any[]) => {
        const seen = new Map<string, number>();
        return arr.filter((m: any) => {
          const k = `${m.type}|${m.role || ''}|${m.content || ''}`;
          const ts = typeof m.timestamp === 'number' ? m.timestamp : new Date(m.timestamp).getTime();
          const prev = seen.get(k);
          if (prev !== undefined && ts - prev < 5000) return false;
          seen.set(k, ts);
          return true;
        });
      };
      const restoreLocal = () => {
        const saved = localStorage.getItem(key);
        if (saved) {
          try {
            const savedMessages = JSON.parse(saved);
            // 恢复最近20条消息，并为每条消息生成新的唯一ID
            dedupe(savedMessages).slice(-20).forEach((m: any) => {
              addMessage({
                ...m,
                id: generateMessageId(), // 生成新的唯一ID
                timestamp: new Date(m.timestamp),
              });
            });
          } catch (e) {
            console.error('恢复对话历史失败:', e);
          }
        }
      };
      api.getChats(currentProject.project_id, 'chapter').then((res) => {
        if (res.success && res.messages && res.messages.length > 0) {
          dedupe(res.messages).slice(-20).forEach((m: any) => {
            addMessage({
              id: m.id || generateMessageId(),
              type: m.type === 'system' ? 'notification' as const : 'chat' as const,
              fromAgent: m.role || (m.type === 'user' ? '用户' : 'AI助手'),
              content: m.content || '',
              timestamp: m.timestamp ? new Date(m.timestamp) : new Date(),
            });
          });
          return;
        }
        restoreLocal();
      }).catch(() => restoreLocal());
    }
  }, [currentProject?.project_id]);

  // 组件卸载时清理未完成的请求
  useEffect(() => {
    return () => {
      if (abortControllerRef.current) {
        abortControllerRef.current.abort(new DOMException('组件卸载', 'AbortError'));
        abortControllerRef.current = null;
      }
    };
  }, []);

  // 登录检查 - 未登录重定向到首页
  useEffect(() => {
    if (initState !== 'auth-checking') return;
    
    // 等待水合完成（检查 localStorage）
    const checkAuth = () => {
      if (typeof window !== 'undefined') {
        const token = localStorage.getItem('token');
        const userStr = localStorage.getItem('user');
        
        if (!token || !userStr) {
          // 未登录，重定向到登录页
          router.push('/login');
          return;
        }
        
        // 已登录，继续检查项目
        setInitState('checking');
      }
    };
    
    // 延迟检查，确保水合完成
    const timer = setTimeout(checkAuth, 100);
    return () => clearTimeout(timer);
  }, [initState, router]);

  // 加载项目列表（登录后）
  useEffect(() => {
    if (initState !== 'checking') return;
    loadProjects();
  }, [initState, loadProjects]);

  // 检查项目状态，无项目时重定向到项目列表
  useEffect(() => {
    if (initState !== 'checking') return;
    if (isLoading) return; // 等待加载完成
    // 双保险：effect 闭包里的 isLoading/projects 是渲染时快照，loadProjects 的 set 发生在渲染后，
    // 冷加载时会误判"无项目"而跳回 /projects，这里读最新 store 状态再判定
    if (useAppStore.getState().isLoading) return;
    if (projects.length === 0 && !currentProject) {
      // 无项目，重定向到项目列表
      router.push('/projects');
      return;
    }
    
    // 如果有项目但没有当前项目，优先加载上次编辑的项目（「继续创作」记忆化）
    if (projects.length > 0 && !currentProject) {
      let targetProjectId = projects[0].project_id;
      try {
        const savedProjectId = localStorage.getItem('opennovel-selected-project');
        if (savedProjectId && projects.some(p => p.project_id === savedProjectId)) {
          targetProjectId = savedProjectId;
        }
      } catch (e) { /* 忽略存储失败 */ }
      loadProject(targetProjectId);
      projectLoadedRef.current = true;
      return;
    }
    
    // 如果已有当前项目且尚未加载过，重新加载项目资源以刷新阶段状态（修复审核后刷新问题）
    if (currentProject && !projectLoadedRef.current) {
      projectLoadedRef.current = true;
      loadProject(currentProject.project_id);
      return;
    }
    
    setInitState('ready');
    
    // 检查是否需要显示新手引导（首次访问）
    const hasSeenGuide = localStorage.getItem('opennovel-guide-seen');
    if (!hasSeenGuide) {
      setShowGuide(true);
    } else if (!isWorkflowCompleted && currentProject) {
      // 工作流未完成且有项目时，显示阶段引导
      setShowPhaseGuide(true);
    }
  }, [initState, projects, currentProject, isLoading, router, isWorkflowCompleted, loadProject]);

  // 项目加载后自动加载章节列表
  useEffect(() => {
    if (currentProject?.project_id) {
      loadChaptersList(currentProject.project_id);
    }
  }, [currentProject?.project_id, loadChaptersList]);

  // 侧栏「我的项目」切换项目（PlatformSidebar 写 localStorage 后派发事件 → 页面重载项目数据）
  useEffect(() => {
    const onProjectChanged = () => {
      try {
        const id = localStorage.getItem('opennovel-selected-project');
        if (id && id !== currentProject?.project_id) loadProject(id);
      } catch (e) { /* 忽略存储失败 */ }
    };
    window.addEventListener('opennovel-project-changed', onProjectChanged);
    return () => window.removeEventListener('opennovel-project-changed', onProjectChanged);
  }, [currentProject?.project_id, loadProject]);

  // 项目加载后自动加载审核历史
  useEffect(() => {
    const loadReviewHistory = async () => {
      if (!currentProject?.project_id) return;
      try {
        const data = await api.getReviewHistory(currentProject.project_id);
        if (data.reviews && data.reviews.length > 0) {
          setReviewResultsList(data.reviews.map((r: any) => ({
            volume: r.volume,
            chapter: r.chapter,
            score: r.score,
            issues: r.issues || [],
            reviewContent: r.content || '',
            timestamp: Date.now(),
          })));
        }
      } catch (error) {
        console.error('加载审核历史失败:', error);
      }
    };
    loadReviewHistory();
  }, [currentProject?.project_id]);

  // 滚动到最新消息
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // 导出对话记录
  const handleExportChat = () => {
    if (messages.length === 0) {
      alert('暂无对话记录可导出');
      return;
    }
    
    const projectName = currentProject?.name || '未命名项目';
    const timestamp = new Date().toLocaleString('zh-CN').replace(/[/:]/g, '-');
    
    // 格式化对话内容
    let content = `# ${projectName} - 对话记录\n\n`;
    content += `导出时间：${new Date().toLocaleString('zh-CN')}\n\n---\n\n`;
    
    messages.forEach((msg) => {
      const time = msg.timestamp instanceof Date 
        ? msg.timestamp.toLocaleTimeString('zh-CN')
        : new Date(msg.timestamp).toLocaleTimeString('zh-CN');
      content += `### ${msg.fromAgent} (${time})\n\n${msg.content}\n\n`;
    });
    
    // 创建并下载文件
    const blob = new Blob([content], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${projectName}-对话记录-${timestamp}.md`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  // 处理发送消息
  const handleSendMessage = async () => {
    const userInput = inputValue.trim();
    if (!userInput || isProcessing) return;
    
    // 保存到输入历史（最多保存50条，避免重复）
    setInputHistory(prev => {
      const newHistory = [userInput, ...prev.filter(h => h !== userInput)].slice(0, 50);
      return newHistory;
    });
    setHistoryIndex(-1); // 重置历史位置
    
    setInputValue('');
    
    addMessage({
      id: generateMessageId(),
      fromAgent: '用户',
      content: userInput,
      timestamp: new Date(),
      type: 'chat',
    });

    setIsProcessing(true);

    setTimeout(async () => {
      try {
        await analyzeAndDispatch(userInput);
      } catch (error) {
        console.error('处理错误:', error);
        addMessage({
          id: generateMessageId(),
          fromAgent: COORDINATOR.name,
          content: `处理出错：${(error as Error).message}\n\n请刷新页面重试。`,
          timestamp: new Date(),
          type: 'notification',
        });
      } finally {
        setIsProcessing(false);
      }
    }, 100);
  };

  // 任务完成后发送流光的引导消息
  const sendGuideMessage = (taskType: string, agentName: string) => {
    const currentPhaseIndex = PHASE_ORDER.indexOf(currentPhase as WorkflowPhase);
    const currentPhaseLabel = WORKFLOW_PHASES[currentPhase as WorkflowPhase]?.label || '当前阶段';
    const nextPhase = PHASE_ORDER[currentPhaseIndex + 1];
    const nextPhaseLabel = nextPhase ? WORKFLOW_PHASES[nextPhase]?.label : '完成';
    
    let guideContent = '';
    
    switch (taskType) {
      case 'worldview':
        guideContent = `📝 【${agentName}】已完成世界观构建！\n\n您可以：\n• 输入「修改...」来调整世界观设定\n• 输入「继续」或「下一步」进入【${nextPhaseLabel}】阶段\n• 或者直接描述您的修改想法`;
        break;
      case 'character':
        guideContent = `📝 【${agentName}】已完成角色设计！\n\n您可以：\n• 输入「设计其他角色」来添加更多角色\n• 输入「修改...」来调整角色设定\n• 输入「继续」或「下一步」进入【${nextPhaseLabel}】阶段`;
        break;
      case 'outline':
        guideContent = `📝 【${agentName}】已完成大纲规划！\n\n您可以：\n• 输入「修改...」来调整大纲\n• 输入「重新生成」来生成新的大纲\n• 输入「继续」或「开始写作」进入【${nextPhaseLabel}】阶段`;
        break;
      case 'writing':
        guideContent = `📝 【${agentName}】已完成章节撰写！\n\n**写作阶段操作**：\n• 输入「继续」或「写下一章」- 写下一章\n• 输入「写完全部章节」- 一次性写完所有剩余章节\n• 输入「修改...」- 调整已写的内容\n\n**进入下一阶段**：\n• 输入「审核」或「进入审核」- 进入【审核】阶段`;
        break;
      case 'book_name':
        guideContent = `📚 书名讨论完成！\n\n您可以：\n• 选择一个书名（输入数字1-3）\n• 输入「重新讨论」生成新的书名建议\n• 或者直接告诉我您的想法`;
        break;
      case 'chat':
        guideContent = `💬 【${agentName}】已回复您的消息。\n\n您可以继续对话，或输入「继续」进入下一阶段。`;
        break;
      default:
        guideContent = `✅ 【${agentName}】已完成任务！\n\n您可以：\n• 继续优化当前内容\n• 输入「继续」进入下一阶段`;
    }
    
    setTimeout(() => {
      addMessage({
        id: generateMessageId(),
        fromAgent: COORDINATOR.name,
        content: guideContent,
        timestamp: new Date(),
        type: 'chat',
      });
    }, 500);
  };

  // 分析用户意图并分发给AI团队
  const analyzeAndDispatch = async (userInput: string) => {
    const lowerInput = userInput.toLowerCase();
    
    // 如果正在进行新建项目对话，优先处理
    if (newProjectStep !== 'idle') {
      await handleNewProjectDialog(userInput);
      return;
    }
    
    // 检测@agent功能 - 完成大纲阶段后即可自由对话
    const agentMentionMatch = userInput.match(/^@([^\s]+)\s*(.*)$/);
    if (agentMentionMatch) {
      const currentPhaseIndex = PHASE_ORDER.indexOf(currentPhase as WorkflowPhase);
      const isUnlocked = isWorkflowCompleted || currentPhaseIndex >= 4; // 完成大纲后解锁（索引4）
      
      if (!isUnlocked) {
        addMessage({
          id: generateMessageId(),
          fromAgent: COORDINATOR.name,
          content: `💡 请先完成【大纲】阶段，之后可以自由对话。\n\n当前进度：${currentPhaseIndex + 1}/${PHASE_ORDER.length}（${WORKFLOW_PHASES[currentPhase as WorkflowPhase]?.label}）`,
          timestamp: new Date(),
          type: 'chat',
        });
        return;
      }
      
      const agentName = agentMentionMatch[1];
      const message = agentMentionMatch[2] || '你好';
      
      // Agent名称映射
      const agentMap: Record<string, { id: string; name: string; role: string }> = {
        '世建': { id: 'shijian', name: '世建', role: '世界观架构师' },
        '情策': { id: 'qingce', name: '情策', role: '剧情策划师' },
        '人设': { id: 'renshe', name: '人设', role: '角色设计师' },
        '笔墨': { id: 'bimo', name: '笔墨', role: '主笔作家' },
        '校审': { id: 'jiaoshen', name: '校审', role: '编辑校对' },
        '科渊': { id: 'keyuan', name: '科渊', role: '科学顾问' },
        '史料': { id: 'shiliao', name: '史料', role: '历史顾问' },
        '流光': { id: 'coordinator', name: '流光', role: '协调者' },
      };
      
      const agent = agentMap[agentName];
      if (agent) {
        setTalkingToAgent(agentName);
        await talkToAgent(agent, message);
        return;
      } else {
        addMessage({
          id: generateMessageId(),
          fromAgent: COORDINATOR.name,
          content: `找不到名为「@${agentName}」的团队成员。\n\n可用的团队成员：\n- @世建 - 世界观架构师\n- @情策 - 剧情策划师\n- @人设 - 角色设计师\n- @笔墨 - 主笔作家\n- @校审 - 编辑校对\n- @科渊 - 科学顾问\n- @史料 - 历史顾问\n- @流光 - 协调者`,
          timestamp: new Date(),
          type: 'chat',
        });
        return;
      }
    }
    
    // 书名选择（数字1-3）
    const numMatch = userInput.match(/^[1-3]$/);
    if (numMatch && finalBookNames.length > 0) {
      const index = parseInt(numMatch[0]) - 1;
      const selectedName = finalBookNames[index];
      if (selectedName) {
        await handleSelectBookName(selectedName.name);
        return;
      }
    }
    
    // 构思阶段特殊处理
    if (currentPhase === 'idea' && currentProject && !isWorkflowCompleted) {
      if (lowerInput.includes('一键生成')) {
        const ideas = [
          '一个程序员意外穿越到修仙世界，用代码思维修炼功法',
          '现代中医穿越到古代，用现代医学知识救死扶伤',
          '普通大学生获得系统，可以穿越各个小说世界完成任务',
        ];
        const randomIdea = ideas[Math.floor(Math.random() * ideas.length)];
        setPendingProject(prev => ({ ...prev, idea: randomIdea }));
        addMessage({
          id: generateMessageId(),
          fromAgent: COORDINATOR.name,
          content: `✨ 为您生成了一个构思：\n\n"${randomIdea}"\n\n请确认或提出您的想法`,
          timestamp: new Date(),
          type: 'chat',
        });
        return;
      } else {
        setPendingProject(prev => ({ ...prev, idea: userInput }));
        addMessage({
          id: generateMessageId(),
          fromAgent: COORDINATOR.name,
          content: `✅ 已记录您的构思：\n\n"${userInput}"\n\n即将进入书名讨论阶段...`,
          timestamp: new Date(),
          type: 'notification',
        });
        setPhaseConfirmed(true);
        setTimeout(() => startNextPhase(), 1000);
        return;
      }
    }
    
    if (!currentProject) {
      addMessage({
        id: generateMessageId(),
        fromAgent: COORDINATOR.name,
        content: '您还没有选择项目。请先点击左上角「新建项目」创建一个项目，或从左侧选择已有项目。',
        timestamp: new Date(),
        type: 'chat',
      });
      return;
    }

    // ========== 使用AI模型进行意图识别和分发 ==========
    try {
      const apiUrl = API_URL;
      
      // 调用AI意图识别
      const intentResult = await api.recognizeIntent({
        user_input: userInput,
        project_id: currentProject?.project_id,
        current_phase: currentPhase,
        has_chapters: chaptersList.length > 0,
      });
      
      // 显示AI的回复
      if (intentResult.reply) {
        addMessage({
          id: generateMessageId(),
          fromAgent: COORDINATOR.name,
          content: intentResult.reply,
          timestamp: new Date(),
          type: 'notification',
        });
      }
      
      // 根据AI返回的action执行操作
      const action = intentResult.action || intentResult.intent;
      const params = intentResult.params || {};
      
      switch (action) {
        case 'write':
          await handleWriteTask(userInput, apiUrl);
          break;
          
        case 'modify':
          // 检查是否是审核意见修改
          if (params.review_based && lastReviewResult) {
            await handleReviseChapter(
              lastReviewResult.volume, 
              lastReviewResult.chapter, 
              lastReviewResult.reviewContent
            );
          } else {
            await handleModifyTask(userInput, apiUrl);
          }
          break;
          
        case 'revise':
          // 根据审核意见修订
          if (lastReviewResult) {
            await handleReviseChapter(
              (params.volume as number) || lastReviewResult.volume,
              (params.chapter as number) || lastReviewResult.chapter,
              lastReviewResult.reviewContent
            );
          } else if (params.volume && params.chapter) {
            addMessage({
              id: generateMessageId(),
              fromAgent: COORDINATOR.name,
              content: `⚠️ 没有找到第${params.volume}卷第${params.chapter}章的审核结果。\n\n请先「审核」该章节，然后再修订。`,
              timestamp: new Date(),
              type: 'chat',
            });
          } else {
            addMessage({
              id: generateMessageId(),
              fromAgent: COORDINATOR.name,
              content: `⚠️ 没有找到最近的审核结果。\n\n请先输入「审核」对章节进行审核，然后再说「按照审核意见修改」。`,
              timestamp: new Date(),
              type: 'chat',
            });
          }
          break;
          
        case 'review':
          if (params.review_all) {
            // 审核全部章节
            if (chaptersList.length > 0) {
              await handleBatchReview(apiUrl);
            } else {
              addMessage({
                id: generateMessageId(),
                fromAgent: '校审',
                content: `📚 暂无章节可审核。\n\n请先撰写一些章节内容。`,
                timestamp: new Date(),
                type: 'task',
              });
            }
          } else {
            // 审核指定章节
            await handleReviewTask(userInput, apiUrl, params);
          }
          break;
          
        case 'batch_write':
          await handleBatchWrite(apiUrl);
          break;
          
        case 'worldview':
          await handleWorldTask(userInput, apiUrl);
          break;
          
        case 'character':
          await handleCharacterTask(userInput, apiUrl);
          break;
          
        case 'outline':
          await handleOutlineTask(userInput, apiUrl);
          break;
          
        case 'book_name':
          await discussBookName(userInput);
          break;
          
        case 'navigate':
          // 导航到下一阶段
          const navigateNextPhase = PHASE_ORDER[PHASE_ORDER.indexOf(currentPhase as WorkflowPhase) + 1];
          if (navigateNextPhase) {
            setCurrentPhase(navigateNextPhase);
            
            // 根据目标阶段给出反馈并自动触发相应操作
            if (navigateNextPhase === 'writing') {
              // 进入写作阶段，自动开始写第一章
              addMessage({
                id: generateMessageId(),
                fromAgent: COORDINATOR.name,
                content: `✨ 进入写作阶段！正在开始创作第一章...`,
                timestamp: new Date(),
                type: 'chat',
              });
              setTimeout(() => handleWriteTask('开始写第一章', apiUrl), 100);
            } else if (navigateNextPhase === 'review') {
              // 进入审核阶段，自动开始审核
              addMessage({
                id: generateMessageId(),
                fromAgent: COORDINATOR.name,
                content: `📋 进入审核阶段！正在开始审核章节...`,
                timestamp: new Date(),
                type: 'chat',
              });
              if (chaptersList.length > 0) {
                setTimeout(() => handleBatchReview(apiUrl), 100);
              }
            } else {
              // 其他阶段，给出简单反馈
              const phaseNames: Record<string, string> = {
                'worldview': '世界观构建',
                'character': '角色设计',
                'outline': '大纲规划'
              };
              addMessage({
                id: generateMessageId(),
                fromAgent: COORDINATOR.name,
                content: `📍 已进入${phaseNames[navigateNextPhase] || navigateNextPhase}阶段`,
                timestamp: new Date(),
                type: 'chat',
              });
            }
          }
          break;
          
        case 'rename_title':
          // 重命名章节标题
          if (params.volume && params.chapter && params.new_title) {
            await handleRenameTitle(
              params.volume as number,
              params.chapter as number,
              params.new_title as string
            );
          } else if (params.chapter && params.new_title) {
            // 如果没有指定卷号，默认第1卷
            await handleRenameTitle(1, params.chapter as number, params.new_title as string);
          } else {
            addMessage({
              id: generateMessageId(),
              fromAgent: COORDINATOR.name,
              content: `⚠️ 请指定章节号和新标题。\n\n例如：「把第3章改名为咸鱼翻身」`,
              timestamp: new Date(),
              type: 'chat',
            });
          }
          break;
          
        case 'regenerate_titles':
          // 重新生成所有标题
          await handleRegenerateTitles();
          break;
          
        case 'check':
          // 检查/查询数据
          await handleCheckRequest(userInput, params);
          break;
          
        case 'chat':
        default:
          await handleChat(userInput, apiUrl);
          break;
      }
    } catch (error) {
      console.error('处理错误:', error);
      addMessage({
        id: generateMessageId(),
        fromAgent: COORDINATOR.name,
        content: `⚠️ 处理您的请求时遇到问题：${(error as Error).message}\n\n请检查后端服务是否运行。`,
        timestamp: new Date(),
        type: 'chat',
      });
    }
  };

  // 处理修改章节任务
  const handleModifyTask = async (userInput: string, apiUrl: string) => {
    const lowerInput = userInput.toLowerCase();
    
    // 检查是否是"按照审核意见修改"类型的请求
    const isReviewBasedModify = lowerInput.includes('审核意见') || 
                                  lowerInput.includes('按审核') || 
                                  lowerInput.includes('根据审核') ||
                                  lowerInput.includes('按校审') ||
                                  lowerInput.includes('根据校审') ||
                                  (lowerInput.includes('审核') && lowerInput.includes('修改'));
    
    // 检查是否是批量修改
    const isBatchModify = lowerInput.includes('批量') || lowerInput.includes('全部') || lowerInput.includes('所有');
    
    // 如果是批量按审核意见修改
    if (isReviewBasedModify && isBatchModify) {
      if (reviewResultsList.length === 0) {
        addMessage({
          id: generateMessageId(),
          fromAgent: COORDINATOR.name,
          content: `⚠️ 没有找到审核结果。\n\n请先输入「审核全部章节」进行批量审核，然后再说「按照审核意见批量修改」。`,
          timestamp: new Date(),
          type: 'chat',
        });
        return;
      }
      
      // 批量修改所有有审核结果的章节
      await handleBatchRevise();
      return;
    }
    
    // 如果是审核意见修改但没有审核结果，给出提示
    if (isReviewBasedModify && !lastReviewResult) {
      addMessage({
        id: generateMessageId(),
        fromAgent: COORDINATOR.name,
        content: `⚠️ 没有找到最近的审核结果。\n\n请先输入「审核」对章节进行审核，然后再说「按照审核意见修改」。\n\n或者您可以明确告诉我修改的具体内容，例如：\n• 「修改第3章：增加主角心理描写」\n• 「修改第1卷第5章：调整对话风格」`,
        timestamp: new Date(),
        type: 'chat',
      });
      return;
    }
    
    // 解析卷号和章节号
    let volume = 1;
    let chapter = 1;
    let hasChapterSpecified = false;
    
    const volumeMatch = userInput.match(/卷(\d+)/);
    if (volumeMatch) {
      volume = parseInt(volumeMatch[1]);
      hasChapterSpecified = true;
    }
    
    const chapterMatch = userInput.match(/第(\d+)章/);
    if (chapterMatch) {
      chapter = parseInt(chapterMatch[1]);
      hasChapterSpecified = true;
    }
    
    // 如果是审核意见修改，且有最近审核结果
    if (isReviewBasedModify && lastReviewResult) {
      // 使用审核结果的章节信息
      if (!hasChapterSpecified) {
        volume = lastReviewResult.volume;
        chapter = lastReviewResult.chapter;
        hasChapterSpecified = true;
      }
    }
    
    // 如果没有指定章节，检查是否有最近章节或提示用户选择
    if (!hasChapterSpecified && chaptersList.length > 0) {
      // 使用最新章节
      const latestChapter = chaptersList.reduce((latest, current) => {
        if (current.volume > latest.volume) return current;
        if (current.volume === latest.volume && current.chapter > latest.chapter) return current;
        return latest;
      }, chaptersList[0]);
      volume = latestChapter.volume;
      chapter = latestChapter.chapter;
    }
    
    // 提取修改指令 - 支持多种格式
    let modifyInstruction = userInput;
    
    // 如果是审核意见修改，且有最近审核结果，使用修订API（提供预览功能）
    if (isReviewBasedModify && lastReviewResult) {
      // 使用审核结果的章节信息
      if (!hasChapterSpecified) {
        volume = lastReviewResult.volume;
        chapter = lastReviewResult.chapter;
      }
      // 调用修订函数（带预览）
      await handleReviseChapter(volume, chapter, lastReviewResult.reviewContent);
      return;
    } else {
      // 尝试提取冒号后的内容
      const colonMatch = userInput.match(/[：:]\s*(.+)$/);
      if (colonMatch) {
        modifyInstruction = colonMatch[1];
      } else {
        // 移除常见的触发词
        modifyInstruction = userInput
          .replace(/让笔墨修改/g, '')
          .replace(/请笔墨修改/g, '')
          .replace(/修改第?\d*章?/g, '')
          .replace(/修改文章/g, '')
          .replace(/修改内容/g, '')
          .replace(/修改/g, '')
          .trim();
      }
    }
    
    if (!modifyInstruction || modifyInstruction.trim() === '') {
      modifyInstruction = '优化文章内容';
    }
    
    setIsWriting(true);
    updateAgentStatus('bimo', 'working');
    
    const progressMsgId = generateMessageId();
    addMessage({
      id: progressMsgId,
      fromAgent: COORDINATOR.name,
      content: `📝 已将修改任务分配给【笔墨】...\n\n**目标**：第${volume}卷第${chapter}章\n**修改指令**：${modifyInstruction.length > 200 ? modifyInstruction.substring(0, 200) + '...' : modifyInstruction}\n\n⏳ 正在读取原文并修改，请稍候...`,
      timestamp: new Date(),
      type: 'task',
    });

    try {
      const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null;
      
      const response = await fetch(`${apiUrl}/projects/${currentProject?.project_id}/chapters/${volume}/${chapter}/modify`, {
        method: 'PUT',
        headers: { 
          'Content-Type': 'application/json',
          ...(token ? { 'Authorization': `Bearer ${token}` } : {})
        },
        body: JSON.stringify({
          project_id: currentProject?.project_id,
          volume,
          chapter,
          modify_instruction: modifyInstruction,
        }),
      });
      
      const result = await response.json();
      
      if (result.success && result.content) {
        setChapterContent(result.content);
        
        // 显示修改结果
        const resultMsgId = generateMessageId();
        updateMessage(progressMsgId, {
          content: `✅ 第${volume}卷第${chapter}章修改完成！\n\n**修改指令**：${modifyInstruction}\n**新字数**：${result.word_count} 字\n\n点击下方查看完整修改结果 👇`,
        });
        
        // 添加完整结果消息
        addMessage({
          id: resultMsgId,
          fromAgent: '笔墨',
          content: `📖 **修改结果**\n\n---\n${result.content.substring(0, 500)}${result.content.length > 500 ? '...\n\n*(内容过长，仅显示前500字)*' : ''}`,
          timestamp: new Date(),
          type: 'chat',
        });
        
        // 刷新左侧章节目录
        loadChaptersList();
      } else {
        throw new Error(result.error || '修改失败');
      }
    } catch (error) {
      console.error('章节修改错误:', error);
      updateMessage(progressMsgId, {
        content: `⚠️ 章节修改遇到问题：${(error as Error).message}\n\n可能是后端服务未启动或该章节不存在。\n\n您可以：\n1. 检查后端服务是否运行\n2. 指定具体的章节号，如「修改第1章：...」`,
      });
    } finally {
      setIsWriting(false);
      updateAgentStatus('bimo', 'completed');
    }
  };

  // 处理写作任务
  const handleWriteTask = async (userInput: string, apiUrl: string) => {
    setIsWriting(true);
    setTaskTimeout(false);
    updateAgentStatus('bimo', 'working');
    
    // 创建新的 AbortController
    abortControllerRef.current = new AbortController();
    
    // 解析卷号和章节号
    let volume = 1;
    let chapter = 1;
    
    const volumeMatch = userInput.match(/卷(\d+)/);
    if (volumeMatch) {
      volume = parseInt(volumeMatch[1]);
    }
    
    const chapterMatch = userInput.match(/第(\d+)章/);
    if (chapterMatch) {
      chapter = parseInt(chapterMatch[1]);
    }
    
    // 保存任务参数用于重试
    setLastTaskParams({
      type: 'write',
      params: { userInput, apiUrl, volume, chapter }
    });

    addMessage({
      id: generateMessageId(),
      fromAgent: COORDINATOR.name,
      content: `📝 已将写作任务分配给【笔墨】...\n\n**目标**：第${volume}卷第${chapter}章\n\n⏳ 预计等待 30-60 秒，正在创作中...`,
      timestamp: new Date(),
      type: 'task',
    });
    
    // 设置超时定时器
    const timeoutId = setTimeout(() => {
      if (isWriting) {
        setTaskTimeout(true);
        addMessage({
          id: generateMessageId(),
          fromAgent: COORDINATOR.name,
          content: `⏱️ **任务响应时间较长**\n\n第${volume}卷第${chapter}章创作仍在进行中，AI可能正在处理复杂内容。\n\n您可以：\n• 继续等待（AI会完成创作）\n• 输入「停止」取消当前任务\n• 输入「重试」重新开始`,
          timestamp: new Date(),
          type: 'notification',
        });
      }
    }, TASK_TIMEOUT * 1000);

    try {
      const response = await fetch(`${apiUrl}/projects/${currentProject?.project_id}/chapters`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          project_id: currentProject?.project_id,
          volume,
          chapter,
          outline: userInput,
        }),
        signal: abortControllerRef.current.signal,
      });
      
      clearTimeout(timeoutId);
      const result = await response.json();
      
      if (result.success && result.content) {
        setChapterContent(result.content);
        addMessage({
          id: generateMessageId(),
          fromAgent: '笔墨',
          content: `✅ 第${volume}卷第${chapter}章撰写完成！共 ${result.word_count} 字\n\n---\n${result.content.substring(0, 200)}...`,
          timestamp: new Date(),
          type: 'chat',
        });
        // 刷新左侧章节目录
        loadChaptersList();
        // 如果当前在大纲阶段，自动切换到写作阶段
        if (currentPhase === 'outline') {
          setCurrentPhase('writing');
        }
      } else {
        throw new Error(result.error || '生成失败');
      }
    } catch (error: any) {
      clearTimeout(timeoutId);
      console.error('章节撰写错误:', error);
      // 如果是用户主动取消，不显示错误信息
      if (error.name === 'AbortError') {
        addMessage({
          id: generateMessageId(),
          fromAgent: '笔墨',
          content: `⏹️ 写作已取消。`,
          timestamp: new Date(),
          type: 'chat',
        });
      } else {
        addMessage({
          id: generateMessageId(),
          fromAgent: '笔墨',
          content: `⚠️ 章节撰写遇到问题：${(error as Error).message}\n\n可能是后端服务未启动或网络问题。\n\n请检查后端服务是否运行。\n\n💡 输入「重试」可以重新开始。`,
          timestamp: new Date(),
          type: 'chat',
        });
      }
    } finally {
      setIsWriting(false);
      setTaskTimeout(false);
      updateAgentStatus('bimo', 'completed');
      abortControllerRef.current = null;
      sendGuideMessage('writing', '笔墨');
    }
  };

  // 流式审核章节 (SSE流式响应，展示中间过程)
  const handleReviewTask = async (userInput: string, apiUrl: string, params: any = {}) => {
    setIsProcessing(true);
    updateAgentStatus('jiaoshen', 'working');
    
    // 创建新的 AbortController
    abortControllerRef.current = new AbortController();
    
    // 解析卷号和章节号
    let volume = params.volume || 1;
    let chapter = params.chapter || 1;
    
    const volumeMatch = userInput.match(/卷(\d+)/);
    if (volumeMatch) {
      volume = parseInt(volumeMatch[1]);
    }
    
    const chapterMatch = userInput.match(/第(\d+)章/);
    if (chapterMatch) {
      chapter = parseInt(chapterMatch[1]);
    }
    
    // 如果没有指定章节，使用最新章节
    if (!volumeMatch && !chapterMatch && chaptersList.length > 0) {
      const latestChapter = chaptersList.reduce((latest, current) => {
        if (current.volume > latest.volume) return current;
        if (current.volume === latest.volume && current.chapter > latest.chapter) return current;
        return latest;
      }, chaptersList[0]);
      volume = latestChapter.volume;
      chapter = latestChapter.chapter;
    }
    
    const progressMsgId = generateMessageId();
    addMessage({
      id: progressMsgId,
      fromAgent: '校审',
      content: `📝 开始审核第${volume}卷第${chapter}章...\n\n⏳ 预计等待 20-40 秒，正在初始化审核流程...`,
      timestamp: new Date(),
      type: 'task',
    });

    try {
      const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null;
      
      const response = await fetch(`${apiUrl}/projects/${currentProject?.project_id}/review-stream`, {
        method: 'POST',
        headers: { 
          'Content-Type': 'application/json',
          ...(token ? { 'Authorization': `Bearer ${token}` } : {})
        },
        body: JSON.stringify({
          volume,
          chapter,
          review_type: 'text',
        }),
        signal: abortControllerRef.current.signal,
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const reader = response.body?.getReader();
      if (!reader) {
        throw new Error('无法获取响应流');
      }

      const decoder = new TextDecoder();
      let buffer = '';
      let currentStep = 0;
      let totalSteps = 5;
      let reviewContent = '';

      while (true) {
        const { done, value } = await reader.read();
        
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const data = JSON.parse(line.slice(6));
              
              switch (data.event) {
                case 'start':
                  updateMessage(progressMsgId, {
                    content: `📝 校审工作开始！\n\n**目标**：第${volume}卷第${chapter}章\n\n正在初始化...`,
                  });
                  break;
                  
                case 'progress':
                  currentStep = data.step;
                  totalSteps = data.total_steps;
                  updateMessage(progressMsgId, {
                    content: `📝 校审工作进行中...\n\n**进度**：${data.step}/${data.total_steps} - ${data.message}`,
                  });
                  break;
                  
                case 'info':
                  updateMessage(progressMsgId, {
                    content: `📝 校审工作进行中...\n\n**进度**：${currentStep}/${totalSteps}\n**信息**：${data.message}`,
                  });
                  break;
                  
                case 'warning':
                  updateMessage(progressMsgId, {
                    content: `📝 校审工作进行中...\n\n**进度**：${currentStep}/${totalSteps}\n⚠️ ${data.message}`,
                  });
                  break;
                  
                case 'complete':
                  reviewContent = data.review || '';
                  const score = data.score || 85;
                  const issues = data.quick_issues || [];
                  const chars = data.referenced_characters || [];
                  
                  // 保存审核结果到状态，供后续修改请求使用
                  setLastReviewResult({
                    volume,
                    chapter,
                    score,
                    issues,
                    reviewContent,
                    timestamp: Date.now(),
                  });
                  
                  let resultMsg = `✅ 校审工作完成！\n\n**审核评分**：${score}分\n`;
                  if (issues.length > 0) {
                    resultMsg += `\n**快速预检问题**：\n${issues.map((i: string) => `- ${i}`).join('\n')}\n`;
                  }
                  if (chars.length > 0) {
                    resultMsg += `\n**涉及角色**：${chars.join('、')}\n`;
                  }
                  resultMsg += `\n---\n\n## 审核报告\n\n${reviewContent}`;
                  resultMsg += `\n\n---\n\n💡 **下一步操作**：\n- 输入「按照审核意见修改」自动修订章节\n- 或输入具体修改指令进行手动调整`;
                  
                  updateMessage(progressMsgId, {
                    content: resultMsg,
                  });
                  break;
                  
                case 'error':
                  throw new Error(data.message);
              }
            } catch (parseError) {
              console.error('解析SSE数据错误:', parseError, line);
            }
          }
        }
      }
      
    } catch (error: any) {
      console.error('审核错误:', error);
      // 如果是用户主动取消，不显示错误信息
      if (error.name === 'AbortError') {
        updateMessage(progressMsgId, {
          content: `⏹️ 审核已取消。`,
        });
      } else {
        updateMessage(progressMsgId, {
          content: `⚠️ 审核遇到问题：${(error as Error).message}\n\n可能是后端服务未启动或网络问题。\n\n请检查后端服务是否运行。`,
        });
      }
    } finally {
      setIsProcessing(false);
      updateAgentStatus('jiaoshen', 'completed');
      abortControllerRef.current = null;
    }
  };

  // 批量审核所有章节
  const handleBatchReview = async (apiUrl: string) => {
    setIsProcessing(true);
    updateAgentStatus('jiaoshen', 'working');
    
    if (chaptersList.length === 0) {
      addMessage({
        id: generateMessageId(),
        fromAgent: '校审',
        content: `📚 暂无章节可审核。\n\n请先撰写一些章节内容。`,
        timestamp: new Date(),
        type: 'task',
      });
      setIsProcessing(false);
      updateAgentStatus('jiaoshen', 'idle');
      return;
    }
    
    const totalChapters = chaptersList.length;
    let reviewedCount = 0;
    let totalScore = 0;
    let allIssues: string[] = [];
    
    const progressMsgId = generateMessageId();
    addMessage({
      id: progressMsgId,
      fromAgent: '校审',
      content: `📝 开始批量审核全部章节...\n\n共 ${totalChapters} 章待审核，请稍候...`,
      timestamp: new Date(),
      type: 'task',
    });

    // 按卷和章节排序
    const sortedChapters = [...chaptersList].sort((a, b) => {
      if (a.volume !== b.volume) return a.volume - b.volume;
      return a.chapter - b.chapter;
    });

    for (const chapterItem of sortedChapters) {
      try {
        updateMessage(progressMsgId, {
          content: `📝 批量审核进行中...\n\n**进度**：${reviewedCount + 1}/${totalChapters}\n**正在审核**：第${chapterItem.volume}卷第${chapterItem.chapter}章`,
        });
        
        const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null;

        const response = await fetch(`${apiUrl}/projects/${currentProject?.project_id}/review-stream`, {
          method: 'POST',
          headers: { 
            'Content-Type': 'application/json',
            ...(token ? { 'Authorization': `Bearer ${token}` } : {})
          },
          body: JSON.stringify({
            volume: chapterItem.volume,
            chapter: chapterItem.chapter,
            review_type: 'text',
          }),
        });

        if (!response.ok) {
          console.error(`审核第${chapterItem.volume}卷第${chapterItem.chapter}章失败`);
          continue;
        }

        const reader = response.body?.getReader();
        if (!reader) continue;

        const decoder = new TextDecoder();
        let buffer = '';
        let chapterScore = 85;
        let chapterIssues: string[] = [];

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split('\n');
          buffer = lines.pop() || '';

          for (const line of lines) {
            if (line.startsWith('data: ')) {
              try {
                const data = JSON.parse(line.slice(6));
                if (data.event === 'complete') {
                  chapterScore = data.score || 85;
                  chapterIssues = data.quick_issues || [];
                  // 保存审核结果到列表
                  const newResult = {
                    volume: chapterItem.volume,
                    chapter: chapterItem.chapter,
                    score: chapterScore,
                    issues: chapterIssues,
                    reviewContent: data.review || '',
                    timestamp: Date.now(),
                  };
                  setLastReviewResult(newResult);
                  // 添加到审核结果列表（避免重复）
                  setReviewResultsList(prev => {
                    const filtered = prev.filter(r => 
                      !(r.volume === newResult.volume && r.chapter === newResult.chapter)
                    );
                    return [...filtered, newResult];
                  });
                }
              } catch (e) {
                // 忽略解析错误
              }
            }
          }
        }

        reviewedCount++;
        totalScore += chapterScore;
        allIssues = [...allIssues, ...chapterIssues];

      } catch (error) {
        console.error(`审核第${chapterItem.volume}卷第${chapterItem.chapter}章出错:`, error);
      }
    }

    // 生成总结报告
    const avgScore = reviewedCount > 0 ? Math.round(totalScore / reviewedCount) : 0;
    const uniqueIssues = [...new Set(allIssues)].slice(0, 10);

    let summaryMsg = `✅ 批量审核完成！\n\n**审核统计**：\n- 已审核：${reviewedCount}/${totalChapters} 章\n- 平均评分：${avgScore} 分\n`;
    
    if (uniqueIssues.length > 0) {
      summaryMsg += `\n**发现的主要问题**：\n${uniqueIssues.map(i => `- ${i}`).join('\n')}\n`;
    }
    
    summaryMsg += `\n💡 您可以：\n- 输入「按照审核意见修改」来修正问题\n- 输入「重新审核第X章」单独审核某章\n- 审核已完成，可以结束创作或继续优化`;

    updateMessage(progressMsgId, {
      content: summaryMsg,
    });

    setIsProcessing(false);
    updateAgentStatus('jiaoshen', 'completed');
    
    // 更新工作流阶段到审核
    setCurrentPhase('review');
    
    // 重新加载章节列表以刷新审核状态
    if (currentProject?.project_id) {
      loadChaptersList(currentProject.project_id);
      // 重新加载项目信息以刷新状态
      loadProject(currentProject.project_id);
    }
  };

  // 批量根据审核意见修订章节
  const handleBatchRevise = async () => {
    if (reviewResultsList.length === 0) return;
    
    const apiUrl = API_URL;
    setIsProcessing(true);
    updateAgentStatus('bimo', 'working');
    
    const totalChapters = reviewResultsList.length;
    let revisedCount = 0;
    let successCount = 0;
    
    const progressMsgId = generateMessageId();
    addMessage({
      id: progressMsgId,
      fromAgent: '笔墨',
      content: `📝 开始批量修订章节...\n\n共 ${totalChapters} 章待修订，请稍候...`,
      timestamp: new Date(),
      type: 'task',
    });
    
    // 按卷和章节排序
    const sortedResults = [...reviewResultsList].sort((a, b) => {
      if (a.volume !== b.volume) return a.volume - b.volume;
      return a.chapter - b.chapter;
    });
    
    for (const result of sortedResults) {
      try {
        updateMessage(progressMsgId, {
          content: `📝 批量修订进行中...\n\n**进度**：${revisedCount + 1}/${totalChapters}\n**正在修订**：第${result.volume}卷第${result.chapter}章`,
        });
        
        // 获取认证 token
        const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null;
        
        // 调用修订API
        const response = await fetch(`${apiUrl}/projects/${currentProject?.project_id}/chapters/${result.volume}/${result.chapter}/revise`, {
          method: 'POST',
          headers: { 
            'Content-Type': 'application/json',
            ...(token ? { 'Authorization': `Bearer ${token}` } : {})
          },
          body: JSON.stringify({
            review_report: result.reviewContent,
          }),
        });
        
        const revResult = await response.json();
        
        if (revResult.success) {
          // 自动确认保存
          const confirmResponse = await fetch(`${apiUrl}/projects/${currentProject?.project_id}/chapters/${result.volume}/${result.chapter}/confirm-revision`, {
            method: 'POST',
            headers: { 
              'Content-Type': 'application/json',
              ...(token ? { 'Authorization': `Bearer ${token}` } : {})
            },
            body: JSON.stringify({
              revised_content: revResult.revised_content,
            }),
          });
          
          const confirmResult = await confirmResponse.json();
          if (confirmResult.success) {
            successCount++;
          }
        }
      } catch (error) {
        console.error(`修订第${result.volume}卷第${result.chapter}章出错:`, error);
      }
      
      revisedCount++;
    }
    
    // 完成总结
    updateMessage(progressMsgId, {
      content: `✅ 批量修订完成！\n\n**修订统计**：\n- 成功修订：${successCount}/${totalChapters} 章\n\n💡 修订后的章节已自动保存，您可以重新审核或继续创作。`,
    });
    
    setIsProcessing(false);
    updateAgentStatus('bimo', 'completed');
    
    // 刷新章节列表
    if (currentProject?.project_id) {
      loadChaptersList(currentProject.project_id);
    }
    
    // 清空审核结果列表
    setReviewResultsList([]);
  };

  // 根据审核意见修订章节（预览模式）
  const handleReviseChapter = async (volume: number, chapter: number, reviewReport: string) => {
    const apiUrl = API_URL;
    
    // 设置加载状态
    setRevisionPreview({
      volume,
      chapter,
      originalContent: '',
      revisedContent: '',
      originalWordCount: 0,
      revisedWordCount: 0,
      reviewScore: 0,
      loading: true,
    });
    
    updateAgentStatus('bimo', 'working');
    
    const progressMsgId = generateMessageId();
    addMessage({
      id: progressMsgId,
      fromAgent: '笔墨',
      content: `📝 正在根据审核意见修订第${volume}卷第${chapter}章...\n\n请稍候...`,
      timestamp: new Date(),
      type: 'task',
    });

    try {
      const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null;
      
      const response = await fetch(`${apiUrl}/projects/${currentProject?.project_id}/chapters/${volume}/${chapter}/revise`, {
        method: 'POST',
        headers: { 
          'Content-Type': 'application/json',
          ...(token ? { 'Authorization': `Bearer ${token}` } : {})
        },
        body: JSON.stringify({
          review_report: reviewReport,
        }),
      });

      const result = await response.json();

      if (result.success) {
        // 更新修订预览状态
        setRevisionPreview({
          volume,
          chapter,
          originalContent: result.original_content,
          revisedContent: result.revised_content,
          originalWordCount: result.original_word_count,
          revisedWordCount: result.revised_word_count,
          reviewScore: result.review_score,
          loading: false,
        });
        
        updateMessage(progressMsgId, {
          content: `✅ 修订完成！\n\n**修订预览**：\n- 原字数：${result.original_word_count} 字\n- 新字数：${result.revised_word_count} 字\n- 自审评分：${result.review_score} 分\n\n请在右侧面板中查看修订对比，确认后保存。`,
        });
      } else {
        throw new Error(result.error || '修订失败');
      }
    } catch (error) {
      console.error('章节修订错误:', error);
      setRevisionPreview(null);
      updateMessage(progressMsgId, {
        content: `⚠️ 章节修订遇到问题：${(error as Error).message}\n\n请检查后端服务是否运行。`,
      });
    } finally {
      updateAgentStatus('bimo', 'completed');
    }
  };

  // 确认并保存修订
  const handleConfirmRevision = async () => {
    if (!revisionPreview) return;
    
    const apiUrl = API_URL;
    const { volume, chapter, revisedContent } = revisionPreview;
    
    setIsProcessing(true);
    
    const progressMsgId = generateMessageId();
    addMessage({
      id: progressMsgId,
      fromAgent: '笔墨',
      content: `💾 正在保存修订内容...`,
      timestamp: new Date(),
      type: 'task',
    });

    try {
      const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null;
      
      const response = await fetch(`${apiUrl}/projects/${currentProject?.project_id}/chapters/${volume}/${chapter}/confirm-revision`, {
        method: 'POST',
        headers: { 
          'Content-Type': 'application/json',
          ...(token ? { 'Authorization': `Bearer ${token}` } : {})
        },
        body: JSON.stringify({
          revised_content: revisedContent,
        }),
      });

      const result = await response.json();

      if (result.success) {
        updateMessage(progressMsgId, {
          content: `✅ 修订已保存！\n\n**章节**：第${volume}卷第${chapter}章\n**字数**：${result.word_count} 字\n**备份文件**：${result.backup_file}\n\n原文件已自动备份。`,
        });
        
        // 清除修订预览状态
        setRevisionPreview(null);
        
        // 刷新章节列表
        if (currentProject?.project_id) {
          loadChaptersList(currentProject.project_id);
        }
        
        // 清除审核结果缓存
        setLastReviewResult(null);
      } else {
        throw new Error(result.error || '保存失败');
      }
    } catch (error) {
      console.error('保存修订错误:', error);
      updateMessage(progressMsgId, {
        content: `⚠️ 保存修订遇到问题：${(error as Error).message}`,
      });
    } finally {
      setIsProcessing(false);
    }
  };

  // 取消修订
  const handleCancelRevision = () => {
    setRevisionPreview(null);
    addMessage({
      id: generateMessageId(),
      fromAgent: COORDINATOR.name,
      content: `❌ 已取消修订，原文保持不变。`,
      timestamp: new Date(),
      type: 'notification',
    });
  };

  // 批量写作所有剩余章节 (SSE流式响应)
  const handleBatchWrite = async (apiUrl: string) => {
    setIsWriting(true);
    updateAgentStatus('bimo', 'working');
    
    // 进度跟踪
    const progressMessageId = generateMessageId();
    let writtenCount = 0;
    let totalWords = 0;
    let totalPlanned = 0;
    let lastError: string | null = null;
    
    addMessage({
      id: progressMessageId,
      fromAgent: COORDINATOR.name,
      content: '📚 已将批量写作任务分配给【笔墨】，正在撰写所有剩余章节...\n\n正在初始化...',
      timestamp: new Date(),
      type: 'task',
    });

    try {
      const response = await fetch(`${apiUrl}/projects/${currentProject?.project_id}/chapters/batch`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({}),
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const reader = response.body?.getReader();
      if (!reader) {
        throw new Error('无法获取响应流');
      }

      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || ''; // 保留最后一个不完整的行

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const data = JSON.parse(line.slice(6));
              
              switch (data.event) {
                case 'start':
                  totalPlanned = data.total;
                  updateMessage(progressMessageId, {
                    content: `📚 批量写作开始！\n\n共 ${data.total} 章待撰写，请耐心等待...\n\n进度：准备中...`,
                  });
                  break;
                  
                case 'chapter_complete':
                  writtenCount = data.progress;
                  totalWords += data.words;
                  updateMessage(progressMessageId, {
                    content: `📚 批量写作进行中...\n\n**进度**：${data.progress}/${data.total} 章\n**最新完成**：卷${data.volume}第${data.chapter}章《${data.title}》(${data.words}字)\n**累计字数**：${totalWords.toLocaleString()} 字`,
                  });
                  break;
                  
                case 'chapter_error':
                  lastError = data.error;
                  updateMessage(progressMessageId, {
                    content: `📚 批量写作进行中...\n\n**进度**：${data.progress}/${data.total} 章\n⚠️ 最近错误：${data.error}\n**累计字数**：${totalWords.toLocaleString()} 字`,
                  });
                  break;
                  
                case 'complete':
                  if (data.written_count === 0) {
                    updateMessage(progressMessageId, {
                      content: `✅ ${data.message}\n\n所有章节已完成！您可以进入审核阶段。`,
                    });
                  } else {
                    updateMessage(progressMessageId, {
                      content: `🎉 批量写作完成！\n\n**完成情况**：\n- 已撰写：${data.written_count}/${data.total_planned} 章\n- 总字数：${data.total_words?.toLocaleString() || totalWords.toLocaleString()} 字\n\n${data.errors && data.errors.length > 0 ? `⚠️ 部分章节出错：\n${data.errors.slice(0, 5).join('\n')}` : '✅ 所有章节均已成功撰写！'}\n\n您可以：\n• 输入「审核」进入审核阶段\n• 输入「查看章节」查看已完成的章节`,
                    });
                  }
                  break;
                  
                case 'error':
                  throw new Error(data.message);
              }
            } catch (parseError) {
              console.error('解析SSE数据错误:', parseError, line);
            }
          }
        }
      }
      
      // 更新项目字数并刷新章节列表
      if (currentProject && writtenCount > 0) {
        loadProject(currentProject.project_id);
      }
      // 刷新左侧章节目录
      loadChaptersList();
      // 如果当前在大纲阶段，自动切换到写作阶段
      if (currentPhase === 'outline') {
        setCurrentPhase('writing');
      }
      
    } catch (error) {
      console.error('批量写作错误:', error)
      updateMessage(progressMessageId, {
        content: `⚠️ 批量写作遇到问题：${(error as Error).message}\n\n可能是后端服务未启动或网络问题。\n\n请检查后端服务是否运行，或尝试单章写作。`,
      });
    } finally {
      setIsWriting(false);
      updateAgentStatus('bimo', 'completed');
    }
  };

  // 重命名单个章节标题
  const handleRenameTitle = async (volume: number, chapter: number, newTitle: string) => {
    if (!currentProject?.project_id) return;
    
    setIsWriting(true);
    
    try {
      const result = await api.renameChapterTitle(currentProject.project_id, volume, chapter, newTitle);
      
      if (result.success) {
        // 关闭弹窗
        setRenameChapter(null);
        
        addMessage({
          id: generateMessageId(),
          fromAgent: COORDINATOR.name,
          content: `✅ 章节标题已更新\n\n第${volume}卷第${chapter}章：${result.old_title} → **${newTitle}**`,
          timestamp: new Date(),
          type: 'task',
        });
        
        // 刷新章节列表
        loadChaptersList(currentProject.project_id);
      } else {
        addMessage({
          id: generateMessageId(),
          fromAgent: COORDINATOR.name,
          content: `⚠️ 重命名失败：${result.message || '未知错误'}`,
          timestamp: new Date(),
          type: 'chat',
        });
      }
    } catch (error) {
      addMessage({
        id: generateMessageId(),
        fromAgent: COORDINATOR.name,
        content: `⚠️ 重命名失败：${(error as Error).message}`,
        timestamp: new Date(),
        type: 'chat',
      });
    } finally {
      setIsWriting(false);
    }
  };

  // 计算文本差异（行级对比）
  const computeDiff = (original: string, revised: string) => {
    const originalLines = original.split('\n');
    const revisedLines = revised.split('\n');
    
    // 简单的LCS差异算法
    const result: Array<{
      type: 'same' | 'deleted' | 'added' | 'modified';
      originalLine?: string;
      revisedLine?: string;
      originalIndex?: number;
      revisedIndex?: number;
    }> = [];
    
    // 使用简化的差异算法：逐行比较
    let i = 0, j = 0;
    const maxLen = Math.max(originalLines.length, revisedLines.length);
    
    while (i < originalLines.length || j < revisedLines.length) {
      const origLine = originalLines[i];
      const revLine = revisedLines[j];
      
      if (i >= originalLines.length) {
        // 原文已结束，修订版还有内容 = 新增
        result.push({ type: 'added', revisedLine: revLine, revisedIndex: j });
        j++;
      } else if (j >= revisedLines.length) {
        // 修订版已结束，原文还有内容 = 删除
        result.push({ type: 'deleted', originalLine: origLine, originalIndex: i });
        i++;
      } else if (origLine === revLine) {
        // 相同行
        result.push({ type: 'same', originalLine: origLine, revisedLine: revLine, originalIndex: i, revisedIndex: j });
        i++;
        j++;
      } else {
        // 不同，检查是否是修改还是删除+新增
        // 检查原文下一行是否匹配修订版当前行
        const origNextMatch = originalLines.slice(i + 1, i + 3).includes(revLine);
        const revNextMatch = revisedLines.slice(j + 1, j + 3).includes(origLine);
        
        if (origNextMatch) {
          // 原文当前行被删除
          result.push({ type: 'deleted', originalLine: origLine, originalIndex: i });
          i++;
        } else if (revNextMatch) {
          // 修订版当前行是新增
          result.push({ type: 'added', revisedLine: revLine, revisedIndex: j });
          j++;
        } else {
          // 视为修改
          result.push({ type: 'modified', originalLine: origLine, revisedLine: revLine, originalIndex: i, revisedIndex: j });
          i++;
          j++;
        }
      }
    }
    
    return result;
  };

  // 处理检查/查询请求
  const handleCheckRequest = async (userInput: string, params: Record<string, unknown>) => {
    const checkType = params.check_type as string || '';
    const query = params.query as string || userInput;
    
    // 检查主角名字相关的问题
    if (query.includes('主角') || query.includes('萧远行') || checkType === 'protagonist') {
      if (!currentProject?.project_id) {
        addMessage({
          id: generateMessageId(),
          fromAgent: COORDINATOR.name,
          content: `⚠️ 请先选择一个项目`,
          timestamp: new Date(),
          type: 'chat',
        });
        return;
      }
      
      setIsWriting(true);
      
      try {
        const result = await api.checkProtagonistName(currentProject.project_id);
        
        if (result.success) {
          if (result.issues.length === 0) {
            addMessage({
              id: generateMessageId(),
              fromAgent: COORDINATOR.name,
              content: `✅ 检查完成\n\n当前项目主角名字：**${result.correct_protagonist}**\n\n所有章节的主角名字都正确，没有发现问题。`,
              timestamp: new Date(),
              type: 'task',
            });
          } else {
            const issueList = result.issues.map(issue => 
              `- 第${issue.volume}卷第${issue.chapter}章 第${issue.line}行：使用了「${issue.wrong_name}」应为「${issue.correct_name}」`
            ).join('\n');
            
            addMessage({
              id: generateMessageId(),
              fromAgent: COORDINATOR.name,
              content: `📋 检查完成\n\n发现 **${result.issue_count}** 处主角名字问题：\n\n${issueList}\n\n您可以说「修改第X章」来修正这些问题。`,
              timestamp: new Date(),
              type: 'task',
            });
          }
        }
      } catch (error) {
        addMessage({
          id: generateMessageId(),
          fromAgent: COORDINATOR.name,
          content: `⚠️ 检查失败：${(error as Error).message}`,
          timestamp: new Date(),
          type: 'chat',
        });
      } finally {
        setIsWriting(false);
      }
      return;
    }
    
    // 通用检查回复
    addMessage({
      id: generateMessageId(),
      fromAgent: COORDINATOR.name,
      content: `📋 我理解您想要检查：${query}

请告诉我更具体的需求，例如：
- 「检查主角名字」- 检查主角名字一致性
- 「审核第X章」- 检查章节质量`,
      timestamp: new Date(),
      type: 'chat',
    });
  };

  // 重新生成所有章节标题
  const handleRegenerateTitles = async () => {
    if (!currentProject?.project_id) return;
    
    setIsWriting(true);
    
    const progressMsgId = generateMessageId();
    addMessage({
      id: progressMsgId,
      fromAgent: COORDINATOR.name,
      content: `🔄 正在重新生成所有章节标题，请稍候...`,
      timestamp: new Date(),
      type: 'task',
    });
    
    try {
      const result = await api.fixChapterTitles(currentProject.project_id, { force: true });
      
      if (result.success) {
        updateMessage(progressMsgId, {
          content: `✅ 标题生成完成\n\n成功重新生成了 **${result.fixed}** 个章节标题。`,
        });
        
        // 刷新章节列表
        loadChaptersList(currentProject.project_id);
      } else {
        updateMessage(progressMsgId, {
          content: `⚠️ 标题生成失败：${result.message}`,
        });
      }
    } catch (error) {
      updateMessage(progressMsgId, {
        content: `⚠️ 标题生成失败：${(error as Error).message}`,
      });
    } finally {
      setIsWriting(false);
    }
  };

  // 处理世界观任务
  const handleWorldTask = async (userInput: string, apiUrl: string) => {
    updateAgentStatus('shijian', 'working');
    
    addMessage({
      id: generateMessageId(),
      fromAgent: COORDINATOR.name,
      content: '🌍 已将世界观任务分配给【世建】，正在构建中...',
      timestamp: new Date(),
      type: 'task',
    });

    try {
      // 解析用户输入中的时代和设定
      let era = '';
      let setting = '';
      let specialNotes = '';
      
      // 尝试解析时代
      const eraMatch = userInput.match(/时代[：:]?\s*["「『]?([^"「」『』\n]+)["」』]?/);
      if (eraMatch) {
        era = eraMatch[1].trim();
      }
      
      // 尝试解析设定
      const settingMatch = userInput.match(/设定[：:]?\s*["「『]?([^"「」『』\n]+)["」』]?/);
      if (settingMatch) {
        setting = settingMatch[1].trim();
      }
      
      // 剩余内容作为特殊说明
      specialNotes = userInput
        .replace(/时代[：:]?\s*["「『]?[^"「」『』\n]+["」』]?/g, '')
        .replace(/设定[：:]?\s*["「『]?[^"「」『』\n]+["」』]?/g, '')
        .trim();

      const response = await fetch(`${apiUrl}/projects/${currentProject?.project_id}/world-building`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          project_id: currentProject?.project_id,
          era,
          setting,
          special_notes: specialNotes || userInput,
        }),
      });

      const result = await response.json();

      if (result.success && result.content) {
        const worldPreview = result.content.length > 1500
          ? result.content.substring(0, 1500) + '\n\n...（世界观已保存）'
          : result.content;
        
        addMessage({
          id: generateMessageId(),
          fromAgent: '世建',
          content: `✅ 世界观构建完成！\n\n---\n${worldPreview}`,
          timestamp: new Date(),
          type: 'chat',
        });
      } else {
        throw new Error(result.error || '生成失败');
      }
    } catch (error) {
      console.error('世界观构建错误:', error);
      addMessage({
        id: generateMessageId(),
        fromAgent: '世建',
        content: `⚠️ 世界观构建遇到问题：${(error as Error).message}\n\n可能是后端服务未启动或网络问题。\n\n请检查后端服务是否运行。`,
        timestamp: new Date(),
        type: 'chat',
      });
    } finally {
      updateAgentStatus('shijian', 'completed');
      sendGuideMessage('worldview', '世建');
    }
  };

  // 处理角色任务
  const handleCharacterTask = async (userInput: string, apiUrl: string) => {
    updateAgentStatus('renshe', 'working');
    
    addMessage({
      id: generateMessageId(),
      fromAgent: COORDINATOR.name,
      content: '👤 已将角色任务分配给【人设】，正在设计中...',
      timestamp: new Date(),
      type: 'task',
    });

    try {
      // 解析角色类型
      let characterType = 'protagonist'; // 默认主角
      const lowerInput = userInput.toLowerCase();
      
      if (lowerInput.includes('女主') || lowerInput.includes('女主角')) {
        characterType = 'heroine';
      } else if (lowerInput.includes('反派') || lowerInput.includes('对手')) {
        characterType = 'antagonist';
      } else if (lowerInput.includes('配角') || lowerInput.includes('次要角色')) {
        characterType = 'supporting';
      }
      
      // 解析角色名字
      let characterName = '';
      const nameMatch = userInput.match(/名字[叫是为]?[：:]?\s*["「『]?([^"「」『』\n]+)["」』]?/);
      if (nameMatch) {
        characterName = nameMatch[1].trim();
      }

      const response = await fetch(`${apiUrl}/projects/${currentProject?.project_id}/character`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          project_id: currentProject?.project_id,
          character_type: characterType,
          name: characterName,
          basic_info: { user_request: userInput },
        }),
      });

      const result = await response.json();

      if (result.success && result.content) {
        const charPreview = result.content.length > 1500
          ? result.content.substring(0, 1500) + '\n\n...（角色档案已保存）'
          : result.content;
        
        addMessage({
          id: generateMessageId(),
          fromAgent: '人设',
          content: `✅ 角色设计完成！\n\n---\n${charPreview}`,
          timestamp: new Date(),
          type: 'chat',
        });
      } else {
        throw new Error(result.error || '生成失败');
      }
    } catch (error) {
      console.error('角色设计错误:', error);
      addMessage({
        id: generateMessageId(),
        fromAgent: '人设',
        content: `⚠️ 角色设计遇到问题：${(error as Error).message}\n\n可能是后端服务未启动或网络问题。\n\n请检查后端服务是否运行。`,
        timestamp: new Date(),
        type: 'chat',
      });
    } finally {
      updateAgentStatus('renshe', 'completed');
      sendGuideMessage('character', '人设');
    }
  };

  // 处理大纲任务
  const handleOutlineTask = async (userInput: string, apiUrl: string) => {
    updateAgentStatus('qingce', 'working');
    
    // 检测是否是重新生成请求
    const isRegenerate = userInput.includes('重新') || userInput.includes('再生成') || userInput.includes('重写');
    
    addMessage({
      id: generateMessageId(),
      fromAgent: COORDINATOR.name,
      content: isRegenerate 
        ? '📖 情策正在重新规划大纲...'
        : '📖 已将大纲任务分配给【情策】，正在规划中...',
      timestamp: new Date(),
      type: 'task',
    });

    try {
      // 从项目配置获取卷数，优先使用用户输入，否则使用项目配置
      let volumeCount = currentProject?.volume_count || 5;
      const volumeMatch = userInput.match(/(\d+)\s*卷/);
      if (volumeMatch) {
        volumeCount = parseInt(volumeMatch[1]);
      }

      // 检测是否有排除已有内容的请求
      let excludedContent = '';
      const excludeMatch = userInput.match(/排除[：:]?\s*["「『]?([^"「」『』\n]+)["」』]?/);
      if (excludeMatch) {
        excludedContent = excludeMatch[1].trim();
      }

      // 调用后端API生成大纲
      const response = await fetch(`${apiUrl}/projects/${currentProject?.project_id}/outline`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          project_id: currentProject?.project_id,
          volume_count: volumeCount,
          volume_theme: userInput.includes('主题') ? userInput.split('主题')[1]?.trim() : '',
          regenerate: isRegenerate,
          exclude_existing: true,
          excluded_content: excludedContent,
        }),
      });

      const result = await response.json();

      // 处理需要用户输入的情况（如缺少世界观或角色）- 自动补全
      if (result.needs_input && result.question) {
        const questionText = result.question.question_text || '';
        
        // 如果缺少世界观，自动创建
        if (questionText.includes('世界观') || questionText.includes('世建')) {
          addMessage({
            id: generateMessageId(),
            fromAgent: COORDINATOR.name,
            content: '🌍 检测到缺少世界观设定，正在自动创建...',
            timestamp: new Date(),
            type: 'task',
          });
          
          // 调用世界观创建API
          updateAgentStatus('shijian', 'working');
          const worldResponse = await fetch(`${apiUrl}/projects/${currentProject?.project_id}/world-building`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              project_id: currentProject?.project_id,
              era: '',
              setting: '',
              special_notes: '',
            }),
          });
          const worldResult = await worldResponse.json();
          updateAgentStatus('shijian', 'completed');
          
          if (worldResult.success) {
            addMessage({
              id: generateMessageId(),
              fromAgent: '世建',
              content: `✅ 世界观设定已创建\n\n${worldResult.content?.substring(0, 300) || ''}...`,
              timestamp: new Date(),
              type: 'chat',
            });
            
            // 重新调用大纲生成API
            addMessage({
              id: generateMessageId(),
              fromAgent: COORDINATOR.name,
              content: '📖 世界观已就绪，继续生成大纲...',
              timestamp: new Date(),
              type: 'task',
            });
            
            const outlineResponse = await fetch(`${apiUrl}/projects/${currentProject?.project_id}/outline`, {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({
                project_id: currentProject?.project_id,
                volume_count: volumeCount,
                volume_theme: userInput.includes('主题') ? userInput.split('主题')[1]?.trim() : '',
                regenerate: true, // 跳过检查
                exclude_existing: true,
                excluded_content: excludedContent,
              }),
            });
            const outlineResult = await outlineResponse.json();
            
            if (outlineResult.success && outlineResult.content) {
              const outlinePreview = outlineResult.content.length > 1500 
                ? outlineResult.content.substring(0, 1500) + '\n\n...（大纲已保存）'
                : outlineResult.content;
              
              addMessage({
                id: generateMessageId(),
                fromAgent: '情策',
                content: `✅ 剧情大纲规划完成！\n\n---\n${outlinePreview}`,
                timestamp: new Date(),
                type: 'chat',
              });
            } else {
              throw new Error(outlineResult.error || '大纲生成失败');
            }
          } else {
            throw new Error(worldResult.error || '世界观创建失败');
          }
          return;
        }
        
        // 如果缺少角色，提示用户
        if (questionText.includes('角色') || questionText.includes('人设')) {
          addMessage({
            id: generateMessageId(),
            fromAgent: '情策',
            content: `⚠️ 需要先设计角色。正在自动创建主角档案...`,
            timestamp: new Date(),
            type: 'chat',
          });
          
          // 自动创建主角
          updateAgentStatus('renshe', 'working');
          const charResponse = await fetch(`${apiUrl}/projects/${currentProject?.project_id}/character`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              project_id: currentProject?.project_id,
              character_type: 'protagonist',
              name: '萧远行',
              basic_info: {},
            }),
          });
          await charResponse.json();
          updateAgentStatus('renshe', 'completed');
          
          // 重新生成大纲
          const outlineResponse = await fetch(`${apiUrl}/projects/${currentProject?.project_id}/outline`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              project_id: currentProject?.project_id,
              volume_count: volumeCount,
              regenerate: true,
              exclude_existing: true,
              excluded_content: excludedContent,
            }),
          });
          const outlineResult = await outlineResponse.json();
          
          if (outlineResult.success && outlineResult.content) {
            const outlinePreview = outlineResult.content.length > 1500 
              ? outlineResult.content.substring(0, 1500) + '\n\n...（大纲已保存）'
              : outlineResult.content;
            
            addMessage({
              id: generateMessageId(),
              fromAgent: '情策',
              content: `✅ 剧情大纲规划完成！\n\n---\n${outlinePreview}`,
              timestamp: new Date(),
              type: 'chat',
            });
          } else {
            throw new Error(outlineResult.error || '大纲生成失败');
          }
          return;
        }
        
        // 其他情况提示用户
        addMessage({
          id: generateMessageId(),
          fromAgent: '情策',
          content: `⚠️ ${questionText}`,
          timestamp: new Date(),
          type: 'chat',
        });
        return;
      }

      if (result.success && result.content) {
        // 格式化大纲显示
        const outlinePreview = result.content.length > 1500 
          ? result.content.substring(0, 1500) + '\n\n...（大纲已保存，输入「查看完整大纲」可查看全部内容）'
          : result.content;
        
        addMessage({
          id: generateMessageId(),
          fromAgent: '情策',
          content: `✅ 剧情大纲规划完成！\n\n---\n${outlinePreview}\n\n---\n💡 提示：\n- 输入「重新生成大纲」可以重新规划\n- 输入「排除：[已有内容摘要]」可避免与已有作品重复`,
          timestamp: new Date(),
          type: 'chat',
        });
      } else {
        throw new Error(result.error || '生成失败');
      }
    } catch (error) {
      console.error('大纲生成错误:', error);
      addMessage({
        id: generateMessageId(),
        fromAgent: '情策',
        content: `⚠️ 大纲生成遇到问题：${(error as Error).message}\n\n可能是后端服务未启动或网络问题。\n\n您可以：\n1. 检查后端服务是否运行\n2. 输入「重新生成大纲」再次尝试`,
        timestamp: new Date(),
        type: 'chat',
      });
    } finally {
      updateAgentStatus('qingce', 'completed');
      sendGuideMessage('outline', '情策');
    }
  };

  // 与特定Agent对话
  const talkToAgent = async (agent: { id: string; name: string; role: string }, message: string) => {
    updateAgentStatus(agent.id as any, 'working');
    
    addMessage({
      id: generateMessageId(),
      fromAgent: COORDINATOR.name,
      content: `已将您的消息转达给【${agent.name}】，${agent.name}正在思考...`,
      timestamp: new Date(),
      type: 'task',
    });

    try {
      const apiUrl = API_URL;
      
      // 获取认证 token
      const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null;
      
      // 构建对话请求
      const response = await fetch(`${apiUrl}/projects/${currentProject?.project_id || 'default'}/chat`, {
        method: 'POST',
        headers: { 
          'Content-Type': 'application/json',
          ...(token ? { 'Authorization': `Bearer ${token}` } : {})
        },
        body: JSON.stringify({
          agent_id: agent.id,
          message: message,
          project_id: currentProject?.project_id,
        }),
      });

      const result = await response.json();
      
      if (result.response) {
        addMessage({
          id: generateMessageId(),
          fromAgent: agent.name,
          content: result.response,
          timestamp: new Date(),
          type: 'chat',
        });
      } else {
        throw new Error('无响应');
      }
    } catch (error) {
      // 后端未连接时的错误提示
      addMessage({
        id: generateMessageId(),
        fromAgent: agent.name,
        content: `⚠️ 无法连接到【${agent.name}】\n\n错误：${(error as Error).message}\n\n请检查后端服务是否正常运行。`,
        timestamp: new Date(),
        type: 'chat',
      });
    } finally {
      updateAgentStatus(agent.id as any, 'completed');
      setTalkingToAgent(null);
      sendGuideMessage('chat', agent.name);
    }
  };

  // 处理一般对话（意图识别失败时调用大模型回答）
  const handleChat = async (userInput: string, apiUrl: string) => {
    // 创建新的 AbortController
    abortControllerRef.current = new AbortController();
    
    const progressMsgId = generateMessageId();
    addMessage({
      id: progressMsgId,
      fromAgent: COORDINATOR.name,
      content: `正在思考...`,
      timestamp: new Date(),
      type: 'chat',
    });

    try {
      // 获取认证 token
      const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null;
      
      // 调用后端聊天 API
      const response = await fetch(`${apiUrl}/chat`, {
        method: 'POST',
        headers: { 
          'Content-Type': 'application/json',
          ...(token ? { 'Authorization': `Bearer ${token}` } : {})
        },
        body: JSON.stringify({
          message: userInput,
          project_id: currentProject?.project_id,
          context: {
            phase: currentPhase,
            project_name: currentProject?.name,
          },
        }),
        signal: abortControllerRef.current.signal,
      });

      const result = await response.json();
      
      if (result.success && result.response) {
        updateMessage(progressMsgId, {
          content: result.response,
        });
      } else {
        // 如果 API 失败，使用默认回复
        updateMessage(progressMsgId, {
          content: `我理解您说的是："${userInput}"\n\n我是创作协调者流光，我可以帮您：\n- ✍️ 撰写章节内容\n- 🌍 构建世界观设定\n- 👤 设计角色形象\n- 📖 规划剧情大纲\n- 📝 审核修改内容\n\n请告诉我您想做什么？`,
        });
      }
    } catch (error: any) {
      // 如果是用户主动取消
      if (error.name === 'AbortError') {
        updateMessage(progressMsgId, {
          content: `⏹️ 已取消。`,
        });
      } else {
        // 网络错误时使用默认回复
        updateMessage(progressMsgId, {
          content: `我理解您说的是："${userInput}"\n\n我是创作协调者流光，我可以帮您：\n- ✍️ 撰写章节内容\n- 🌍 构建世界观设定\n- 👤 设计角色形象\n- 📖 规划剧情大纲\n- 📝 审核修改内容\n\n请告诉我您想做什么？\n\n💡 提示：后端服务可能未启动，部分功能受限。`,
        });
      }
    } finally {
      abortControllerRef.current = null;
    }
  };

  // 启动新建项目对话流程
  const startNewProjectFlow = () => {
    setNewProjectStep('idea');
    setPendingProject({ idea: '', genre: '', style: '' });
    
    addMessage({
      id: generateMessageId(),
      fromAgent: COORDINATOR.name,
      content: `📝 **新建项目**

请描述您的创作构思，比如：
- 一个现代人穿越到1966年附身世界第一台AI机器人的故事
- 都市白领意外获得修真传承，在繁华都市中修炼成仙
- ...

您也可以回复「一键生成」让我帮您生成一个构思`,
      timestamp: new Date(),
      type: 'chat',
    });
  };

  // 处理新建项目对话流程
  const handleNewProjectDialog = async (userInput: string) => {
    const lowerInput = userInput.toLowerCase();
    
    if (newProjectStep === 'idea') {
      // 检查是否是一键生成请求
      if (lowerInput.includes('一键生成') || lowerInput.includes('生成')) {
        const ideas = [
          '一个程序员意外穿越到修仙世界，用代码思维修炼功法',
          '现代中医穿越到古代，用现代医学知识救死扶伤',
          '普通大学生获得系统，可以穿越各个小说世界完成任务',
          '退役特种兵重生回到高中时代，用前世记忆改变命运',
          '职场小白获得「读心术」能力，在商界纵横捭阖',
          '科学家穿越到魔法世界，用科学解析魔法',
          '古代将军穿越到现代娱乐圈，成为功夫巨星',
          '未来星际指挥官重生到现代，改写人类命运',
        ];
        const randomIdea = ideas[Math.floor(Math.random() * ideas.length)];
        
        setPendingProject(prev => ({ ...prev, idea: randomIdea }));
        
        addMessage({
          id: generateMessageId(),
          fromAgent: COORDINATOR.name,
          content: `✨ 为您生成了一个构思：

"${randomIdea}"

请回复「确定」使用这个构思，或描述您自己的构思`,
          timestamp: new Date(),
          type: 'chat',
        });
        return;
      }
      
      // 检查是否确认使用已生成的构思
      if ((lowerInput === '确定' || lowerInput === '确认') && pendingProject.idea) {
        setNewProjectStep('genre');
        addMessage({
          id: generateMessageId(),
          fromAgent: COORDINATOR.name,
          content: `✅ 已确认构思！

请选择小说类型，回复对应数字：
1. 科幻
2. 奇幻  
3. 玄幻
4. 都市
5. 武侠
6. 仙侠
7. 历史
8. 悬疑
9. 其他（请直接输入类型名）`,
          timestamp: new Date(),
          type: 'chat',
        });
        return;
      }
      
      // 保存构思，进入类型选择
      setPendingProject(prev => ({ ...prev, idea: userInput }));
      setNewProjectStep('genre');
      
      addMessage({
        id: generateMessageId(),
        fromAgent: COORDINATOR.name,
        content: `✅ 已记录您的构思！

请选择小说类型，回复对应数字：
1. 科幻
2. 奇幻  
3. 玄幻
4. 都市
5. 武侠
6. 仙侠
7. 历史
8. 悬疑
9. 其他（请直接输入类型名）`,
        timestamp: new Date(),
        type: 'chat',
      });
    } else if (newProjectStep === 'genre') {
      // 解析类型选择
      const genreMap: Record<string, string> = {
        '1': '科幻', '2': '奇幻', '3': '玄幻', '4': '都市',
        '5': '武侠', '6': '仙侠', '7': '历史', '8': '悬疑',
      };
      const genre = genreMap[userInput.trim()] || userInput.trim();
      setPendingProject(prev => ({ ...prev, genre }));
      setNewProjectStep('style');
      
      addMessage({
        id: generateMessageId(),
        fromAgent: COORDINATOR.name,
        content: `✅ 类型：${genre}

请选择写作风格，回复对应数字：
1. 轻松幽默
2. 严肃深沉
3. 热血激昂
4. 温馨治愈
5. 黑暗压抑
6. 快节奏爽文
7. 其他（请直接输入风格名）`,
        timestamp: new Date(),
        type: 'chat',
      });
    } else if (newProjectStep === 'style') {
      // 解析风格选择
      const styleMap: Record<string, string> = {
        '1': '轻松幽默', '2': '严肃深沉', '3': '热血激昂', '4': '温馨治愈',
        '5': '黑暗压抑', '6': '快节奏爽文',
      };
      const style = styleMap[userInput.trim()] || userInput.trim();
      setPendingProject(prev => ({ ...prev, style }));
      setNewProjectStep('confirm');
      
      addMessage({
        id: generateMessageId(),
        fromAgent: COORDINATOR.name,
        content: `✅ 风格：${style}

📋 **请确认项目信息：**

**构思**：${pendingProject.idea}
**类型**：${pendingProject.genre}
**风格**：${style}

回复「确定」创建项目，或「重新开始」修改信息`,
        timestamp: new Date(),
        type: 'chat',
      });
    } else if (newProjectStep === 'confirm') {
      if (lowerInput.includes('确定') || lowerInput.includes('确认') || lowerInput === '1') {
        // 创建项目
        setIsCreatingProject(true);
        
        try {
          const project = await createProject({
            name: '',
            genre: pendingProject.genre,
            style: pendingProject.style,
            project_idea: pendingProject.idea,
          });
          
          if (project) {
            setNewProjectStep('idle');
            
            addMessage({
              id: generateMessageId(),
              fromAgent: COORDINATOR.name,
              content: `🎉 项目创建成功！

正在召集AI团队讨论书名...`,
              timestamp: new Date(),
              type: 'notification',
            });
            
            await discussBookName(pendingProject.idea, project);
          }
        } catch (error) {
          addMessage({
            id: generateMessageId(),
            fromAgent: '系统',
            content: `创建项目失败：${(error as Error).message}`,
            timestamp: new Date(),
            type: 'notification',
          });
        } finally {
          setIsCreatingProject(false);
        }
      } else if (lowerInput.includes('重新') || lowerInput.includes('重选')) {
        setNewProjectStep('idea');
        setPendingProject({ idea: '', genre: '', style: '' });
        
        addMessage({
          id: generateMessageId(),
          fromAgent: COORDINATOR.name,
          content: `好的，让我们重新开始。请描述您的创作构思：`,
          timestamp: new Date(),
          type: 'chat',
        });
      }
    }
  };

  // AI团队讨论书名
  const discussBookName = async (idea: string, project?: any) => {
    setIsDiscussing(true);
    
    addMessage({
      id: generateMessageId(),
      fromAgent: COORDINATOR.name,
      content: '🌍 世建、📖 情策、👤 人设 正在讨论书名...',
      timestamp: new Date(),
      type: 'task',
    });

    // 默认fallback结果（仅在后端不可用时使用）
    const fallbackNames = [
      { name: '请检查后端服务', reason: '后端API未连接，无法生成书名', rank: 1 },
    ];

    // 获取有效的project_id
    const projectId = project?.project_id || currentProject?.project_id || '';

    // 如果没有有效的project_id，提示错误
    if (!projectId) {
      addMessage({
        id: generateMessageId(),
        fromAgent: COORDINATOR.name,
        content: `⚠️ 无法讨论书名：未找到有效项目。\n\n请先创建或选择一个项目。`,
        timestamp: new Date(),
        type: 'chat',
      });
      setIsDiscussing(false);
      return;
    }

    // 使用 AbortController 设置超时
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 10000); // 10秒超时

    try {
      const apiUrl = API_URL;
      
      const response = await fetch(`${apiUrl}/projects/${projectId}/discuss-book-name`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          project_id: projectId,
          context: idea,
        }),
        signal: controller.signal,
      });
      
      clearTimeout(timeoutId);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      
      const result = await response.json();
      
      if (!result.success || !result.final_recommendations?.length) {
        throw new Error(result.error || '书名生成失败');
      }
      
      const names = result.final_recommendations;
      
      setFinalBookNames(names);
      setBookNameSuggestions(result.suggestions || []);
      setDiscussionLog(result.discussion_log || []);
      
      // 在对话中显示书名选项
      let content = '🎉 AI团队讨论完成！\n\n📚 **推荐书名：**\n\n';
      names.slice(0, 3).forEach((item: any, i: number) => {
        content += `**${i + 1}. 《${item.name}》**\n> ${item.reason}\n\n`;
      });
      content += '---\n💬 请回复数字选择，或输入您自己的想法';
      
      addMessage({
        id: generateMessageId(),
        fromAgent: COORDINATOR.name,
        content,
        timestamp: new Date(),
        type: 'chat',
      });
    } catch (error) {
      // 忽略 AbortError（请求被中断是正常行为），但仍需显示结果
      if (error instanceof Error && error.name === 'AbortError') {
        console.log('请求超时');
      }
      console.error('书名讨论出错:', error);
      setIsDiscussing(false);
      
      addMessage({
        id: generateMessageId(),
        fromAgent: COORDINATOR.name,
        content: `⚠️ 书名讨论遇到问题：${(error as Error).message}\n\n可能是后端服务未启动或网络问题。\n\n请检查后端服务是否运行，或直接输入您想要的书名。`,
        timestamp: new Date(),
        type: 'chat',
      });
    } finally {
      setIsDiscussing(false);
    }
  };

  // 用户选择书名
  const handleSelectBookName = async (name: string) => {
    // 清空书名选项，避免后续对话误触发书名逻辑
    setFinalBookNames([]);
    setBookNameSuggestions([]);
    
    addMessage({
      id: generateMessageId(),
      fromAgent: COORDINATOR.name,
      content: `✅ 您选择了书名《${name}》

现在可以开始创作了！您可以：
- 说「帮我设计世界观」
- 说「帮我设计角色」
- 说「帮我规划大纲」
- 说「帮我写第一章」

请告诉我您想做什么？`,
      timestamp: new Date(),
      type: 'chat',
    });
  };

  // 用户提出自己的书名想法
  const handleUserBookNameIdea = async (idea: string) => {
    if (!idea.trim()) return;
    
    addMessage({
      id: generateMessageId(),
      fromAgent: '用户',
      content: `我想了一个书名：${idea}`,
      timestamp: new Date(),
      type: 'chat',
    });
    
    await discussBookName(idea);
  };
  
  // 获取资源数据（角色档案、世界观、章节规划）
  const fetchResource = async (type: 'characters' | 'worldview' | 'outline') => {
    if (!currentProject?.project_id) {
      addMessage({
        id: generateMessageId(),
        fromAgent: COORDINATOR.name,
        content: '⚠️ 请先选择一个项目',
        timestamp: new Date(),
        type: 'chat',
      });
      return;
    }
    
    setResourcePanel({ type, data: null, loading: true });
    
    try {
      const apiUrl = API_URL;
      let endpoint = '';
      
      if (type === 'characters') {
        endpoint = `${apiUrl}/projects/${currentProject.project_id}/characters/list`;
      } else if (type === 'worldview') {
        endpoint = `${apiUrl}/projects/${currentProject.project_id}/worldview`;
      } else {
        endpoint = `${apiUrl}/projects/${currentProject.project_id}/outline/list`;
      }
      
      const response = await fetch(endpoint);
      const data = await response.json();
      
      setResourcePanel({ type, data, loading: false });
    } catch (error) {
      console.error('获取资源失败:', error);
      setResourcePanel({ type, data: null, loading: false });
      addMessage({
        id: generateMessageId(),
        fromAgent: COORDINATOR.name,
        content: `⚠️ 获取${type === 'characters' ? '角色档案' : type === 'worldview' ? '世界观设定' : '创作资料'}失败`,
        timestamp: new Date(),
        type: 'chat',
      });
    }
  };
  
  // 加载章节内容
  const loadChapterContent = async (volume: number, chapter: number, title: string) => {
    if (!currentProject?.project_id) return;
    
    setChapterLoading(true);
    try {
      const apiUrl = API_URL;
      const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null;
      
      const response = await fetch(`${apiUrl}/projects/${currentProject.project_id}/chapters/${volume}/${chapter}`, {
        headers: {
          ...(token ? { 'Authorization': `Bearer ${token}` } : {})
        }
      });
      const data = await response.json();
      
      if (data.success) {
        setReadingChapter({
          volume,
          chapter,
          // 优先使用后端返回的标题（已清理过），否则使用传入的标题
          title: data.title || title,
          content: data.content,
          wordCount: data.word_count,
        });
      }
    } catch (error) {
      console.error('加载章节内容失败:', error);
    } finally {
      setChapterLoading(false);
    }
  };
  
  // 当切换到章节标签页时加载章节列表
  useEffect(() => {
    if (rightPanelTab === 'chapters' && currentProject?.project_id) {
      loadChaptersList();
    }
  }, [rightPanelTab, currentProject?.project_id]);
  
  // 语音输入功能
  useEffect(() => {
    if (typeof window !== 'undefined' && ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window)) {
      const SpeechRecognition = (window as any).webkitSpeechRecognition || (window as any).SpeechRecognition;
      const recog = new SpeechRecognition();
      recog.continuous = false;
      recog.interimResults = false;
      recog.lang = 'zh-CN';
      
      recog.onresult = (event: any) => {
        const transcript = event.results[0][0].transcript;
        setInputValue(prev => prev + transcript);
        setIsRecording(false);
      };
      
      recog.onerror = () => {
        setIsRecording(false);
      };
      
      recog.onend = () => {
        setIsRecording(false);
      };
      
      setRecognition(recog);
    }
  }, []);
  
  const toggleRecording = () => {
    if (!recognition) {
      addMessage({
        id: generateMessageId(),
        fromAgent: COORDINATOR.name,
        content: '⚠️ 您的浏览器不支持语音输入功能',
        timestamp: new Date(),
        type: 'chat',
      });
      return;
    }
    
    if (isRecording) {
      recognition.stop();
      setIsRecording(false);
    } else {
      recognition.start();
      setIsRecording(true);
    }
  };
  
  // 文件上传处理
  const handleFileUpload = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    
    const newFiles = Array.from(files);
    setUploadedFiles(prev => [...prev, ...newFiles]);
    
    // 显示上传提示
    addMessage({
      id: generateMessageId(),
      fromAgent: COORDINATOR.name,
      content: `📎 已添加 ${newFiles.length} 个附件：\n${newFiles.map(f => `- ${f.name}`).join('\n')}\n\n附件将在发送时一起处理。`,
      timestamp: new Date(),
      type: 'notification',
    });
  };
  
  // 移除已上传的文件
  const removeUploadedFile = (index: number) => {
    setUploadedFiles(prev => prev.filter((_, i) => i !== index));
  };

  // ========== 引导式工作流处理 ==========
  
  // 阶段回顾
  const handlePhaseReview = async (phaseId: string) => {
    if (!currentProject) return;
    
    const phaseConfig = WORKFLOW_PHASES[phaseId as keyof typeof WORKFLOW_PHASES];
    if (!phaseConfig) return;
    
    addMessage({
      id: generateMessageId(),
      fromAgent: COORDINATOR.name,
      content: `📋 回顾【${phaseConfig.label}】阶段\n\n正在加载相关内容...`,
      timestamp: new Date(),
      type: 'notification',
    });
    
    try {
      const apiUrl = API_URL;
      
      // 根据阶段加载不同内容
      if (phaseId === 'idea') {
        const response = await fetch(`${apiUrl}/projects/${currentProject.project_id}/idea`);
        const data = await response.json();
        if (data.has_idea) {
          addMessage({
            id: generateMessageId(),
            fromAgent: '流光',
            content: `💡 构思回顾：\n\n${data.content}`,
            timestamp: new Date(),
            type: 'chat',
          });
        } else {
          addMessage({
            id: generateMessageId(),
            fromAgent: '流光',
            content: `💡 尚未保存构思内容。`,
            timestamp: new Date(),
            type: 'chat',
          });
        }
      } else if (phaseId === 'book_name') {
        const response = await fetch(`${apiUrl}/projects/${currentProject.project_id}/book-name`);
        const data = await response.json();
        if (data.has_book_name) {
          addMessage({
            id: generateMessageId(),
            fromAgent: 'AI团队',
            content: `📚 书名：**${data.book_name}**\n\n${data.reason || ''}`,
            timestamp: new Date(),
            type: 'chat',
          });
        } else {
          addMessage({
            id: generateMessageId(),
            fromAgent: 'AI团队',
            content: `📚 尚未确定书名。`,
            timestamp: new Date(),
            type: 'chat',
          });
        }
      } else if (phaseId === 'worldview') {
        const response = await fetch(`${apiUrl}/projects/${currentProject.project_id}/worldview`);
        const data = await response.json();
        if (data.has_worldview) {
          addMessage({
            id: generateMessageId(),
            fromAgent: '世建',
            content: `🌍 世界观设定回顾：\n\n${data.content}`,
            timestamp: new Date(),
            type: 'chat',
          });
        }
      } else if (phaseId === 'characters') {
        const response = await fetch(`${apiUrl}/projects/${currentProject.project_id}/characters/list`);
        const data = await response.json();
        if (data.characters?.length > 0) {
          const charList = data.characters.map((c: any) => 
            `**${c.type_label}：${c.name}**\n${c.summary}`
          ).join('\n\n');
          addMessage({
            id: generateMessageId(),
            fromAgent: '人设',
            content: `👤 角色档案回顾：\n\n${charList}`,
            timestamp: new Date(),
            type: 'chat',
          });
        }
      } else if (phaseId === 'outline') {
        addMessage({
          id: generateMessageId(),
          fromAgent: '情策',
          content: `📖 大纲内容已保存，请在左侧目录中查看。`,
          timestamp: new Date(),
          type: 'chat',
        });
      } else if (phaseId === 'writing') {
        // 写作阶段回顾 - 显示已写章节统计
        const totalChapters = chaptersList.length;
        if (totalChapters > 0) {
          const totalWords = chaptersList.reduce((sum, c) => sum + (c.word_count || 0), 0);
          addMessage({
            id: generateMessageId(),
            fromAgent: '笔墨',
            content: `✍️ 写作进度回顾：\n\n- 已完成章节：${totalChapters} 章\n- 总字数：${totalWords.toLocaleString()} 字\n\n您可以在左侧目录查看所有章节，或继续写作新章节。`,
            timestamp: new Date(),
            type: 'chat',
          });
        } else {
          addMessage({
            id: generateMessageId(),
            fromAgent: '笔墨',
            content: `✍️ 尚未开始写作。\n\n请告诉我您想写哪一章，例如「写第1章」。`,
            timestamp: new Date(),
            type: 'chat',
          });
        }
      } else if (phaseId === 'review') {
        // 审核阶段回顾 - 显示审核统计
        addMessage({
          id: generateMessageId(),
          fromAgent: '校审',
          content: `📝 审核阶段\n\n审核功能可帮您检查章节质量。您可以说：\n- 「审核第1章」\n- 「审核全部章节」\n- 「检查主角名字是否一致」`,
          timestamp: new Date(),
          type: 'chat',
        });
      }
    } catch (error) {
      addMessage({
        id: generateMessageId(),
        fromAgent: COORDINATOR.name,
        content: `加载失败：${(error as Error).message}`,
        timestamp: new Date(),
        type: 'notification',
      });
    }
  };
  
  // 开始下一阶段
  const startNextPhase = async () => {
    const currentIndex = PHASE_ORDER.indexOf(currentPhase as WorkflowPhase);
    const nextPhaseKey = PHASE_ORDER[currentIndex + 1];
    
    if (!nextPhaseKey) {
      // 工作流完成
      completeWorkflow();
      addMessage({
        id: generateMessageId(),
        fromAgent: COORDINATOR.name,
        content: `🎉 恭喜！小说创作流程已全部完成！\n\n现在您可以：\n1. 自由与AI团队对话讨论剧情\n2. 继续写作更多章节\n3. 导出作品\n\n使用 @团队成员 可以直接对话`,
        timestamp: new Date(),
        type: 'notification',
      });
      return;
    }
    
    setCurrentPhase(nextPhaseKey);
    setPhaseConfirmed(false);
    await executePhase(nextPhaseKey);
  };
  
  // 执行特定阶段
  const executePhase = async (phaseKey: string) => {
    const phase = WORKFLOW_PHASES[phaseKey as keyof typeof WORKFLOW_PHASES];
    if (!phase) return;
    
    // 确定负责的Agent
    const leaderId = phaseKey === 'idea' ? 'coordinator' :
                     phaseKey === 'book_name' ? 'coordinator' :
                     phaseKey === 'worldview' ? 'shijian' :
                     phaseKey === 'characters' ? 'renshe' :
                     phaseKey === 'outline' ? 'qingce' :
                     phaseKey === 'writing' ? 'bimo' :
                     phaseKey === 'review' ? 'jiaoshen' : 'shijian';
    
    setIsProcessing(true);
    updateAgentStatus(leaderId as any, 'working');
    
    try {
      const apiUrl = API_URL;
      
      // 阶段引导消息
      addMessage({
        id: generateMessageId(),
        fromAgent: COORDINATOR.name,
        content: `${phase.leaderIcon} 正在执行【${phase.label}】阶段...\n\n${phase.description}`,
        timestamp: new Date(),
        type: 'task',
      });
      
      // 根据阶段执行不同操作
      if (phaseKey === 'idea') {
        // 构思阶段 - 引导用户输入
        addMessage({
          id: generateMessageId(),
          fromAgent: COORDINATOR.name,
          content: `请描述您的小说构思，例如：\n- 一个现代人穿越到1966年附身世界第一台AI机器人的故事\n- 都市白领意外获得修真传承的故事\n\n您也可以回复「一键生成」让我帮您生成一个构思`,
          timestamp: new Date(),
          type: 'chat',
        });
      } else if (phaseKey === 'book_name') {
        // 书名阶段 - AI团队讨论
        await discussBookName(pendingProject.idea || '');
      } else if (phaseKey === 'worldview') {
        // 世界观阶段
        const response = await fetch(`${apiUrl}/projects/${currentProject?.project_id}/world-building`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            project_id: currentProject?.project_id,
            era: '',
            setting: '',
            special_notes: pendingProject.idea || '',
          }),
        });
        const result = await response.json();
        
        if (result.success) {
          addMessage({
            id: generateMessageId(),
            fromAgent: '世建',
            content: `🌍 世界观构建完成！\n\n---\n${result.content?.substring(0, 1500) || ''}...\n\n请确认是否满意，或提出修改意见`,
            timestamp: new Date(),
            type: 'chat',
          });
          setPhaseOutput(result.content);
        }
      } else if (phaseKey === 'characters') {
        // 角色阶段 - 自动创建主角和女主
        const protagonistResponse = await fetch(`${apiUrl}/projects/${currentProject?.project_id}/character`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            project_id: currentProject?.project_id,
            character_type: 'protagonist',
            name: '萧远行',
            basic_info: {},
          }),
        });
        
        const heroineResponse = await fetch(`${apiUrl}/projects/${currentProject?.project_id}/character`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            project_id: currentProject?.project_id,
            character_type: 'heroine',
            name: '苏晚晴',
            basic_info: {},
          }),
        });
        
        const protagonistResult = await protagonistResponse.json();
        const heroineResult = await heroineResponse.json();
        
        if (protagonistResult.success && heroineResult.success) {
          addMessage({
            id: generateMessageId(),
            fromAgent: '人设',
            content: `👤 角色设计完成！\n\n**主角：萧远行**\n${protagonistResult.content?.substring(0, 500) || ''}...\n\n**女主：苏晚晴**\n${heroineResult.content?.substring(0, 500) || ''}...\n\n请确认是否满意`,
            timestamp: new Date(),
            type: 'chat',
          });
        }
      } else if (phaseKey === 'outline') {
        // 大纲阶段
        const response = await fetch(`${apiUrl}/projects/${currentProject?.project_id}/outline`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            project_id: currentProject?.project_id,
            volume_count: currentProject?.volume_count || 5,
          }),
        });
        const result = await response.json();
        
        if (result.success) {
          addMessage({
            id: generateMessageId(),
            fromAgent: '情策',
            content: `📖 剧情大纲规划完成！\n\n---\n${result.content?.substring(0, 1500) || ''}...\n\n请确认是否满意`,
            timestamp: new Date(),
            type: 'chat',
          });
        }
      } else if (phaseKey === 'writing') {
        // 写作阶段 - 引导用户选择章节
        addMessage({
          id: generateMessageId(),
          fromAgent: '笔墨',
          content: `✍️ 进入写作阶段！\n\n请告诉我您想写哪一章，例如：\n- 「写第1章」\n- 「写第1卷第1章」\n- 「续写」\n\n我会根据大纲为您撰写正文`,
          timestamp: new Date(),
          type: 'chat',
        });
      } else if (phaseKey === 'review') {
        // 审核阶段 - 自动审核全部章节
        addMessage({
          id: generateMessageId(),
          fromAgent: '校审',
          content: `📝 进入审核阶段！\n\n正在审核全部章节...\n\n我将帮您：\n1. 检查每章的质量和连贯性\n2. 发现情节问题和逻辑漏洞\n3. 提出修改建议\n\n请稍候...`,
          timestamp: new Date(),
          type: 'chat',
        });
        // 自动开始批量审核
        if (chaptersList.length > 0) {
          setTimeout(() => handleBatchReview(apiUrl), 500);
        }
      }
    } catch (error) {
      addMessage({
        id: generateMessageId(),
        fromAgent: COORDINATOR.name,
        content: `阶段执行出错：${(error as Error).message}`,
        timestamp: new Date(),
        type: 'notification',
      });
    } finally {
      setIsProcessing(false);
      updateAgentStatus(leaderId as any, 'completed');
      // 发送阶段完成引导消息
      const phaseToTaskType: Record<string, string> = {
        'worldview': 'worldview',
        'characters': 'character',
        'outline': 'outline',
        'writing': 'writing',
        'review': 'chat',
      };
      const taskType = phaseToTaskType[phaseKey] || 'chat';
      const leaderName = leaderId === 'coordinator' ? '流光' :
                         leaderId === 'shijian' ? '世建' :
                         leaderId === 'renshe' ? '人设' :
                         leaderId === 'qingce' ? '情策' :
                         leaderId === 'bimo' ? '笔墨' :
                         leaderId === 'jiaoshen' ? '校审' : leaderId;
      sendGuideMessage(taskType, leaderName);
    }
  };
  
  // 确认当前阶段
  const confirmCurrentPhase = async (confirmed: boolean, feedback?: string) => {
    if (confirmed) {
      addMessage({
        id: generateMessageId(),
        fromAgent: COORDINATOR.name,
        content: `✅ 已确认【${WORKFLOW_PHASES[currentPhase as WorkflowPhase]?.label}】阶段`,
        timestamp: new Date(),
        type: 'notification',
      });
      setPhaseConfirmed(true);
      // 自动进入下一阶段
      setTimeout(() => startNextPhase(), 500);
    } else {
      addMessage({
        id: generateMessageId(),
        fromAgent: COORDINATOR.name,
        content: `请提出您的修改意见，我会让AI团队进行调整`,
        timestamp: new Date(),
        type: 'chat',
      });
    }
  };

  // 处理退出登录
  const handleLogout = () => {
    logout();
    router.push('/');
  };

  // 加载状态
  if (initState === 'auth-checking') {
    return (
      <div className="h-screen flex items-center justify-center" style={{ backgroundColor: 'var(--background)' }}>
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-full border-2 border-blue-500 border-t-transparent animate-spin" />
          <span style={{ color: 'var(--muted-foreground)' }}>正在验证登录状态...</span>
        </div>
      </div>
    );
  }

  if (initState === 'checking') {
    return (
      <div className="h-screen flex items-center justify-center" style={{ backgroundColor: 'var(--background)' }}>
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-full border-2 border-blue-500 border-t-transparent animate-spin" />
          <span style={{ color: 'var(--muted-foreground)' }}>正在加载...</span>
        </div>
      </div>
    );
  }

  return (
    <>
    <div className="h-screen flex overflow-hidden" style={{ backgroundColor: 'var(--background)' }}>
      <PlatformSidebar />
      <div className="flex-1 flex flex-col min-w-0">
      <div className="flex-1 flex overflow-hidden">
      {/* 章节目录：仅小说内容 Tab 显示（对齐原型：其他 Tab 不出现目录栏） */}
      {activeWorkTab === 'content' && (
      <ChapterCatalog 
        current={editingChapter}
        onOpenChapter={(volume, chapter, title) => {
          // 对齐原型：目录点章节 → 右侧编辑区切换（不再弹阅读弹窗）
          setExternalChapterRequest({ volume, chapter, seq: Date.now() });
          setEditingChapter({ volume, chapter });
        }}
      />
      )}
      
      <div className="flex-1 flex flex-col min-w-0">
        <header 
          className="h-14 border-b flex items-center justify-between px-4 shrink-0"
          style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
        >
          <div className="flex items-center gap-2">
            <button
              onClick={toggleSidebar}
              className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800"
            >
              {sidebarCollapsed ? <PanelLeft size={20} /> : <PanelLeftClose size={20} />}
            </button>

            {/* 项目名 + 类型（对齐原型 header：副标题 = 类型 · 风格 · 状态） */}
            <div className="flex items-center gap-2 mr-1">
              {/* 封面缩略图 + 操作菜单（v1.55） */}
              <div className="relative">
                <button onClick={() => setCoverMenu((v) => !v)} title="封面：生成 / 更换 / 移除" className="p-1 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors" style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                  {coverSrc ? (
                    <img src={coverSrc} alt="封面" style={{ width: 30, height: 40, borderRadius: 4, objectFit: 'cover', border: '1px solid var(--border)' }} />
                  ) : (
                    <ImageIcon size={16} style={{ color: 'var(--muted-foreground)' }} />
                  )}
                </button>
                {coverMenu && (
                  <div className="absolute top-full left-0 mt-1 w-52 rounded-lg shadow-lg border p-1.5 z-50" style={{ backgroundColor: 'var(--card)', borderColor: 'var(--border)' }}>
                    <button onClick={doGenerateCover} disabled={coverBusy} className="w-full text-left px-3 py-2 rounded-md text-[13px] hover:bg-gray-100 dark:hover:bg-gray-800" style={{ color: 'var(--foreground)', cursor: 'pointer' }}>
                      {coverBusy ? '生成中…' : '🎨 自动生成封面'}
                    </button>
                    <label className="w-full text-left px-3 py-2 rounded-md text-[13px] hover:bg-gray-100 dark:hover:bg-gray-800 block" style={{ color: 'var(--foreground)', cursor: 'pointer' }}>
                      🖼️ 上传封面图片
                      <input type="file" accept="image/png,image/jpeg,image/webp" style={{ display: 'none' }} onChange={(e) => { onCoverFile(e.target.files?.[0] || null); e.target.value = ''; }} />
                    </label>
                    {coverSrc && (
                      <button onClick={doRemoveCover} className="w-full text-left px-3 py-2 rounded-md text-[13px] hover:bg-red-50 dark:hover:bg-red-950/40" style={{ color: '#dc2626', cursor: 'pointer' }}>
                        移除封面
                      </button>
                    )}
                  </div>
                )}
                {coverToast && (
                  <div className="absolute top-full left-0 mt-1 px-2.5 py-1.5 rounded-md text-[12px] z-[60] whitespace-nowrap shadow-md" style={{ backgroundColor: 'var(--card)', border: '1px solid var(--border)', color: 'var(--foreground)' }}>
                    {coverToast}
                  </div>
                )}
              </div>
              <div>
                <span className="font-semibold text-[15px]" style={{ color: 'var(--foreground)', fontFamily: 'var(--font-serif)' }}>
                  {currentProject?.name || '未命名项目'}
                </span>
                {(currentProject?.genre || currentProject?.style) && (
                  <div className="text-[11px] hidden md:block" style={{ color: 'var(--muted-foreground)' }}>
                    {[currentProject?.genre, currentProject?.style, currentProject?.status ? projectStatusLabel : undefined].filter(Boolean).join(' · ')}
                  </div>
                )}
              </div>
            </div>
          </div>
            
            <div className="flex items-center gap-3">
            </div>
          </header>

        {/* 项目内 Tab 导航（独立一行，对齐原型：标题栏下方；顺序 工作台/任务/小说内容/发布/定时任务；全部页内切换不跳页） */}
        <nav className="flex items-center gap-1 px-4 border-b shrink-0" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
          {([
            { key: 'workbench', label: '工作台' },
            { key: 'tasks', label: '任务' },
            { key: 'content', label: '小说内容' },
            { key: 'publish', label: '发布' },
            { key: 'schedules', label: '定时任务' },
          ] as { key: 'workbench' | 'content' | 'tasks' | 'publish' | 'schedules'; label: string }[]).map((t) => {
            const active = activeWorkTab === t.key;
            const commonStyle = {
              color: active ? 'var(--primary)' : 'var(--muted-foreground)',
              fontWeight: active ? 600 : 400,
              borderBottom: `2px solid ${active ? 'var(--primary)' : 'transparent'}`,
              borderRadius: 0,
            };
            return (
              <button
                key={t.key}
                onClick={() => setActiveWorkTab(t.key)}
                className="px-3 pt-2 pb-1.5 text-sm transition-colors"
                style={commonStyle}
              >
                {t.label}
              </button>
            );
          })}
        </nav>

        {/* 统一项目概览栏（章节信息：卷/章/字数/进度/状态；所有 tab 共享，对齐原型工作台信息行） */}
        {currentProject && (
          <div className="px-4 py-1.5 border-b flex items-center gap-3 text-xs shrink-0" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
            <span style={{ color: 'var(--muted-foreground)' }}>
              {totalVolumes > 0 ? `${totalVolumes} 卷 · ` : ''}{totalChapters} 章 · 累计 <b className="num" style={{ color: 'var(--foreground)' }}>{totalWords.toLocaleString()}</b> 字 · 进度 <b className="num" style={{ color: 'var(--foreground)' }}>{bookPercent}</b>%
            </span>
            <span className="ml-auto" style={{ color: 'var(--muted-foreground)' }}>
              {[currentProject.genre, currentProject.style, projectStatusLabel].filter(Boolean).join(' · ') || '—'}
            </span>
          </div>
        )}
        
        {currentProject ? (
          <div className="flex-1 flex overflow-hidden min-w-0 relative">
            {activeWorkTab === 'workbench' ? (
              <WorkspaceDashboard
                projectId={currentProject.project_id}
                projectName={currentProject.name}
                chapters={chaptersList as unknown as WorkspaceChapter[]}
                targetWords={Number(currentProject?.target_words) || 0}
                onContinue={(ch) => {
                  setActiveWorkTab('content');
                  // 继续创作：定位到记忆章节（localStorage 最近编辑 / 最后一章）
                  if (ch) setExternalChapterRequest({ volume: ch.volume, chapter: ch.chapter, seq: Date.now() });
                }}
                onOpenMediaStudio={() => setShowMediaStudio(true)}
                onStartPhase={(phase) => {
                  // 创作流程阶段点击 → 通知侧栏打开「新建工作任务」弹窗并预选该阶段
                  try {
                    window.dispatchEvent(new CustomEvent('opennovel:createtask', { detail: { phase } }));
                  } catch { /* ignore */ }
                }}
              />
            ) : activeWorkTab === 'tasks' ? (
              <TasksPage embeddedProjectId={currentProject.project_id} />
            ) : activeWorkTab === 'publish' ? (
              <PublishTab
                projectId={currentProject.project_id}
                projectName={currentProject.name}
                projectGenre={currentProject.genre}
                projectStyle={currentProject.style}
              />
            ) : activeWorkTab === 'schedules' ? (
              <SchedulesPage embedded embeddedProjectId={currentProject.project_id} />
            ) : (
            <NewWorkspaceLayout
              projectId={currentProject.project_id}
              projectName={currentProject.name}
              chapters={chaptersList as unknown as WorkspaceChapter[]}
              externalRequest={externalChapterRequest}
              onChapterSelect={handleChapterSelect}
              onChaptersChanged={() => loadChaptersList(currentProject.project_id)}
              onChapterChat={async (chapterId, message) => {
                addMessage({
                  id: generateMessageId(),
                  fromAgent: '用户',
                  content: message,
                  timestamp: new Date(),
                  type: 'chat',
                });

                // 笔墨 Agent 的流式回复：首个增量到达时再插入气泡，逐字更新
                const assistantId = generateMessageId();
                let assistantInserted = false;
                const ensureAssistantMessage = (content: string) => {
                  if (!assistantInserted) {
                    addMessage({
                      id: assistantId,
                      fromAgent: '笔墨',
                      content,
                      timestamp: new Date(),
                      type: 'chat',
                    });
                    assistantInserted = true;
                  } else {
                    updateMessage(assistantId, { content });
                  }
                };

                try {
                  // v1.46：start 事件携带注入设定摘要 → 插入「设定参与生成」感知气泡
                  await api.chapterChatStream(
                    currentProject.project_id,
                    { chapter_id: chapterId, message, abilities: CHAPTER_CHAT_ABILITIES },
                    {
                      onStart: (info) => {
                        if (info?.injected) {
                          addMessage({
                            id: generateMessageId(),
                            fromAgent: '设定注入',
                            content: `📎 本次对话已注入项目设定：${info.injected}`,
                            timestamp: new Date(),
                            type: 'chat',
                          });
                        }
                      },
                      onDelta: (_delta, full) => ensureAssistantMessage(full),
                    }
                  );
                } catch (streamError) {
                  // 流式不可用时降级为普通请求，保证对话链路不中断
                  console.warn('流式对话失败，降级为非流式请求:', streamError);
                  try {
                    const data = await api.chapterChat(currentProject.project_id, {
                      chapter_id: chapterId,
                      message,
                      abilities: CHAPTER_CHAT_ABILITIES,
                    });
                    ensureAssistantMessage(data.response || friendlyChatError(data.error || '处理失败'));
                  } catch (error) {
                    ensureAssistantMessage(friendlyChatError(error));
                  }
                }

                if (!assistantInserted) {
                  ensureAssistantMessage('（没有收到回复，请重试）');
                }
                return "";
              }}
              onSendChat={(content, chapterId) => {
                addMessage({
                  id: generateMessageId(),
                  fromAgent: '用户',
                  content,
                  timestamp: new Date(),
                  type: 'chat',
                });
              }}
              onSendTeamMessage={(content) => {
                console.log('Team message:', content);
              }}
              onChapterReview={async (volume, chapter, force) => {
                try {
                  const data = await api.chapterReview(currentProject.project_id, { volume, chapter, review_type: 'all', force: !!force });
                  if (data.success) {
                    return {
                      score: data.score || 0,
                      issues: (data.issues || []).map((issue: any, idx: number) => ({
                        id: issue.id || `issue_${idx}`,
                        type: issue.type || 'suggestion',
                        category: issue.category || '其他',
                        location: issue.location || '',
                        original: issue.original || '',
                        suggested: issue.suggested || '',
                        reason: issue.reason || '',
                        // 后端标了"正文里找不到原句 / 只是创作指导"的建议不能给应用按钮，
                        // 这里必须透传，否则前端永远拿到 undefined，判断失效；
                        // 旧审校记录没有 applyable 字段，用"原文与建议去空白后是否相同"兜底
                        applyable:
                          issue.applyable !== false &&
                          (issue.original || '').replace(/\s+/g, '') !== (issue.suggested || '').replace(/\s+/g, ''),
                      })),
                      summary: data.summary || '',
                      cached: !!data.cached,
                      review_time: data.review_time,
                    };
                  }
                  return null;
                } catch (error) {
                  console.error('Review error:', error);
                  return null;
                }
              }}
              onApplySuggestion={async (chapterId, suggestion, original) => {
                try {
                  const data = await api.chapterApply(currentProject.project_id, { chapter_id: chapterId, suggestion, original_text: original });
                  return data.success || false;
                } catch (error) {
                  console.error('Apply error:', error);
                  return false;
                }
              }}
              chatMessages={messages.map(m => ({
                id: m.id,
                type: m.type === 'notification'
                  ? 'system' as const
                  : m.fromAgent === '用户'
                  ? 'user' as const
                  : 'assistant' as const,
                content: m.content,
                timestamp: m.timestamp instanceof Date ? m.timestamp.getTime() : Date.now(),
                role: m.fromAgent,
              }))}
              teamMessages={[]}
            />
            )}

            {/* 网文工具面板：仅小说内容 Tab 显示，默认隐藏，可手动展开 */}
            {activeWorkTab === 'content' && (
              <>
                <button
                  disabled={!editingChapter}
                  onClick={() => {
                    const next = !showToolsPanel;
                    setShowToolsPanel(next);
                    // 打开工具面板时通知右栏收起，避免两个右侧浮层叠压
                    if (next) window.dispatchEvent(new CustomEvent("novel:tools-opened"));
                  }}
                  style={{
                    alignSelf: 'center', flexShrink: 0,
                    width: 26, height: 76, marginLeft: 6,
                    background: editingChapter ? 'var(--primary)' : 'var(--muted)', color: editingChapter ? 'white' : 'var(--muted-foreground)',
                    border: 'none', borderRadius: 8,
                    cursor: editingChapter ? 'pointer' : 'not-allowed', zIndex: 50,
                    writingMode: 'vertical-rl', fontSize: 12,
                    boxShadow: '0 2px 8px rgba(0,0,0,0.18)',
                  }}
                  title={editingChapter ? '打开工具面板' : '先选择一个章节'}
                >
                  {showToolsPanel ? '◀ 收起工具' : '工具面板 ▶'}
                </button>
                {showToolsPanel && editingChapter && (
                  <div
                    className={`w-72 border-l shrink-0 overflow-y-auto p-3 ${isNarrowViewport ? "absolute top-0 h-full z-40 shadow-xl" : ""}`}
                    style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)', ...(isNarrowViewport ? { right: 32 } : {}) }}
                  >
                    <StoryToolsPanel
                      projectId={currentProject.project_id}
                      volume={editingChapter.volume}
                      chapter={editingChapter.chapter}
                    />
                  </div>
                )}
              </>
            )}
          </div>
        ) : (
          <div className="flex-1 flex items-center justify-center">
            <div className="text-center">
              <div className="text-4xl mb-4">📚</div>
              <h2 className="text-lg font-medium mb-2">未选择项目</h2>
              <p className="text-sm" style={{ color: 'var(--muted-foreground)' }}>
                请在侧边栏选择一个项目，或
                <Link href="/projects" className="text-blue-500 hover:underline ml-1">
                  新建项目
                </Link>
              </p>
            </div>
          </div>
        )}

        {currentProject?.project_id && (
          <MediaStudio
            projectId={currentProject.project_id}
            open={showMediaStudio}
            onClose={() => setShowMediaStudio(false)}
          />
        )}
          </div>
        </div>

      <StatusBar
        phaseLabel={currentPhase ? WORKFLOW_PHASES[currentPhase as WorkflowPhase]?.label : undefined}
        totalWords={totalWords}
        targetWords={Number(currentProject?.target_words) || 0}
        modelName={modelName}
      />
      </div>
    </div>

        {readingChapter && currentProject && (() => {
          const sorted = [...chaptersList].sort(
            (a, b) => a.volume - b.volume || a.chapter - b.chapter
          );
          const idx = sorted.findIndex(
            (c) => c.volume === readingChapter.volume && c.chapter === readingChapter.chapter
          );
          const prev = idx > 0 ? sorted[idx - 1] : null;
          const next = idx >= 0 && idx < sorted.length - 1 ? sorted[idx + 1] : null;
          return (
            <ChapterReadingModal
              projectId={currentProject.project_id}
              volume={readingChapter.volume}
              chapter={readingChapter.chapter}
              title={readingChapter.title}
              isOpen={true}
              onClose={() => setReadingChapter(null)}
              onNavigate={(dir) => {
                const target = dir === 'prev' ? prev : next;
                if (target) {
                  loadChapterContent(target.volume, target.chapter, target.title || `第${target.chapter}章`);
                }
              }}
              hasPrev={!!prev}
              hasNext={!!next}
            />
          );
        })()}
    </>
    );
  }
