'use client';

import { motion, AnimatePresence } from 'framer-motion';
import {
  PanelLeftClose,
  PanelLeft,
  Send,
  Mic,
  Paperclip,
  Sparkles,
  MessageSquare,
  Wrench,
  Brain,
  Plus,
  Loader2,
  LogOut,
  User,
  Bot,
  FolderPlus,
  Settings,
  X,
  FileText,
  Globe,
  Upload,
  StopCircle,
  Square,
  Check,
  ChevronRight,
  ArrowRight,
  BarChart2,
  Target,
  Flame,
  BookOpen,
  TrendingUp,
  RefreshCw,
  Download,
} from 'lucide-react';
import { useAppStore, WORKFLOW_PHASES, PHASE_ORDER, WorkflowPhase } from '@/store';
import { Sidebar } from '@/components/layout/Sidebar';
import { AgentTeam, AgentCard } from '@/components/agents/AgentAvatar';
import { ProgressBar } from '@/components/gamification/Progress';
import { ThemeToggle } from '@/components/layout/ThemeToggle';
import { ModelSettings } from '@/components/layout/ModelSettings';
import { LoadingIndicator, SimpleLoading } from '@/components/ui/LoadingIndicator';
import { useState, useEffect, useRef, lazy, Suspense } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { api, Project } from '@/lib/api';

// 导入 workspace 状态 hook
import { useWorkspaceState, SLASH_COMMANDS } from '@/hooks/useWorkspaceState';

// 动态导入新工作区组件以避免SSR问题
const ContentFirstWorkspace = lazy(() => import('@/components/workspace/NewWorkspaceLayout').then(mod => ({ default: mod.NewWorkspaceLayout })));

// 内容优先模式包装组件
interface ContentFirstWorkspaceClientProps {
  projectId: string;
  chapters: any[];
}

function ContentFirstWorkspaceClient({ projectId, chapters }: ContentFirstWorkspaceClientProps) {
  const { loadChaptersList, user } = useAppStore();
  const [messages, setMessages] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  
  const sendChapterChat = async (chapterId: string, message: string) => {
    if (!projectId || !message.trim()) return "";
    setLoading(true);
    try {
      const token = localStorage.getItem("token");
      const response = await fetch(`/api/projects/${projectId}/chapter-chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({ chapter_id: chapterId, message }),
      });
      const data = await response.json();
      return data.response || "";
    } catch (error) {
      console.error("Chat error:", error);
      return "网络错误";
    } finally {
      setLoading(false);
    }
  };
  
  const startChapterReview = async (volume: number, chapter: number) => {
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
        body: JSON.stringify({ volume, chapter, review_type: "all" }),
      });
      const data = await response.json();
      if (data.success) {
        return {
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
      }
      return null;
    } catch (error) {
      console.error("Review error:", error);
      return null;
    } finally {
      setLoading(false);
    }
  };
  
  const applySuggestion = async (chapterId: string, suggestion: string, original: string) => {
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
        body: JSON.stringify({ chapter_id: chapterId, suggestion, original_text: original }),
      });
      const data = await response.json();
      return data.success || false;
    } catch (error) {
      console.error("Apply suggestion error:", error);
      return false;
    }
  };
  
  return (
    <Suspense fallback={<div className="flex-1 flex items-center justify-center"><Loader2 className="animate-spin" /></div>}>
      <ContentFirstWorkspace
        projectId={projectId}
        chapters={chapters}
        onChapterSelect={(volume, chapter) => {
          console.log(`Selected: 卷${volume} 第${chapter}章`);
        }}
        onChapterChat={sendChapterChat}
        onChapterReview={startChapterReview}
        onApplySuggestion={applySuggestion}
        chatMessages={messages}
        teamMessages={[]}
        onSendChat={(content, chapterId) => {
          setMessages(prev => [...prev, { id: `msg_${Date.now()}`, type: 'user', content, timestamp: Date.now(), chapterId }]);
        }}
        onSendTeamMessage={(content) => {
          console.log('Team message:', content);
        }}
      />
    </Suspense>
  );
}

// 协调者角色
const COORDINATOR = {
  id: 'coordinator',
  name: '流光',
  role: '创作协调者',
  description: '接收您的指令，协调AI团队完成任务',
  icon: '🤖',
  color: '#3B82F6',
};

// 消息ID计数器（确保唯一性）
let messageIdCounter = 0;
const generateMessageId = () => {
  const random = Math.random().toString(36).substring(2, 8);
  return `msg-${Date.now()}-${++messageIdCounter}-${random}`;
};

export default function WorkspacePage() {
  const router = useRouter();
  const { 
    sidebarCollapsed, 
    toggleSidebar, 
    agents, 
    activeAgent,
    messages,
    rightPanelTab,
    setRightPanelTab,
    currentProject,
    projects,
    loadProjects,
    loadProject,
    isLoading,
    writeChapter,
    addMessage,
    updateMessage,
    clearMessages,
    updateAgentStatus,
    user,
    isAuthenticated,
    logout,
    rehydrate,
    createProject,
    // 工作流状态
    currentPhase,
    phaseData,
    isWorkflowCompleted,
    currentPhaseOptions,
    currentPhaseContent,
    setCurrentPhase,
    updatePhaseData,
    advanceToNextPhase,
    setCurrentPhaseOptions,
    setCurrentPhaseContent,
    resetWorkflow,
    completeWorkflow,
    // 章节列表
    loadChaptersList,
    chaptersList,
    totalChaptersWords,
    chaptersLoading,
  } = useAppStore();
  
  const [inputValue, setInputValue] = useState('');
  const [inputHistory, setInputHistory] = useState<string[]>([]); // 输入历史
  const [historyIndex, setHistoryIndex] = useState(-1); // 当前历史位置（-1表示新输入）
  const [showMentionList, setShowMentionList] = useState(false); // @ 提及列表
  const [mentionFilter, setMentionFilter] = useState(''); // @ 过滤文字
  const [mentionStartPos, setMentionStartPos] = useState(-1); // @ 起始位置
  const [showSlashCommands, setShowSlashCommands] = useState(false); // 快捷指令列表
  const [slashFilter, setSlashFilter] = useState(''); // 指令过滤
  const [isWriting, setIsWriting] = useState(false);
  
  // 新工作台布局模式开关
  const [workspaceMode, setWorkspaceMode] = useState<'classic' | 'content-first'>('classic');
  
  // 快捷指令定义 - 已移至 hooks/useWorkspaceState.ts
  const [chapterContent, setChapterContent] = useState('');
  const [newProjectGenre, setNewProjectGenre] = useState('科幻');
  const [newProjectStyle, setNewProjectStyle] = useState('轻松幽默');
  const [newProjectIdea, setNewProjectIdea] = useState('');
  const [isCreatingProject, setIsCreatingProject] = useState(false);
  const [bookNameSuggestions, setBookNameSuggestions] = useState<any[]>([]);
  const [finalBookNames, setFinalBookNames] = useState<any[]>([]);
  const [discussionLog, setDiscussionLog] = useState<string[]>([]);
  const [isDiscussing, setIsDiscussing] = useState(false);
  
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
  useEffect(() => {
    if (typeof window !== 'undefined' && currentProject?.project_id && messages.length > 0) {
      const key = `chat_history_${currentProject.project_id}`;
      // 只保存最近100条消息
      const savedMessages = messages.slice(-100).map(m => ({
        ...m,
        timestamp: m.timestamp.toISOString(),
      }));
      localStorage.setItem(key, JSON.stringify(savedMessages));
    }
  }, [messages, currentProject?.project_id]);

  // 对话历史恢复 - 从 localStorage 加载
  useEffect(() => {
    if (typeof window !== 'undefined' && currentProject?.project_id && messages.length === 0) {
      const key = `chat_history_${currentProject.project_id}`;
      const saved = localStorage.getItem(key);
      if (saved) {
        try {
          const savedMessages = JSON.parse(saved);
          // 恢复最近20条消息，并为每条消息生成新的唯一ID
          savedMessages.slice(-20).forEach((m: any) => {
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
    if (projects.length === 0 && !currentProject) {
      // 无项目，重定向到项目列表
      router.push('/projects');
      return;
    }
    
    // 如果有项目但没有当前项目，自动加载第一个项目的详情
    if (projects.length > 0 && !currentProject) {
      loadProject(projects[0].project_id);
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
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
      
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
    
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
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
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
    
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
    
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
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
    let progressMessageId = generateMessageId();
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
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
      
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
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
      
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
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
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
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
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
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
      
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
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
      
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

  // 选择项目
  const handleSelectProject = async (project: Project) => {
    await loadProject(project.project_id);
    setInitState('ready');
    addMessage({
      id: generateMessageId(),
      fromAgent: COORDINATOR.name,
      content: `已切换到项目「${project.name}」。有什么我可以帮助您的吗？`,
      timestamp: new Date(),
      type: 'notification',
    });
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
    <div className="h-screen flex overflow-hidden" style={{ backgroundColor: 'var(--background)' }}>
      <Sidebar 
        onOpenResourcePanel={fetchResource} 
        onOpenChapter={loadChapterContent}
        onRenameChapter={(volume, chapter, currentTitle) => {
          setRenameChapter({ volume, chapter, currentTitle });
          setNewTitle(currentTitle);
        }}
      />
      
      <div className="flex-1 flex flex-col">
        <header 
          className="h-14 border-b flex items-center justify-between px-4"
          style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
        >
          <div className="flex items-center gap-3">
            <button
              onClick={toggleSidebar}
              className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800"
            >
              {sidebarCollapsed ? <PanelLeft size={20} /> : <PanelLeftClose size={20} />}
            </button>
            <h1 className="font-semibold" style={{ color: 'var(--foreground)' }}>
              工作台
            </h1>
            
            {/* 项目切换下拉菜单 */}
            <div className="relative">
              <button
                onClick={() => {
                  const dropdown = document.getElementById('project-dropdown');
                  if (dropdown) dropdown.classList.toggle('hidden');
                }}
                className="flex items-center gap-2 px-3 py-1.5 rounded-lg text-sm transition-colors"
                style={{ 
                  backgroundColor: 'var(--muted)',
                  color: 'var(--foreground)'
                }}
              >
                <span className="text-lg">📚</span>
                <span className="max-w-32 truncate">
                  {currentProject?.name || '选择项目'}
                </span>
                <span className="text-xs opacity-50">▼</span>
              </button>
              
              {/* 下拉菜单 */}
              <div 
                id="project-dropdown"
                className="hidden absolute top-full left-0 mt-1 w-64 rounded-lg shadow-lg border z-50"
                style={{ 
                  backgroundColor: 'var(--card)', 
                  borderColor: 'var(--border)' 
                }}
              >
                <div className="p-2 border-b" style={{ borderColor: 'var(--border)' }}>
                  <div className="text-xs uppercase tracking-wider opacity-50">切换项目</div>
                </div>
                <div className="max-h-64 overflow-y-auto">
                  {projects.map((project) => (
                    <button
                      key={project.project_id}
                      onClick={async () => {
                        await handleSelectProject(project);
                        const dropdown = document.getElementById('project-dropdown');
                        if (dropdown) dropdown.classList.add('hidden');
                      }}
                      className={`w-full flex items-center gap-3 p-3 text-left hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors ${
                        currentProject?.project_id === project.project_id ? 'bg-blue-50 dark:bg-blue-900/20' : ''
                      }`}
                    >
                      <span className="text-lg">📖</span>
                      <div className="flex-1 min-w-0">
                        <div className="font-medium text-sm truncate" style={{ color: 'var(--foreground)' }}>
                          {project.name || '未命名项目'}
                        </div>
                        <div className="text-xs opacity-60" style={{ color: 'var(--muted-foreground)' }}>
                          {project.genre || '未知类型'}
                        </div>
                      </div>
                      {currentProject?.project_id === project.project_id && (
                        <span className="text-green-500 text-sm">✓</span>
                      )}
                    </button>
                  ))}
                </div>
                <div className="p-2 border-t" style={{ borderColor: 'var(--border)' }}>
                  <button
                    onClick={() => {
                      const dropdown = document.getElementById('project-dropdown');
                      if (dropdown) dropdown.classList.add('hidden');
                      router.push('/projects');
                    }}
                    className="w-full flex items-center gap-2 p-2 rounded-lg text-sm hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
                    style={{ color: 'var(--primary)' }}
                  >
                    <FolderPlus size={16} />
                    新建项目
                  </button>
                </div>
              </div>
            </div>
          </div>
          
          <div className="flex items-center gap-3">
            <ThemeToggle />
            
            {/* 模型设置按钮 */}
            <button
              onClick={() => setShowModelSettings(true)}
              className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
              title="模型设置"
            >
              <Settings size={18} style={{ color: 'var(--muted-foreground)' }} />
            </button>
            
            {isAuthenticated && user ? (
              <div className="flex items-center gap-2">
                <div className="flex items-center gap-1 text-sm" style={{ color: 'var(--muted-foreground)' }}>
                  <User size={16} />
                  <span>{user.username}</span>
                </div>
                <button
                  onClick={handleLogout}
                  className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800"
                  title="退出登录"
                >
                  <LogOut size={18} style={{ color: 'var(--muted-foreground)' }} />
                </button>
              </div>
            ) : (
              <Link
                href="/login"
                className="px-3 py-1.5 rounded-lg text-sm font-medium text-white"
                style={{ backgroundColor: 'var(--primary)' }}
              >
                登录
              </Link>
            )}
            
            {/* 工作台模式切换 */}
            <div className="flex items-center gap-1 ml-2 px-1 py-0.5 rounded-lg bg-gray-100 dark:bg-gray-800">
              <button
                onClick={() => setWorkspaceMode('classic')}
                className={`px-2 py-1 text-xs rounded transition-colors ${
                  workspaceMode === 'classic' 
                    ? 'bg-white dark:bg-gray-700 shadow-sm font-medium' 
                    : 'hover:bg-gray-200 dark:hover:bg-gray-700'
                }`}
                title="经典模式 - 对话优先"
              >
                对话
              </button>
              <button
                onClick={() => setWorkspaceMode('content-first')}
                className={`px-2 py-1 text-xs rounded transition-colors ${
                  workspaceMode === 'content-first' 
                    ? 'bg-white dark:bg-gray-700 shadow-sm font-medium' 
                    : 'hover:bg-gray-200 dark:hover:bg-gray-700'
                }`}
                title="内容优先模式 - 章节内容为主"
              >
                内容
              </button>
            </div>
          </div>
        </header>
        
        {/* 内容优先模式 - 全屏显示新布局 */}
        {workspaceMode === 'content-first' && currentProject && (
          <div className="flex-1 flex overflow-hidden">
            <ContentFirstWorkspaceClient projectId={currentProject.project_id} chapters={chaptersList} />
          </div>
        )}
        
        {/* 经典模式 */}
        {workspaceMode === 'classic' && (
          <div className="flex-1 flex overflow-hidden">
            <main className="flex-1 flex flex-col overflow-hidden">
            <div 
              className="border-b p-3 flex items-center gap-3"
              style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
            >
              <div className="flex items-center gap-2">
                <span className="text-2xl">{COORDINATOR.icon}</span>
                <div>
                  <div className="font-medium" style={{ color: 'var(--foreground)' }}>
                    {COORDINATOR.name}
                  </div>
                  <div className="text-xs" style={{ color: 'var(--muted-foreground)' }}>
                    {COORDINATOR.role}
                  </div>
                </div>
              </div>
              <div className="flex-1" />
              <div className="text-sm" style={{ color: 'var(--muted-foreground)' }}>
                {currentProject ? (
                  <>当前项目：<span className="font-medium">{currentProject.name}</span></>
                ) : (
                  <span className="text-orange-500">未选择项目</span>
                )}
              </div>
            </div>

            {/* 工作流进度条 */}
            {currentProject && (
              <div 
                className="border-b px-4 py-2"
                style={{ borderColor: 'var(--border)', backgroundColor: 'var(--background)' }}
              >
                <div className="flex items-center gap-2 overflow-x-auto">
                  {PHASE_ORDER.filter(p => p !== 'completed').map((phaseKey, index) => {
                    const phase = WORKFLOW_PHASES[phaseKey];
                    const currentIndex = PHASE_ORDER.indexOf(currentPhase as WorkflowPhase);
                    const phaseIndex = PHASE_ORDER.indexOf(phaseKey);
                    const isCompleted = phaseIndex < currentIndex;
                    const isCurrent = phaseKey === currentPhase;
                    const isPending = phaseIndex > currentIndex;
                    
                    return (
                      <div key={phaseKey} className="flex items-center">
                        <button
                          onClick={() => {
                            // 已完成的阶段可以回顾
                            if (isCompleted) {
                              handlePhaseReview(phaseKey);
                            }
                          }}
                          className={`
                            flex items-center gap-1.5 px-2 py-1 rounded-full text-xs whitespace-nowrap transition-all
                            ${isCompleted ? 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400 cursor-pointer hover:bg-green-200' : ''}
                            ${isCurrent ? 'bg-blue-500 text-white shadow-md' : ''}
                            ${isPending ? 'bg-gray-100 text-gray-400 dark:bg-gray-800 dark:text-gray-500' : ''}
                          `}
                        >
                          <span>{phase.leaderIcon}</span>
                          <span className="font-medium">{phase.label}</span>
                          {isCompleted && <span>✓</span>}
                        </button>
                        {index < PHASE_ORDER.filter(p => p !== 'completed').length - 1 && (
                          <div 
                            className={`w-4 h-0.5 mx-1 ${isCompleted ? 'bg-green-400' : 'bg-gray-300 dark:bg-gray-700'}`}
                          />
                        )}
                      </div>
                    );
                  })}
                </div>
                              {isWorkflowCompleted && (
                                <div className="mt-2 text-xs text-center text-green-600 dark:text-green-400">
                                  🎉 小说创作完成！现在可以自由对话或继续创作
                                </div>
                              )}              </div>
            )}

            <div className="flex-1 overflow-y-auto p-4">
              {messages.length === 0 ? (
                <div className="max-w-2xl mx-auto">
                  {/* 欢迎区域 */}
                  <div className="text-center mb-8">
                    <div className="text-6xl mb-4">📚</div>
                    <h2 className="text-2xl font-bold mb-2" style={{ color: 'var(--foreground)' }}>
                      开始你的创作之旅
                    </h2>
                    <p style={{ color: 'var(--muted-foreground)' }}>
                      当前阶段：<strong style={{ color: 'var(--primary)' }}>{WORKFLOW_PHASES[currentPhase as WorkflowPhase]?.leaderIcon} {WORKFLOW_PHASES[currentPhase as WorkflowPhase]?.label}</strong>
                    </p>
                  </div>
                  
                  {/* 当前阶段提示 */}
                  <div 
                    className="p-4 rounded-xl border mb-6"
                    style={{ borderColor: 'var(--primary)', backgroundColor: 'rgba(59, 130, 246, 0.05)' }}
                  >
                    <h3 className="font-medium mb-2" style={{ color: 'var(--primary)' }}>
                      💡 {WORKFLOW_PHASES[currentPhase as WorkflowPhase]?.userAction}
                    </h3>
                    <p className="text-sm" style={{ color: 'var(--muted-foreground)' }}>
                      {currentPhase === 'idea' && '描述你的故事构思，比如"一个程序员穿越到修仙世界，用代码思维修炼功法"'}
                      {currentPhase === 'book_name' && 'AI团队将讨论生成书名建议，你可以选择或自定义'}
                      {currentPhase === 'worldview' && '构建故事的世界背景、设定和规则'}
                      {currentPhase === 'characters' && '设计主角、女主和其他重要角色'}
                      {currentPhase === 'outline' && '规划剧情大纲，包括卷册和章节'}
                      {currentPhase === 'writing' && '开始撰写章节正文'}
                      {currentPhase === 'review' && '审核已完成的内容，进行修改'}
                    </p>
                  </div>
                  
                  {/* 快捷操作按钮 */}
                  <div className="grid grid-cols-2 gap-3">
                    {currentPhase === 'idea' && (
                      <>
                        <button
                          onClick={() => {
                            setInputValue('我想写一个科幻小说，主角是一个AI研究员穿越到1966年附身世界第一台机器人');
                          }}
                          className="p-4 rounded-lg border text-left hover:border-blue-400 transition-colors"
                          style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
                        >
                          <div className="text-2xl mb-2">🤖</div>
                          <div className="font-medium text-sm mb-1" style={{ color: 'var(--foreground)' }}>AI穿越故事</div>
                          <div className="text-xs" style={{ color: 'var(--muted-foreground)' }}>现代人附身世界第一台AI机器人</div>
                        </button>
                        <button
                          onClick={() => {
                            setInputValue('我想写一个修仙小说，主角是一个程序员，用代码思维修炼功法');
                          }}
                          className="p-4 rounded-lg border text-left hover:border-blue-400 transition-colors"
                          style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
                        >
                          <div className="text-2xl mb-2">⚡</div>
                          <div className="font-medium text-sm mb-1" style={{ color: 'var(--foreground)' }}>代码修仙</div>
                          <div className="text-xs" style={{ color: 'var(--muted-foreground)' }}>程序员穿越修仙世界</div>
                        </button>
                        <button
                          onClick={() => {
                            setInputValue('我想写一个都市小说，主角获得读心术能力，在职场纵横捭阖');
                          }}
                          className="p-4 rounded-lg border text-left hover:border-blue-400 transition-colors"
                          style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
                        >
                          <div className="text-2xl mb-2">🧠</div>
                          <div className="font-medium text-sm mb-1" style={{ color: 'var(--foreground)' }}>都市异能</div>
                          <div className="text-xs" style={{ color: 'var(--muted-foreground)' }}>读心术+职场商战</div>
                        </button>
                        <button
                          onClick={() => {
                            setInputValue('帮我生成一个创意');
                          }}
                          className="p-4 rounded-lg border text-left hover:border-blue-400 transition-colors"
                          style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
                        >
                          <div className="text-2xl mb-2">🎲</div>
                          <div className="font-medium text-sm mb-1" style={{ color: 'var(--foreground)' }}>随机创意</div>
                          <div className="text-xs" style={{ color: 'var(--muted-foreground)' }}>让AI帮你生成灵感</div>
                        </button>
                      </>
                    )}
                    {currentPhase === 'book_name' && (
                      <button
                        onClick={() => setInputValue('讨论书名')}
                        className="col-span-2 p-4 rounded-lg border text-center hover:border-blue-400 transition-colors"
                        style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
                      >
                        <div className="text-2xl mb-2">📚</div>
                        <div className="font-medium" style={{ color: 'var(--foreground)' }}>开始讨论书名</div>
                      </button>
                    )}
                    {currentPhase === 'worldview' && (
                      <button
                        onClick={() => setInputValue('帮我构建世界观')}
                        className="col-span-2 p-4 rounded-lg border text-center hover:border-blue-400 transition-colors"
                        style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
                      >
                        <div className="text-2xl mb-2">🌍</div>
                        <div className="font-medium" style={{ color: 'var(--foreground)' }}>开始构建世界观</div>
                      </button>
                    )}
                    {currentPhase === 'characters' && (
                      <button
                        onClick={() => setInputValue('帮我设计主角')}
                        className="col-span-2 p-4 rounded-lg border text-center hover:border-blue-400 transition-colors"
                        style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
                      >
                        <div className="text-2xl mb-2">👤</div>
                        <div className="font-medium" style={{ color: 'var(--foreground)' }}>开始设计角色</div>
                      </button>
                    )}
                    {currentPhase === 'outline' && (
                      <button
                        onClick={() => setInputValue('帮我规划大纲')}
                        className="col-span-2 p-4 rounded-lg border text-center hover:border-blue-400 transition-colors"
                        style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
                      >
                        <div className="text-2xl mb-2">📖</div>
                        <div className="font-medium" style={{ color: 'var(--foreground)' }}>开始规划大纲</div>
                      </button>
                    )}
                    {currentPhase === 'writing' && (
                      <button
                        onClick={() => setInputValue('开始写第一章')}
                        className="col-span-2 p-4 rounded-lg border text-center hover:border-blue-400 transition-colors"
                        style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
                      >
                        <div className="text-2xl mb-2">✍️</div>
                        <div className="font-medium" style={{ color: 'var(--foreground)' }}>开始撰写正文</div>
                      </button>
                    )}
                    {currentPhase === 'review' && (
                      <button
                        onClick={() => setInputValue('审核已有内容')}
                        className="col-span-2 p-4 rounded-lg border text-center hover:border-blue-400 transition-colors"
                        style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
                      >
                        <div className="text-2xl mb-2">📝</div>
                        <div className="font-medium" style={{ color: 'var(--foreground)' }}>开始审核内容</div>
                      </button>
                    )}
                  </div>
                  
                  {/* 底部提示 */}
                  <p className="text-center text-xs mt-6" style={{ color: 'var(--muted-foreground)' }}>
                    或直接在下方输入框输入你的想法
                  </p>
                </div>
              ) : (
                <div className="max-w-3xl mx-auto space-y-4">
                  {messages.map((msg) => (
                    <div 
                      key={msg.id}
                      id={`message-${msg.id}`}
                      className={`flex gap-3 ${msg.fromAgent === '用户' ? 'justify-end' : ''}`}
                    >
                      {msg.fromAgent !== '用户' && (
                        <div 
                          className="w-8 h-8 rounded-full flex items-center justify-center text-lg"
                          style={{ 
                            backgroundColor: msg.fromAgent === COORDINATOR.name ? COORDINATOR.color : '#6366f1'
                          }}
                        >
                          {msg.fromAgent === COORDINATOR.name ? '🤖' : 
                           msg.fromAgent === '笔墨' ? '✍️' :
                           msg.fromAgent === '世建' ? '🌍' :
                           msg.fromAgent === '情策' ? '📖' :
                           msg.fromAgent === '人设' ? '👤' : '💬'}
                        </div>
                      )}
                      <div 
                        className={`max-w-[80%] p-3 rounded-lg ${
                          msg.fromAgent === '用户' 
                            ? 'bg-blue-500 text-white' 
                            : msg.type === 'task'
                            ? 'border'
                            : ''
                        }`}
                        style={msg.fromAgent !== '用户' ? { 
                          backgroundColor: msg.type === 'task' 
                            ? 'rgba(34, 197, 94, 0.1)' 
                            : 'var(--card)',
                          border: msg.type === 'task' 
                            ? '1px solid rgba(34, 197, 94, 0.3)' 
                            : '1px solid var(--border)',
                          color: 'var(--foreground)'
                        } : {}}
                      >
                        <div className="flex items-center justify-between gap-4 mb-1">
                          <div className="text-xs font-medium" style={{ color: 'var(--muted-foreground)' }}>{msg.fromAgent}</div>
                          <div className="text-xs opacity-50" style={{ color: 'var(--muted-foreground)' }}>
                            {msg.timestamp instanceof Date ? msg.timestamp.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }) : new Date(msg.timestamp).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })}
                          </div>
                        </div>
                        <div className="whitespace-pre-wrap text-sm" style={{ color: 'var(--foreground)' }}>{msg.content}</div>
                        
                        {/* 书名选择按钮 - 当有书名选项且是最后一条协调者消息时显示 */}
                        {finalBookNames.length > 0 && 
                         msg.fromAgent === COORDINATOR.name && 
                         msg.content.includes('推荐书名') && 
                         messages[messages.length - 1]?.id === msg.id && (
                          <div className="mt-3 flex gap-2 flex-wrap">
                            {finalBookNames.slice(0, 3).map((item: any, i: number) => (
                              <button
                                key={i}
                                onClick={() => handleSelectBookName(item.name)}
                                className="px-3 py-1.5 rounded-lg text-sm font-medium bg-blue-500 text-white hover:bg-blue-600 transition-colors"
                              >
                                {i + 1}. 《{item.name}》
                              </button>
                            ))}
                            <button
                              onClick={() => handleUserBookNameIdea('重新生成')}
                              disabled={isDiscussing}
                              className="px-3 py-1.5 rounded-lg text-sm font-medium border hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors disabled:opacity-50"
                              style={{ borderColor: 'var(--border)' }}
                            >
                              🔄 换一批
                            </button>
                          </div>
                        )}
                      </div>
                    </div>
                  ))}
                  
                  {(isProcessing || isDiscussing || isWriting) && (
                    <div className="flex gap-3">
                      <div 
                        className="w-8 h-8 rounded-full flex items-center justify-center text-lg breathing-animation"
                        style={{ 
                          backgroundColor: COORDINATOR.color,
                          boxShadow: '0 0 30px rgba(59, 130, 246, 0.8), 0 0 60px rgba(59, 130, 246, 0.4)'
                        }}
                      >
                        🤖
                      </div>
                      <div 
                        className="p-3 rounded-lg processing-glow"
                        style={{ 
                          backgroundColor: 'var(--card)',
                          border: '2px solid rgba(59, 130, 246, 0.5)'
                        }}
                      >
                        <div className="flex items-center gap-3" style={{ color: 'var(--foreground)' }}>
                          <div className="flex gap-1">
                            <span className="w-2 h-2 rounded-full bg-blue-500 animate-bounce" style={{ animationDelay: '0ms' }} />
                            <span className="w-2 h-2 rounded-full bg-blue-500 animate-bounce" style={{ animationDelay: '150ms' }} />
                            <span className="w-2 h-2 rounded-full bg-blue-500 animate-bounce" style={{ animationDelay: '300ms' }} />
                          </div>
                          <span className="font-medium breathing-text">
                            {isWriting ? '✍️ 笔墨正在创作中...' : isDiscussing ? '🌍 AI团队讨论书名中...' : '🤔 流光思考中...'}
                          </span>
                          <button
                            onClick={stopProcessing}
                            className="ml-2 px-3 py-1 text-sm rounded-lg bg-red-500/20 text-red-500 hover:bg-red-500/30 transition-colors flex items-center gap-1"
                          >
                            <Square size={12} />
                            停止
                          </button>
                        </div>
                      </div>
                    </div>
                  )}
                  
                  <div ref={messagesEndRef} />
                </div>
              )}
            </div>

            <div 
              className="border-t p-4"
              style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
            >
              <div className="max-w-3xl mx-auto">
                {/* 已上传文件列表 */}
                {uploadedFiles.length > 0 && (
                  <div className="flex flex-wrap gap-2 mb-2 p-2 rounded-lg" style={{ backgroundColor: 'var(--muted)' }}>
                    {uploadedFiles.map((file, index) => (
                      <div 
                        key={index} 
                        className="flex items-center gap-1 px-2 py-1 rounded text-xs"
                        style={{ backgroundColor: 'var(--card)', border: '1px solid var(--border)' }}
                      >
                        <FileText size={12} />
                        <span className="max-w-24 truncate">{file.name}</span>
                        <button 
                          onClick={() => removeUploadedFile(index)}
                          className="ml-1 hover:text-red-500"
                        >
                          <X size={12} />
                        </button>
                      </div>
                    ))}
                  </div>
                )}
                
                <div 
                  className="flex items-center gap-2 p-3 rounded-lg border"
                  style={{ borderColor: 'var(--border)', backgroundColor: 'var(--background)' }}
                >
                  <input
                    type="file"
                    ref={fileInputRef}
                    onChange={(e) => handleFileUpload(e.target.files)}
                    className="hidden"
                    multiple
                  />
                  <button 
                    onClick={() => fileInputRef.current?.click()}
                    className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
                    title="上传附件"
                  >
                    <Paperclip size={20} style={{ color: 'var(--muted-foreground)' }} />
                  </button>
                  <div className="relative flex-1">
                    <input
                      type="text"
                      value={inputValue}
                      onChange={(e) => {
                        const value = e.target.value;
                        setInputValue(value);
                        setHistoryIndex(-1); // 输入时重置历史位置
                        
                        // 检测 / 符号，触发快捷指令
                        if (value.startsWith('/')) {
                          const afterSlash = value.slice(1);
                          setSlashFilter(afterSlash);
                          setShowSlashCommands(true);
                          setShowMentionList(false);
                        }
                        // 检测 @ 符号，触发自动补全
                        else {
                          setShowSlashCommands(false);
                          const lastAtIndex = value.lastIndexOf('@');
                          if (lastAtIndex !== -1 && (lastAtIndex === 0 || value[lastAtIndex - 1] === ' ')) {
                            const afterAt = value.slice(lastAtIndex + 1);
                            if (!afterAt.includes(' ')) {
                              setMentionFilter(afterAt);
                              setMentionStartPos(lastAtIndex);
                              setShowMentionList(true);
                            } else {
                              setShowMentionList(false);
                            }
                          } else {
                            setShowMentionList(false);
                          }
                        }
                      }}
                      onKeyDown={(e) => {
                        // 快捷指令选择
                        if (showSlashCommands) {
                          const filteredCmds = SLASH_COMMANDS.filter(c => 
                            c.cmd.toLowerCase().includes(slashFilter.toLowerCase())
                          );
                          if (e.key === 'Escape') {
                            e.preventDefault();
                            setShowSlashCommands(false);
                          } else if ((e.key === 'Tab' || e.key === 'Enter') && filteredCmds.length > 0) {
                            e.preventDefault();
                            setInputValue(filteredCmds[0].action);
                            setShowSlashCommands(false);
                          }
                          return;
                        }
                        
                        // @ 自动补全选择
                        if (showMentionList) {
                          const filteredAgents = [...agents, COORDINATOR].filter(a => 
                            a.name.toLowerCase().includes(mentionFilter.toLowerCase())
                          );
                          
                          if (e.key === 'Escape') {
                            e.preventDefault();
                            setShowMentionList(false);
                          } else if ((e.key === 'Tab' || e.key === 'Enter') && filteredAgents.length > 0) {
                            e.preventDefault();
                            const selectedAgent = filteredAgents[0];
                            const newValue = inputValue.slice(0, mentionStartPos) + '@' + selectedAgent.name + ' ';
                            setInputValue(newValue);
                            setShowMentionList(false);
                          }
                          return;
                        }
                        
                        if (e.key === 'Enter' && !e.shiftKey) {
                          e.preventDefault();
                          handleSendMessage();
                        } else if (e.key === 'ArrowUp') {
                          e.preventDefault();
                          if (inputHistory.length > 0) {
                            const newIndex = historyIndex < inputHistory.length - 1 ? historyIndex + 1 : historyIndex;
                            setHistoryIndex(newIndex);
                            setInputValue(inputHistory[newIndex] || '');
                          }
                        } else if (e.key === 'ArrowDown') {
                          e.preventDefault();
                          if (historyIndex > 0) {
                            const newIndex = historyIndex - 1;
                            setHistoryIndex(newIndex);
                            setInputValue(inputHistory[newIndex] || '');
                          } else if (historyIndex === 0) {
                            setHistoryIndex(-1);
                            setInputValue('');
                          }
                        }
                      }}
                      placeholder="输入指令，或 @成员 /指令 快捷操作..."
                      className="w-full bg-transparent outline-none"
                      style={{ color: 'var(--foreground)' }}
                      disabled={isProcessing}
                    />
                    
                    {/* 快捷指令下拉框 */}
                    {showSlashCommands && (
                      <div 
                        className="absolute bottom-full left-0 mb-1 bg-white dark:bg-gray-800 border rounded-lg shadow-lg overflow-hidden z-50 min-w-[200px]"
                        style={{ borderColor: 'var(--border)' }}
                      >
                        <div className="px-3 py-1 text-xs opacity-50 border-b" style={{ borderColor: 'var(--border)' }}>快捷指令</div>
                        {SLASH_COMMANDS
                          .filter(c => c.cmd.toLowerCase().includes(slashFilter.toLowerCase()))
                          .map((cmd) => (
                            <button
                              key={cmd.cmd}
                              onClick={() => {
                                setInputValue(cmd.action);
                                setShowSlashCommands(false);
                              }}
                              className="w-full px-3 py-2 text-left hover:bg-blue-50 dark:hover:bg-blue-900/30 flex items-center justify-between transition-colors"
                            >
                              <span className="font-mono text-sm" style={{ color: '#10B981' }}>/{cmd.cmd}</span>
                              <span className="text-xs opacity-60">{cmd.desc}</span>
                            </button>
                          ))
                        }
                        {SLASH_COMMANDS.filter(c => c.cmd.toLowerCase().includes(slashFilter.toLowerCase())).length === 0 && (
                          <div className="px-3 py-2 text-sm opacity-50">无匹配指令</div>
                        )}
                      </div>
                    )}
                    
                    {/* @ 自动补全下拉框 */}
                    {showMentionList && (
                      <div 
                        className="absolute bottom-full left-0 mb-1 bg-white dark:bg-gray-800 border rounded-lg shadow-lg overflow-hidden z-50 min-w-[150px]"
                        style={{ borderColor: 'var(--border)' }}
                      >
                        {[...agents, COORDINATOR]
                          .filter(a => a.name.toLowerCase().includes(mentionFilter.toLowerCase()))
                          .slice(0, 6)
                          .map((agent) => (
                            <button
                              key={agent.id}
                              onClick={() => {
                                const newValue = inputValue.slice(0, mentionStartPos) + '@' + agent.name + ' ';
                                setInputValue(newValue);
                                setShowMentionList(false);
                              }}
                              className="w-full px-3 py-2 text-left hover:bg-blue-50 dark:hover:bg-blue-900/30 flex items-center gap-2 transition-colors"
                            >
                              <span className="text-lg">{agent.icon}</span>
                              <span className="font-medium" style={{ color: '#3B82F6' }}>{agent.name}</span>
                              <span className="text-xs opacity-50">{agent.role}</span>
                            </button>
                          ))
                        }
                        {agents.filter(a => a.name.toLowerCase().includes(mentionFilter.toLowerCase())).length === 0 && (
                          <div className="px-3 py-2 text-sm opacity-50">无匹配成员</div>
                        )}
                      </div>
                    )}
                  </div>
                  <button 
                    onClick={toggleRecording}
                    className={`p-2 rounded-lg transition-colors ${isRecording ? 'bg-red-500 text-white' : 'hover:bg-gray-100 dark:hover:bg-gray-800'}`}
                    title={isRecording ? '停止录音' : '语音输入'}
                  >
                    {isRecording ? <StopCircle size={20} /> : <Mic size={20} style={{ color: 'var(--muted-foreground)' }} />}
                  </button>
                  <button 
                    onClick={handleSendMessage}
                    className="p-2 rounded-lg bg-blue-500 text-white hover:bg-blue-600 disabled:opacity-50"
                    disabled={(!inputValue.trim() && uploadedFiles.length === 0) || isProcessing}
                  >
                    {(isProcessing) ? <Loader2 size={20} className="animate-spin" /> : <Send size={20} />}
                  </button>
                </div>
                <div className="flex items-center gap-4 mt-2 text-xs" style={{ color: 'var(--muted-foreground)' }}>
                  <span>协调者：{COORDINATOR.name}</span>
                  <span>·</span>
                  <span>按 Enter 发送</span>
                  <span>·</span>
                  <span>@成员 /指令</span>
                  <span>·</span>
                  <button 
                    onClick={handleExportChat}
                    className="hover:text-blue-500 transition-colors flex items-center gap-1"
                    title="导出对话记录"
                  >
                    <Download size={12} />
                    导出对话
                  </button>
                </div>
              </div>
            </div>
          </main>

          <aside 
            className="w-80 border-l flex flex-col"
            style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
          >
            <div className="flex border-b" style={{ borderColor: 'var(--border)' }}>
              {[
                { id: 'agents', icon: <Sparkles size={18} />, label: 'AI团队' },
                { id: 'chapters', icon: <BookOpen size={18} />, label: '章节' },
                { id: 'truth', icon: <Brain size={18} />, label: '真相' },
                { id: 'stats', icon: <BarChart2 size={18} />, label: '统计' },
                { id: 'reviews', icon: <Check size={18} />, label: '审核' },
                { id: 'tools', icon: <Wrench size={18} />, label: '工具' },
              ].map((tab) => (
                <button
                  key={tab.id}
                  onClick={() => setRightPanelTab(tab.id)}
                  className="flex-1 flex items-center justify-center py-3 text-sm transition-colors group relative"
                  style={{
                    color: rightPanelTab === tab.id ? 'var(--foreground)' : 'var(--muted-foreground)',
                    borderBottom: rightPanelTab === tab.id ? '2px solid var(--primary)' : 'none',
                  }}
                  title={tab.label}
                >
                  {tab.icon}
                  {/* Tooltip */}
                  <span 
                    className="absolute -bottom-8 left-1/2 -translate-x-1/2 px-2 py-1 rounded text-xs whitespace-nowrap opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none"
                    style={{ backgroundColor: 'var(--foreground)', color: 'var(--background)' }}
                  >
                    {tab.label}
                  </span>
                </button>
              ))}
            </div>

            <div className="flex-1 overflow-y-auto p-4">
              {rightPanelTab === 'agents' && (
                <div className="space-y-3">
                  <div 
                    className="p-3 rounded-lg border"
                    style={{ borderColor: COORDINATOR.color, backgroundColor: `${COORDINATOR.color}10` }}
                  >
                    <div className="flex items-center gap-2">
                      <span className="text-2xl">{COORDINATOR.icon}</span>
                      <div>
                        <div className="font-medium" style={{ color: 'var(--foreground)' }}>{COORDINATOR.name}</div>
                        <div className="text-xs" style={{ color: 'var(--muted-foreground)' }}>{COORDINATOR.role}</div>
                      </div>
                    </div>
                    <div className="text-xs mt-2" style={{ color: 'var(--muted-foreground)' }}>{COORDINATOR.description}</div>
                  </div>
                  
                  <div className="text-xs uppercase tracking-wider opacity-50 my-2">专业团队</div>
                  
                  {agents.map((agent) => (
                    <AgentCard 
                      key={agent.id} 
                      agent={agent} 
                      onTalkToAgent={(agentName) => {
                        setInputValue(`@${agentName} `);
                        // 聚焦到输入框
                        const input = document.querySelector('input[type="text"]') as HTMLInputElement;
                        if (input) input.focus();
                      }}
                    />
                  ))}
                </div>
              )}
              
              {rightPanelTab === 'chapters' && (
                <div className="space-y-4">
                  {/* 章节统计 */}
                  <div className="p-3 rounded-lg flex items-center justify-between" style={{ backgroundColor: 'var(--muted)' }}>
                    <div className="flex items-center gap-2">
                      <BookOpen size={16} style={{ color: 'var(--primary)' }} />
                      <span className="text-sm font-medium">已创作章节</span>
                    </div>
                    <div className="text-sm">
                      <span className="font-bold" style={{ color: 'var(--primary)' }}>{chaptersList.length}</span>
                      <span style={{ color: 'var(--muted-foreground)' }}> 章</span>
                    </div>
                  </div>
                  
                  {/* 总字数 */}
                  <div className="p-3 rounded-lg flex items-center justify-between" style={{ backgroundColor: 'var(--muted)' }}>
                    <div className="flex items-center gap-2">
                      <FileText size={16} style={{ color: '#10b981' }} />
                      <span className="text-sm font-medium">总字数</span>
                    </div>
                    <div className="text-sm">
                      <span className="font-bold" style={{ color: '#10b981' }}>{totalChaptersWords.toLocaleString()}</span>
                      <span style={{ color: 'var(--muted-foreground)' }}> 字</span>
                    </div>
                  </div>
                  
                  {/* 平均字数 */}
                  <div className="p-3 rounded-lg flex items-center justify-between" style={{ backgroundColor: 'var(--muted)' }}>
                    <div className="flex items-center gap-2">
                      <Target size={16} style={{ color: '#f59e0b' }} />
                      <span className="text-sm font-medium">平均字数/章</span>
                    </div>
                    <div className="text-sm">
                      <span className="font-bold" style={{ color: '#f59e0b' }}>
                        {chaptersList.length > 0 ? Math.round(totalChaptersWords / chaptersList.length).toLocaleString() : '-'}
                      </span>
                      <span style={{ color: 'var(--muted-foreground)' }}> 字</span>
                    </div>
                  </div>
                  
                  {/* 创作进度条 */}
                  <div className="p-4 rounded-lg border" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--background)' }}>
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-sm font-medium">创作进度</span>
                      <span className="text-xs" style={{ color: 'var(--muted-foreground)' }}>
                        {((totalChaptersWords / (currentProject?.target_words || 500000)) * 100).toFixed(1)}%
                      </span>
                    </div>
                    <div className="h-2 rounded-full overflow-hidden" style={{ backgroundColor: 'var(--muted)' }}>
                      <div 
                        className="h-full rounded-full transition-all"
                        style={{ 
                          background: 'linear-gradient(90deg, #3b82f6, #8b5cf6)',
                          width: `${Math.min(100, (totalChaptersWords / (currentProject?.target_words || 500000)) * 100)}%` 
                        }}
                      />
                    </div>
                    <div className="text-xs mt-2 text-center" style={{ color: 'var(--muted-foreground)' }}>
                      目标：{currentProject?.target_words?.toLocaleString() || 500000} 字
                    </div>
                  </div>
                  
                  {/* 最近章节 */}
                  {chaptersList.length > 0 && (
                    <div className="p-3 rounded-lg border" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--background)' }}>
                      <h4 className="text-sm font-medium mb-2 flex items-center gap-2">
                        <TrendingUp size={14} style={{ color: 'var(--primary)' }} />
                        最近章节
                      </h4>
                      {chaptersList.slice(-3).reverse().map((chapter) => (
                        <button
                          key={`recent-${chapter.volume}-${chapter.chapter}`}
                          onClick={() => loadChapterContent(chapter.volume, chapter.chapter, chapter.title)}
                          className="w-full p-2 rounded text-left text-sm hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors flex items-center justify-between"
                        >
                          <span className="truncate" style={{ color: 'var(--foreground)' }}>
                            第{chapter.chapter}章 {chapter.title}
                          </span>
                          <span className="text-xs opacity-50">{chapter.word_count.toLocaleString()}字</span>
                        </button>
                      ))}
                    </div>
                  )}
                  
                  {/* 快捷操作 */}
                  <div className="p-3 rounded-lg border" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--background)' }}>
                    <h4 className="text-sm font-medium mb-2">快捷操作</h4>
                    <div className="space-y-2">
                      <button
                        onClick={() => setInputValue('写下一章')}
                        className="w-full p-2 rounded-lg text-sm text-left hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors flex items-center gap-2"
                        style={{ color: 'var(--primary)' }}
                      >
                        <BookOpen size={14} />
                        继续写作
                      </button>
                      <button
                        onClick={() => setInputValue('审核全部章节')}
                        className="w-full p-2 rounded-lg text-sm text-left hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors flex items-center gap-2"
                        style={{ color: 'var(--primary)' }}
                      >
                        <Check size={14} />
                        审核全部章节
                      </button>
                    </div>
                  </div>
                  
                  {/* 提示 */}
                  <div className="text-center py-2">
                    <p className="text-xs" style={{ color: 'var(--muted-foreground)' }}>
                      💡 左侧目录可查看和阅读完整章节列表
                    </p>
                  </div>
                </div>
              )}
              
              {/* 真相文件面板 */}
              {rightPanelTab === 'truth' && (
                <TruthFilePanel projectId={currentProject?.project_id} />
              )}
              
              {rightPanelTab === 'stats' && (
                <div className="space-y-4">
                  {/* 创作进度 */}
                  <div className="p-4 rounded-lg border" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--background)' }}>
                    <h3 className="text-sm font-medium mb-3 flex items-center gap-2">
                      <TrendingUp size={16} style={{ color: 'var(--primary)' }} />
                      创作进度
                    </h3>
                    <div className="text-center py-4">
                      <motion.div
                        className="text-4xl font-bold"
                        style={{ color: 'var(--primary)' }}
                        initial={{ scale: 0.8 }}
                        animate={{ scale: 1 }}
                      >
                        {totalChaptersWords.toLocaleString()}
                      </motion.div>
                      <div className="text-sm mt-1" style={{ color: 'var(--muted-foreground)' }}>
                        / {currentProject?.target_words?.toLocaleString() || 500000} 字
                      </div>
                      <div className="mt-3 h-2 rounded-full overflow-hidden" style={{ backgroundColor: 'var(--muted)' }}>
                        <motion.div
                          className="h-full rounded-full"
                          style={{ background: 'linear-gradient(90deg, #3b82f6, #8b5cf6)' }}
                          initial={{ width: 0 }}
                          animate={{ width: `${(totalChaptersWords / (currentProject?.target_words || 500000)) * 100}%` }}
                        />
                      </div>
                      <div className="text-xs mt-2" style={{ color: 'var(--muted-foreground)' }}>
                        {((totalChaptersWords / (currentProject?.target_words || 500000)) * 100).toFixed(1)}% 完成
                      </div>
                    </div>
                  </div>
                  
                  {/* 统计数据 */}
                  <div className="grid grid-cols-2 gap-3">
                    <div className="p-3 rounded-lg text-center" style={{ backgroundColor: 'var(--muted)' }}>
                      <BookOpen size={18} className="mx-auto mb-1" style={{ color: 'var(--primary)' }} />
                      <div className="text-xl font-bold">
                        {chaptersList.length > 0 ? new Set(chaptersList.map(c => c.volume)).size : 0}
                      </div>
                      <div className="text-xs" style={{ color: 'var(--muted-foreground)' }}>卷数</div>
                    </div>
                    <div className="p-3 rounded-lg text-center" style={{ backgroundColor: 'var(--muted)' }}>
                      <FileText size={18} className="mx-auto mb-1" style={{ color: 'var(--primary)' }} />
                      <div className="text-xl font-bold">
                        {chaptersList.length}
                      </div>
                      <div className="text-xs" style={{ color: 'var(--muted-foreground)' }}>章节</div>
                    </div>
                    <div className="p-3 rounded-lg text-center" style={{ backgroundColor: 'var(--muted)' }}>
                      <Target size={18} className="mx-auto mb-1" style={{ color: '#10b981' }} />
                      <div className="text-xl font-bold">
                        {chaptersList.length > 0 
                          ? Math.round(totalChaptersWords / chaptersList.length).toLocaleString() 
                          : (currentProject?.chapter_words?.toLocaleString() || '3,000')}
                      </div>
                      <div className="text-xs" style={{ color: 'var(--muted-foreground)' }}>平均字数/章</div>
                    </div>
                    <div className="p-3 rounded-lg text-center" style={{ backgroundColor: 'var(--muted)' }}>
                      <Flame size={18} className="mx-auto mb-1" style={{ color: '#f59e0b' }} />
                      <div className="text-xl font-bold">
                        {currentProject?.created_at 
                          ? Math.max(1, Math.ceil((Date.now() - new Date(currentProject.created_at).getTime()) / (1000 * 60 * 60 * 24)))
                          : 1}
                      </div>
                      <div className="text-xs" style={{ color: 'var(--muted-foreground)' }}>创作天数</div>
                    </div>
                  </div>
                  
                  {/* 工作流进度 */}
                  <div className="p-4 rounded-lg border" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--background)' }}>
                    <h3 className="text-sm font-medium mb-3 flex items-center gap-2">
                      <Check size={16} style={{ color: 'var(--primary)' }} />
                      工作流进度
                    </h3>
                    <div className="space-y-2">
                      {PHASE_ORDER.slice(0, -1).map((phase, index) => {
                        const currentPhaseIndex = PHASE_ORDER.indexOf(currentPhase as WorkflowPhase);
                        const isCompleted = index < currentPhaseIndex;
                        const isCurrent = phase === currentPhase;
                        const phaseInfo = WORKFLOW_PHASES[phase as WorkflowPhase];
                        
                        return (
                          <div 
                            key={phase}
                            className="flex items-center gap-3 p-2 rounded-lg"
                            style={{ 
                              backgroundColor: isCompleted ? 'rgba(16, 185, 129, 0.1)' : isCurrent ? 'var(--muted)' : 'transparent',
                              opacity: isCompleted || isCurrent ? 1 : 0.5
                            }}
                          >
                            <div 
                              className="w-6 h-6 rounded-full flex items-center justify-center text-xs"
                              style={{ 
                                backgroundColor: isCompleted ? '#10b981' : isCurrent ? 'var(--primary)' : 'var(--muted)',
                                color: 'white'
                              }}
                            >
                              {isCompleted ? '✓' : index + 1}
                            </div>
                            <span className="text-sm">{phaseInfo?.leaderIcon} {phaseInfo?.label}</span>
                            {isCurrent && (
                              <span className="ml-auto text-xs px-2 py-0.5 rounded" style={{ backgroundColor: 'var(--primary)', color: 'white' }}>
                                进行中
                              </span>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>
                  
                  {/* @对话解锁状态 */}
                  <div className="p-4 rounded-lg border" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--background)' }}>
                    <h3 className="text-sm font-medium mb-2 flex items-center gap-2">
                      <Sparkles size={16} style={{ color: '#8b5cf6' }} />
                      @对话功能
                    </h3>
                    <p className="text-xs" style={{ color: 'var(--muted-foreground)' }}>
                      {PHASE_ORDER.indexOf(currentPhase as WorkflowPhase) >= 4 
                        ? '✅ 已解锁！可以使用 @团队成员 自由对话' 
                        : `完成「大纲」阶段后解锁（当前：${WORKFLOW_PHASES[currentPhase as WorkflowPhase]?.label}）`
                      }
                    </p>
                  </div>
                </div>
              )}
              
              {rightPanelTab === 'chat' && (
                <div className="space-y-2">
                  {messages.length === 0 ? (
                    <div className="text-center py-8" style={{ color: 'var(--muted-foreground)' }}>
                      <MessageSquare size={32} className="mx-auto mb-2 opacity-50" />
                      <p className="text-sm">暂无对话记录</p>
                    </div>
                  ) : (
                    messages.slice(-10).map((msg) => (
                      <button
                        key={msg.id}
                        onClick={() => {
                          // 点击时跳转到工作台主区域的对话，滚动到该消息
                          const messageEl = document.getElementById(`message-${msg.id}`);
                          if (messageEl) {
                            messageEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
                            messageEl.classList.add('ring-2', 'ring-blue-400');
                            setTimeout(() => {
                              messageEl.classList.remove('ring-2', 'ring-blue-400');
                            }, 2000);
                          }
                        }}
                        className="w-full p-2 rounded text-sm text-left hover:opacity-80 transition-opacity cursor-pointer"
                        style={{ backgroundColor: 'var(--muted)' }}
                        title="点击定位到该对话"
                      >
                        <div className="flex items-center gap-1 mb-1">
                          <span className="font-medium text-xs opacity-70">{msg.fromAgent}</span>
                          <span className="text-xs opacity-40">
                            {msg.timestamp ? new Date(msg.timestamp).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }) : ''}
                          </span>
                        </div>
                        <div className="line-clamp-2 text-xs">{msg.content}</div>
                      </button>
                    ))
                  )}
                </div>
              )}
              
              {/* 审核结果面板 */}
              {rightPanelTab === 'reviews' && (
                <div className="space-y-3">
                  {/* 审核统计 */}
                  <div className="p-3 rounded-lg border" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--background)' }}>
                    <h4 className="text-sm font-medium mb-2 flex items-center gap-2">
                      <Check size={14} style={{ color: 'var(--primary)' }} />
                      审核概览
                    </h4>
                    <div className="grid grid-cols-2 gap-2 text-center">
                      <div className="p-2 rounded" style={{ backgroundColor: 'var(--muted)' }}>
                        <div className="text-xl font-bold" style={{ color: 'var(--primary)' }}>
                          {reviewResultsList.length}
                        </div>
                        <div className="text-xs opacity-60">已审核</div>
                      </div>
                      <div className="p-2 rounded" style={{ backgroundColor: 'var(--muted)' }}>
                        <div className="text-xl font-bold" style={{ color: 'var(--primary)' }}>
                          {reviewResultsList.length > 0 
                            ? Math.round(reviewResultsList.reduce((sum, r) => sum + r.score, 0) / reviewResultsList.length)
                            : '-'
                          }
                        </div>
                        <div className="text-xs opacity-60">平均分</div>
                      </div>
                    </div>
                  </div>
                  
                  {/* 审核结果列表 */}
                  {reviewResultsList.length > 0 ? (
                    <div className="space-y-2">
                      <h4 className="text-xs uppercase tracking-wider opacity-50">审核记录</h4>
                      {reviewResultsList
                        .sort((a, b) => a.volume - b.volume || a.chapter - b.chapter)
                        .map((result, index) => (
                          <div 
                            key={`${result.volume}-${result.chapter}`}
                            className="p-3 rounded-lg border cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800"
                            style={{ borderColor: 'var(--border)', backgroundColor: 'var(--background)' }}
                            onClick={() => {
                              // 显示审核详情
                              addMessage({
                                id: generateMessageId(),
                                fromAgent: '校审',
                                content: `📋 **第${result.volume}卷第${result.chapter}章审核报告**\n\n**评分**：${result.score}分\n\n${result.issues.length > 0 ? `**发现问题**：\n${result.issues.map(i => `- ${i}`).join('\n')}\n\n` : ''}---\n\n${result.reviewContent.slice(0, 500)}${result.reviewContent.length > 500 ? '...' : ''}`,
                                timestamp: new Date(),
                                type: 'task',
                              });
                            }}
                          >
                            <div className="flex items-center justify-between">
                              <div className="flex items-center gap-2">
                                <FileText size={14} className="opacity-50" />
                                <span className="text-sm font-medium">第{result.volume}卷第{result.chapter}章</span>
                              </div>
                              <div className="flex items-center gap-2">
                                <span 
                                  className="text-xs px-2 py-0.5 rounded"
                                  style={{ 
                                    backgroundColor: result.score >= 90 ? 'rgba(34, 197, 94, 0.1)' : result.score >= 70 ? 'rgba(245, 158, 11, 0.1)' : 'rgba(239, 68, 68, 0.1)',
                                    color: result.score >= 90 ? '#22c55e' : result.score >= 70 ? '#f59e0b' : '#ef4444'
                                  }}
                                >
                                  {result.score}分
                                </span>
                              </div>
                            </div>
                            {result.issues.length > 0 && (
                              <div className="mt-1 text-xs opacity-60">
                                {result.issues.slice(0, 2).join(' · ')}
                                {result.issues.length > 2 && ` 等${result.issues.length}个问题`}
                              </div>
                            )}
                          </div>
                        ))
                      }
                      
                      {/* 批量修改按钮 */}
                      <button
                        onClick={() => {
                          if (lastReviewResult) {
                            setInputValue(`按照审核意见修改第${lastReviewResult.volume}卷第${lastReviewResult.chapter}章`);
                          } else {
                            setInputValue('按照审核意见修改');
                          }
                          const input = document.querySelector('input[type="text"]') as HTMLInputElement;
                          if (input) input.focus();
                        }}
                        className="w-full p-3 rounded-lg text-sm text-center hover:opacity-80 transition-opacity"
                        style={{ backgroundColor: 'var(--primary)', color: 'white' }}
                      >
                        按审核意见批量修改
                      </button>
                    </div>
                  ) : (
                    <div className="text-center py-8 opacity-60">
                      <Check size={32} className="mx-auto mb-2 opacity-40" />
                      <p className="text-sm">暂无审核记录</p>
                      <p className="text-xs mt-1">输入「审核全部章节」开始审核</p>
                    </div>
                  )}
                </div>
              )}
              
              {rightPanelTab === 'tools' && (
                <div className="space-y-3">
                  {[
                    { 
                      icon: <Brain size={18} />, 
                      name: '记忆检索', 
                      desc: '检索项目知识库',
                      action: () => {
                        setInputValue('@流光 请帮我检索项目中关于');
                        const input = document.querySelector('input[type="text"]') as HTMLInputElement;
                        if (input) input.focus();
                      }
                    },
                    { 
                      icon: <Sparkles size={18} />, 
                      name: '智能续写', 
                      desc: 'AI自动续写内容',
                      action: () => {
                        setInputValue('@笔墨 请帮我续写');
                        const input = document.querySelector('input[type="text"]') as HTMLInputElement;
                        if (input) input.focus();
                      }
                    },
                    { 
                      icon: <Wrench size={18} />, 
                      name: '伏笔追踪', 
                      desc: '管理伏笔状态',
                      action: () => {
                        setInputValue('@情策 请列出当前所有的伏笔');
                        const input = document.querySelector('input[type="text"]') as HTMLInputElement;
                        if (input) input.focus();
                      }
                    },
                    { 
                      icon: <Target size={18} />, 
                      name: '章节审计', 
                      desc: 'AI痕迹与连贯性检测',
                      action: () => {
                        setInputValue('@校审 请审计当前章节');
                        const input = document.querySelector('input[type="text"]') as HTMLInputElement;
                        if (input) input.focus();
                      }
                    },

                  ].map((tool, i) => (
                    <button
                      key={i}
                      onClick={tool.action}
                      className="w-full flex items-center gap-3 p-3 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 text-left transition-colors"
                      style={{ backgroundColor: 'var(--muted)' }}
                    >
                      <div style={{ color: 'var(--muted-foreground)' }}>{tool.icon}</div>
                      <div>
                        <div className="font-medium text-sm" style={{ color: 'var(--foreground)' }}>{tool.name}</div>
                        <div className="text-xs" style={{ color: 'var(--muted-foreground)' }}>{tool.desc}</div>
                      </div>
                    </button>
                  ))}
                  
                  {/* 审计快捷入口 */}
                  <div className="mt-4 p-3 rounded-lg border" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--muted)' }}>
                    <h4 className="text-sm font-medium mb-2 flex items-center gap-2">
                      <Target size={14} style={{ color: 'var(--primary)' }} />
                      快速审计
                    </h4>
                    <p className="text-xs mb-2" style={{ color: 'var(--muted-foreground)' }}>
                      检测AI痕迹与连续性问题
                    </p>
                    <button
                      onClick={async () => {
                        if (!currentProject?.project_id) return;
                        try {
                          const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/projects/${currentProject.project_id}/audit/history`);
                          const data = await response.json();
                          if (data.reports && data.reports.length > 0) {
                            const latest = data.reports[data.reports.length - 1];
                            addMessage({
                              id: generateMessageId(),
                              fromAgent: '校审',
                              content: `📊 最新审计报告\n\n章节：第${latest.volume}卷 第${latest.chapter}章\n评分：${latest.total_score}分\n通过：${latest.summary?.pass || 0}项 | 警告：${latest.summary?.warning || 0}项\n\n输入「审计最新章节」查看详细报告`,
                              timestamp: new Date(),
                              type: 'notification',
                            });
                          } else {
                            addMessage({
                              id: generateMessageId(),
                              fromAgent: '校审',
                              content: `📋 暂无审计记录\n\n输入「审计第X章」开始审计`,
                              timestamp: new Date(),
                              type: 'notification',
                            });
                          }
                        } catch (e) {
                          console.error('Failed to fetch audit history:', e);
                        }
                      }}
                      className="w-full py-2 rounded text-sm"
                      style={{ backgroundColor: 'var(--primary)', color: 'white' }}
                    >
                      查看审计历史
                    </button>
                  </div>
                </div>
              )}
            </div>

            <ProgressBar />
          </aside>
        </div>
        )}
      </div>
      
      {/* 模型设置弹窗 */}
      <ModelSettings 
        isOpen={showModelSettings} 
        onClose={() => setShowModelSettings(false)} 
      />
      
      {/* 资源面板弹窗 */}
      <AnimatePresence>
        {resourcePanel.type && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center p-4"
            onClick={() => setResourcePanel({ type: null, data: null, loading: false })}
          >
            <div className="absolute inset-0 bg-black/50" />
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              className="relative w-full max-w-2xl max-h-[80vh] rounded-xl shadow-2xl overflow-hidden"
              style={{ backgroundColor: 'var(--card)', border: '1px solid var(--border)' }}
              onClick={(e) => e.stopPropagation()}
            >
              {/* 头部 */}
              <div className="flex items-center justify-between p-4 border-b" style={{ borderColor: 'var(--border)' }}>
                <h2 className="text-lg font-semibold flex items-center gap-2">
                  {resourcePanel.type === 'characters' && <><User size={20} /> 角色档案</>}
                  {resourcePanel.type === 'worldview' && <><Globe size={20} /> 世界观设定</>}
                  {resourcePanel.type === 'outline' && <><BookOpen size={20} /> 章节规划</>}
                </h2>
                <button 
                  onClick={() => setResourcePanel({ type: null, data: null, loading: false })}
                  className="p-1 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800"
                >
                  <X size={20} />
                </button>
              </div>
              
              {/* 内容 */}
              <div className="p-4 max-h-[60vh] overflow-y-auto">
                {resourcePanel.loading ? (
                  <div className="flex items-center justify-center py-12">
                    <Loader2 size={24} className="animate-spin" />
                    <span className="ml-2">加载中...</span>
                  </div>
                ) : resourcePanel.type === 'characters' ? (
                  resourcePanel.data?.characters?.length > 0 ? (
                    <div className="space-y-4">
                      {resourcePanel.data.characters.map((char: any, index: number) => (
                        <div 
                          key={index}
                          className="p-4 rounded-lg border"
                          style={{ borderColor: 'var(--border)', backgroundColor: 'var(--background)' }}
                        >
                          <div className="flex items-center gap-2 mb-2">
                            <span className="text-lg">👤</span>
                            <span className="font-semibold">{char.name}</span>
                            <span 
                              className="px-2 py-0.5 rounded text-xs"
                              style={{ backgroundColor: 'var(--muted)' }}
                            >
                              {char.type_label}
                            </span>
                            <span className="text-xs opacity-60 ml-auto">{char.word_count}字</span>
                          </div>
                          <div 
                            className="text-sm whitespace-pre-wrap"
                            style={{ color: 'var(--muted-foreground)' }}
                          >
                            {char.content}
                          </div>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="text-center py-12">
                      <User size={48} className="mx-auto mb-4 opacity-30" />
                      <p>暂无角色档案</p>
                      <p className="text-sm opacity-60 mt-2">说「帮我设计主角」来创建角色</p>
                    </div>
                  )
                ) : resourcePanel.type === 'worldview' ? (
                  resourcePanel.data?.has_worldview ? (
                    <div 
                      className="text-sm whitespace-pre-wrap"
                      style={{ color: 'var(--foreground)' }}
                    >
                      {resourcePanel.data.content}
                    </div>
                  ) : (
                    <div className="text-center py-12">
                      <Globe size={48} className="mx-auto mb-4 opacity-30" />
                      <p>暂无世界观设定</p>
                      <p className="text-sm opacity-60 mt-2">说「帮我构建世界观」来创建设定</p>
                    </div>
                  )
                ) : resourcePanel.type === 'outline' ? (
                  resourcePanel.data?.outlines?.length > 0 ? (
                    <div className="space-y-3">
                      {resourcePanel.data.outlines.map((outline: any, index: number) => (
                        <div 
                          key={index}
                          className="p-3 rounded-lg border"
                          style={{ borderColor: 'var(--border)', backgroundColor: 'var(--background)' }}
                        >
                          <div className="flex items-center gap-2 mb-1">
                            <BookOpen size={14} style={{ color: 'var(--primary)' }} />
                            <span className="font-medium text-sm">第{outline.volume}卷 第{outline.chapter}章</span>
                            <span className="text-xs opacity-60 ml-auto">{outline.word_count || 0}字</span>
                          </div>
                          <div className="font-medium mb-2">{outline.title}</div>
                          <div 
                            className="text-sm whitespace-pre-wrap max-h-32 overflow-y-auto"
                            style={{ color: 'var(--muted-foreground)' }}
                          >
                            {outline.summary?.substring(0, 300)}{outline.summary && outline.summary.length > 300 ? '...' : ''}
                          </div>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="text-center py-12">
                      <BookOpen size={48} className="mx-auto mb-4 opacity-30" />
                      <p>暂无章节规划</p>
                      <p className="text-sm opacity-60 mt-2">说「规划大纲」开始创建章节规划</p>
                    </div>
                  )
                ) : null}
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
      
      {/* 章节阅读弹窗 */}
      <AnimatePresence>
        {readingChapter && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center p-4"
            onClick={() => setReadingChapter(null)}
          >
            <div className="absolute inset-0 bg-black/50" />
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              className="relative w-full max-w-4xl max-h-[85vh] rounded-xl shadow-2xl overflow-hidden"
              style={{ backgroundColor: 'var(--card)', border: '1px solid var(--border)' }}
              onClick={(e) => e.stopPropagation()}
            >
              {/* 头部 */}
              <div className="flex items-center justify-between p-4 border-b sticky top-0 z-10" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
                <div className="flex items-center gap-3">
                  <span className="text-lg" style={{ color: 'var(--primary)' }}>卷{readingChapter.volume}</span>
                  <ChevronRight size={16} style={{ color: 'var(--muted-foreground)' }} />
                  <h2 className="text-lg font-semibold">
                    第{readingChapter.chapter}章：{readingChapter.title}
                  </h2>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-sm px-2 py-1 rounded" style={{ backgroundColor: 'var(--muted)', color: 'var(--muted-foreground)' }}>
                    {readingChapter.wordCount.toLocaleString()} 字
                  </span>
                  <button 
                    onClick={() => setReadingChapter(null)}
                    className="p-1 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800"
                  >
                    <X size={20} />
                  </button>
                </div>
              </div>
              
              {/* 内容 */}
              <div className="p-6 max-h-[calc(85vh-80px)] overflow-y-auto">
                {chapterLoading ? (
                  <div className="flex items-center justify-center py-12">
                    <Loader2 size={24} className="animate-spin" />
                    <span className="ml-2">加载中...</span>
                  </div>
                ) : (
                  <div 
                    className="prose prose-sm max-w-none whitespace-pre-wrap leading-relaxed"
                    style={{ color: 'var(--foreground)', fontSize: '15px', lineHeight: '1.8' }}
                  >
                    {readingChapter.content}
                  </div>
                )}
              </div>
              
              {/* 底部操作栏 */}
              <div className="flex items-center justify-between p-4 border-t sticky bottom-0" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
                <button
                  onClick={async () => {
                    const currentIndex = chaptersList.findIndex(
                      c => c.volume === readingChapter.volume && c.chapter === readingChapter.chapter
                    );
                    if (currentIndex > 0) {
                      const prevChapter = chaptersList[currentIndex - 1];
                      await loadChapterContent(prevChapter.volume, prevChapter.chapter, prevChapter.title);
                    }
                  }}
                  disabled={chaptersList.findIndex(
                    c => c.volume === readingChapter.volume && c.chapter === readingChapter.chapter
                  ) === 0}
                  className="px-4 py-2 rounded-lg border disabled:opacity-50 disabled:cursor-not-allowed hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
                  style={{ borderColor: 'var(--border)' }}
                >
                  ← 上一章
                </button>
                <div className="text-sm" style={{ color: 'var(--muted-foreground)' }}>
                  {chaptersList.findIndex(c => c.volume === readingChapter.volume && c.chapter === readingChapter.chapter) + 1} / {chaptersList.length}
                </div>
                <button
                  onClick={async () => {
                    const currentIndex = chaptersList.findIndex(
                      c => c.volume === readingChapter.volume && c.chapter === readingChapter.chapter
                    );
                    if (currentIndex < chaptersList.length - 1) {
                      const nextChapter = chaptersList[currentIndex + 1];
                      await loadChapterContent(nextChapter.volume, nextChapter.chapter, nextChapter.title);
                    }
                  }}
                  disabled={chaptersList.findIndex(
                    c => c.volume === readingChapter.volume && c.chapter === readingChapter.chapter
                  ) === chaptersList.length - 1}
                  className="px-4 py-2 rounded-lg border disabled:opacity-50 disabled:cursor-not-allowed hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
                  style={{ borderColor: 'var(--border)' }}
                >
                  下一章 →
                </button>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
      
      {/* 修订预览弹窗 */}
      <AnimatePresence>
        {revisionPreview && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center p-4"
          >
            <div className="absolute inset-0 bg-black/50" onClick={revisionPreview.loading ? undefined : handleCancelRevision} />
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              className="relative w-full max-w-6xl max-h-[90vh] rounded-xl shadow-2xl overflow-hidden flex flex-col"
              style={{ backgroundColor: 'var(--card)', border: '1px solid var(--border)' }}
              onClick={(e) => e.stopPropagation()}
            >
              {revisionPreview.loading ? (
                /* 加载中状态 */
                <div className="p-12 text-center">
                  <Loader2 size={48} className="animate-spin mx-auto mb-4" style={{ color: 'var(--primary)' }} />
                  <h2 className="text-xl font-semibold mb-2">正在修订章节...</h2>
                  <p className="text-sm" style={{ color: 'var(--muted-foreground)' }}>
                    笔墨正在根据审核意见修改第{revisionPreview.volume}卷第{revisionPreview.chapter}章
                  </p>
                </div>
              ) : (
                <>
                  {/* 头部 */}
                  <div className="flex items-center justify-between p-4 border-b shrink-0" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
                    <div className="flex items-center gap-3">
                      <span className="text-xl">📝</span>
                      <div>
                        <h2 className="text-lg font-semibold">章节修订预览</h2>
                        <p className="text-sm" style={{ color: 'var(--muted-foreground)' }}>
                          第{revisionPreview.volume}卷 第{revisionPreview.chapter}章
                        </p>
                      </div>
                    </div>
                    <button 
                      onClick={handleCancelRevision}
                      className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
                    >
                      <X size={20} />
                    </button>
                  </div>
                  
                  {/* 统计信息 */}
                  <div className="flex items-center justify-center gap-8 p-3 border-b shrink-0" style={{ borderColor: 'var(--border)' }}>
                    <div className="text-center">
                      <div className="text-xl font-bold" style={{ color: 'var(--primary)' }}>
                        {revisionPreview.originalWordCount.toLocaleString()}
                      </div>
                      <div className="text-xs" style={{ color: 'var(--muted-foreground)' }}>原字数</div>
                    </div>
                    <ArrowRight size={18} style={{ color: 'var(--muted-foreground)' }} />
                    <div className="text-center">
                      <div className="text-xl font-bold" style={{ color: '#10b981' }}>
                        {revisionPreview.revisedWordCount.toLocaleString()}
                      </div>
                      <div className="text-xs" style={{ color: 'var(--muted-foreground)' }}>新字数</div>
                    </div>
                    <div className="text-center ml-4">
                      <div className="text-xl font-bold" style={{ color: revisionPreview.reviewScore >= 75 ? '#10b981' : '#f59e0b' }}>
                        {revisionPreview.reviewScore}
                      </div>
                      <div className="text-xs" style={{ color: 'var(--muted-foreground)' }}>自审评分</div>
                    </div>
                    <div className="text-center ml-4">
                      <div className="text-sm font-medium" style={{ color: 'var(--muted-foreground)' }}>
                        差异对比已开启
                      </div>
                    </div>
                  </div>
                  
                  {/* 图例说明 */}
                  <div className="flex items-center justify-center gap-6 px-4 py-2 border-b shrink-0" style={{ borderColor: 'var(--border)' }}>
                    <div className="flex items-center gap-1.5 text-xs">
                      <div className="w-3 h-3 rounded" style={{ backgroundColor: 'rgba(239, 68, 68, 0.3)' }}></div>
                      <span>删除</span>
                    </div>
                    <div className="flex items-center gap-1.5 text-xs">
                      <div className="w-3 h-3 rounded" style={{ backgroundColor: 'rgba(16, 185, 129, 0.3)' }}></div>
                      <span>新增</span>
                    </div>
                    <div className="flex items-center gap-1.5 text-xs">
                      <div className="w-3 h-3 rounded" style={{ backgroundColor: 'rgba(245, 158, 11, 0.3)' }}></div>
                      <span>修改</span>
                    </div>
                  </div>
                  
                  {/* 内容对比 - 差异高亮 */}
                  <div className="grid grid-cols-2 gap-0 flex-1 min-h-0 overflow-hidden">
                    {/* 原文 */}
                    <div className="border-r overflow-hidden flex flex-col" style={{ borderColor: 'var(--border)' }}>
                      <div className="p-2 border-b font-medium text-sm flex items-center gap-2 shrink-0" style={{ borderColor: 'var(--border)', backgroundColor: 'rgba(239, 68, 68, 0.1)' }}>
                        <FileText size={14} />
                        <span>原文</span>
                        <span className="text-xs opacity-60">({revisionPreview.originalContent.length}字)</span>
                      </div>
                      <div 
                        className="flex-1 overflow-y-auto p-2 text-sm leading-relaxed"
                        style={{ color: 'var(--foreground)' }}
                        onScroll={(e) => {
                          const target = e.target as HTMLDivElement;
                          const revisedPanel = target.closest('.grid')?.querySelector('.revised-panel');
                          if (revisedPanel) {
                            const scrollRatio = target.scrollTop / (target.scrollHeight - target.clientHeight);
                            (revisedPanel as HTMLDivElement).scrollTop = scrollRatio * ((revisedPanel as HTMLDivElement).scrollHeight - (revisedPanel as HTMLDivElement).clientHeight);
                          }
                        }}
                      >
                        {(() => {
                          const diff = computeDiff(revisionPreview.originalContent, revisionPreview.revisedContent);
                          return diff.map((item, idx) => {
                            if (item.type === 'same') {
                              return <div key={idx} className="px-1">{item.originalLine || ''}</div>;
                            } else if (item.type === 'deleted') {
                              return (
                                <div 
                                  key={idx} 
                                  className="px-1"
                                  style={{ 
                                    backgroundColor: 'rgba(239, 68, 68, 0.3)',
                                    textDecoration: 'line-through',
                                    color: 'rgba(239, 68, 68, 0.9)'
                                  }}
                                >
                                  {item.originalLine}
                                </div>
                              );
                            } else if (item.type === 'modified') {
                              return (
                                <div 
                                  key={idx} 
                                  className="px-1"
                                  style={{ 
                                    backgroundColor: 'rgba(245, 158, 11, 0.3)',
                                    textDecoration: 'line-through',
                                    color: 'rgba(180, 83, 9, 0.9)'
                                  }}
                                >
                                  {item.originalLine}
                                </div>
                              );
                            }
                            return null;
                          });
                        })()}
                      </div>
                    </div>
                    
                    {/* 修订后 */}
                    <div className="overflow-hidden flex flex-col">
                      <div className="p-2 border-b font-medium text-sm flex items-center gap-2 shrink-0" style={{ borderColor: 'var(--border)', backgroundColor: 'rgba(16, 185, 129, 0.1)' }}>
                        <Check size={14} style={{ color: '#10b981' }} />
                        <span>修订后</span>
                        <span className="text-xs opacity-60">({revisionPreview.revisedContent.length}字)</span>
                      </div>
                      <div 
                        className="flex-1 overflow-y-auto p-2 text-sm leading-relaxed revised-panel"
                        style={{ color: 'var(--foreground)' }}
                      >
                        {(() => {
                          const diff = computeDiff(revisionPreview.originalContent, revisionPreview.revisedContent);
                          return diff.map((item, idx) => {
                            if (item.type === 'same') {
                              return <div key={idx} className="px-1">{item.revisedLine || ''}</div>;
                            } else if (item.type === 'added') {
                              return (
                                <div 
                                  key={idx} 
                                  className="px-1"
                                  style={{ 
                                    backgroundColor: 'rgba(16, 185, 129, 0.3)',
                                    color: 'rgba(5, 150, 105, 1)'
                                  }}
                                >
                                  {item.revisedLine}
                                </div>
                              );
                            } else if (item.type === 'modified') {
                              return (
                                <div 
                                  key={idx} 
                                  className="px-1"
                                  style={{ 
                                    backgroundColor: 'rgba(16, 185, 129, 0.3)',
                                    color: 'rgba(5, 150, 105, 1)'
                                  }}
                                >
                                  {item.revisedLine}
                                </div>
                              );
                            }
                            return null;
                          });
                        })()}
                      </div>
                    </div>
                  </div>
                  
                  {/* 底部操作栏 */}
                  <div className="flex items-center justify-center gap-4 p-4 border-t shrink-0" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
                    <button
                      onClick={handleCancelRevision}
                      className="px-6 py-2.5 rounded-lg border hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
                  style={{ borderColor: 'var(--border)' }}
                >
                  取消
                </button>
                <button
                  onClick={handleConfirmRevision}
                  className="px-6 py-2.5 rounded-lg text-white font-medium flex items-center gap-2 transition-colors"
                  style={{ backgroundColor: '#10b981' }}
                >
                  <Check size={18} />
                  确认保存修订
                </button>
              </div>
                </>
              )}
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
      
      {/* 章节重命名弹窗 */}
      <AnimatePresence>
        {renameChapter && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center p-4"
          >
            <div className="absolute inset-0 bg-black/50" onClick={() => setRenameChapter(null)} />
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              className="relative w-full max-w-md rounded-xl shadow-2xl overflow-hidden"
              style={{ backgroundColor: 'var(--card)', border: '1px solid var(--border)' }}
              onClick={(e) => e.stopPropagation()}
            >
              <div className="p-6">
                <h3 className="text-lg font-semibold mb-2">重命名章节标题</h3>
                <p className="text-sm opacity-70 mb-4">
                  第{renameChapter.volume}卷 第{renameChapter.chapter}章
                </p>
                <input
                  type="text"
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && newTitle.trim()) {
                      handleRenameTitle(renameChapter.volume, renameChapter.chapter, newTitle.trim());
                    }
                  }}
                  placeholder="输入新标题"
                  className="w-full px-3 py-2 border rounded-lg mb-4 focus:outline-none focus:ring-2 focus:ring-blue-500"
                  style={{ 
                    backgroundColor: 'var(--background)', 
                    borderColor: 'var(--border)',
                    color: 'var(--foreground)'
                  }}
                  autoFocus
                />
                <div className="flex justify-end gap-2">
                  <button
                    onClick={() => setRenameChapter(null)}
                    className="px-4 py-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
                  >
                    取消
                  </button>
                  <button
                    onClick={() => {
                      if (newTitle.trim()) {
                        handleRenameTitle(renameChapter.volume, renameChapter.chapter, newTitle.trim());
                      }
                    }}
                    className="px-4 py-2 bg-blue-500 text-white rounded-lg hover:bg-blue-600 transition-colors"
                  >
                    确认
                  </button>
                </div>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
      
      {/* 新手引导 */}
      <AnimatePresence>
        {showGuide && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/50"
          >
            <motion.div
              initial={{ scale: 0.95, y: 20 }}
              animate={{ scale: 1, y: 0 }}
              exit={{ scale: 0.95, y: 20 }}
              className="w-full max-w-md mx-4 rounded-xl shadow-2xl overflow-hidden"
              style={{ backgroundColor: 'var(--card)', border: '1px solid var(--border)' }}
            >
              {guideStep === 0 && (
                <div className="p-6 relative">
                  <button
                    onClick={() => {
                      localStorage.setItem('opennovel-guide-seen', 'true');
                      setShowGuide(false);
                    }}
                    className="absolute top-4 right-4 w-8 h-8 flex items-center justify-center rounded-full hover:bg-gray-200 dark:hover:bg-gray-700 transition-colors"
                    title="关闭"
                  >
                    ✕
                  </button>
                  <div className="text-center mb-6">
                    <div className="text-5xl mb-4">📚</div>
                    <h2 className="text-xl font-bold mb-2">欢迎来到 OpenNovel</h2>
                    <p className="text-sm opacity-70">AI小说家 - 让创作变得简单</p>
                  </div>
                  
                  <div className="space-y-4 mb-6">
                    <div className="flex items-start gap-3 p-3 rounded-lg" style={{ backgroundColor: 'var(--muted)' }}>
                      <span className="text-2xl">🤖</span>
                      <div>
                        <h3 className="font-medium">7人AI创作团队</h3>
                        <p className="text-sm opacity-70">世建、情策、人设、笔墨、校审、科渊、史料</p>
                      </div>
                    </div>
                    <div className="flex items-start gap-3 p-3 rounded-lg" style={{ backgroundColor: 'var(--muted)' }}>
                      <span className="text-2xl">📝</span>
                      <div>
                        <h3 className="font-medium">引导式工作流</h3>
                        <p className="text-sm opacity-70">构思 → 书名 → 世界观 → 角色 → 大纲 → 写作 → 审核</p>
                      </div>
                    </div>
                    <div className="flex items-start gap-3 p-3 rounded-lg" style={{ backgroundColor: 'var(--muted)' }}>
                      <span className="text-2xl">💬</span>
                      <div>
                        <h3 className="font-medium">@团队成员 对话</h3>
                        <p className="text-sm opacity-70">完成工作流后解锁自由对话</p>
                      </div>
                    </div>
                  </div>
                  
                  <div className="flex gap-3">
                    <button
                      onClick={() => {
                        localStorage.setItem('opennovel-guide-seen', 'true');
                        setShowGuide(false);
                      }}
                      className="flex-1 py-2 rounded-lg border hover:bg-gray-100 dark:hover:bg-gray-800"
                      style={{ borderColor: 'var(--border)' }}
                    >
                      跳过
                    </button>
                    <button
                      onClick={() => setGuideStep(1)}
                      className="flex-1 py-2 rounded-lg text-white font-medium"
                      style={{ backgroundColor: 'var(--primary)' }}
                    >
                      下一步
                    </button>
                  </div>
                </div>
              )}
              
              {guideStep === 1 && (
                <div className="p-6 relative">
                  <button
                    onClick={() => {
                      localStorage.setItem('opennovel-guide-seen', 'true');
                      setShowGuide(false);
                    }}
                    className="absolute top-4 right-4 w-8 h-8 flex items-center justify-center rounded-full hover:bg-gray-200 dark:hover:bg-gray-700 transition-colors"
                    title="关闭"
                  >
                    ✕
                  </button>
                  <div className="text-center mb-6">
                    <div className="text-5xl mb-4">✍️</div>
                    <h2 className="text-xl font-bold mb-2">如何开始创作？</h2>
                    <p className="text-sm opacity-70">简单三步，开始你的小说创作之旅</p>
                  </div>
                  
                  <div className="space-y-4 mb-6">
                    <div className="flex items-center gap-4">
                      <div className="w-10 h-10 rounded-full bg-blue-500 text-white flex items-center justify-center font-bold">1</div>
                      <div>
                        <h3 className="font-medium">描述你的创意</h3>
                        <p className="text-sm opacity-70">在输入框输入你的故事构思</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-4">
                      <div className="w-10 h-10 rounded-full bg-blue-500 text-white flex items-center justify-center font-bold">2</div>
                      <div>
                        <h3 className="font-medium">确认AI生成的内容</h3>
                        <p className="text-sm opacity-70">书名、世界观、角色、大纲等</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-4">
                      <div className="w-10 h-10 rounded-full bg-blue-500 text-white flex items-center justify-center font-bold">3</div>
                      <div>
                        <h3 className="font-medium">开始写作</h3>
                        <p className="text-sm opacity-70">AI团队帮你撰写每一章内容</p>
                      </div>
                    </div>
                  </div>
                  
                  <div className="p-4 rounded-lg mb-6" style={{ backgroundColor: 'var(--muted)' }}>
                    <p className="text-sm">
                      💡 <strong>提示：</strong>完成全部阶段后，可以使用 <code className="px-1 py-0.5 rounded bg-gray-200 dark:bg-gray-700">@团队成员</code> 自由对话
                    </p>
                  </div>
                  
                  <div className="flex gap-3">
                    <button
                      onClick={() => setGuideStep(0)}
                      className="flex-1 py-3 rounded-lg border hover:bg-gray-100 dark:hover:bg-gray-800 font-medium"
                      style={{ borderColor: 'var(--border)' }}
                    >
                      返回
                    </button>
                    <button
                      onClick={() => {
                        localStorage.setItem('opennovel-guide-seen', 'true');
                        setShowGuide(false);
                      }}
                      className="flex-1 py-3 rounded-lg text-white font-medium"
                      style={{ backgroundColor: 'var(--primary)' }}
                    >
                      开始创作
                    </button>
                  </div>
                </div>
              )}
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
      
      {/* 阶段引导弹窗 - 工作流未完成时显示 */}
      <AnimatePresence>
        {showPhaseGuide && !isWorkflowCompleted && currentProject && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/50"
          >
            <motion.div
              initial={{ scale: 0.95, y: 20 }}
              animate={{ scale: 1, y: 0 }}
              exit={{ scale: 0.95, y: 20 }}
              className="w-full max-w-md mx-4 rounded-xl shadow-2xl overflow-hidden"
              style={{ backgroundColor: 'var(--card)', border: '1px solid var(--border)' }}
            >
              <div className="p-6 relative">
                <button
                  onClick={() => setShowPhaseGuide(false)}
                  className="absolute top-4 right-4 w-8 h-8 flex items-center justify-center rounded-full hover:bg-gray-200 dark:hover:bg-gray-700 transition-colors"
                  title="关闭"
                >
                  ✕
                </button>
                
                <div className="text-center mb-6">
                  <div className="text-5xl mb-4">{WORKFLOW_PHASES[currentPhase]?.leaderIcon || '📝'}</div>
                  <h2 className="text-xl font-bold mb-2">当前阶段：{WORKFLOW_PHASES[currentPhase]?.label || currentPhase}</h2>
                  <p className="text-sm opacity-70">{WORKFLOW_PHASES[currentPhase]?.description || ''}</p>
                </div>
                
                {/* 阶段进度指示器 */}
                <div className="flex items-center justify-center gap-2 mb-6 flex-wrap">
                  {PHASE_ORDER.map((phase, idx) => (
                    <div key={phase} className="flex items-center">
                      <div 
                        className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-medium ${
                          phase === currentPhase 
                            ? 'bg-blue-500 text-white' 
                            : PHASE_ORDER.indexOf(phase) < PHASE_ORDER.indexOf(currentPhase)
                              ? 'bg-green-500 text-white'
                              : 'bg-gray-200 dark:bg-gray-700 text-gray-500'
                        }`}
                      >
                        {idx + 1}
                      </div>
                      {idx < PHASE_ORDER.length - 1 && (
                        <div className={`w-4 h-0.5 ${
                          PHASE_ORDER.indexOf(phase) < PHASE_ORDER.indexOf(currentPhase)
                            ? 'bg-green-500'
                            : 'bg-gray-200 dark:bg-gray-700'
                        }`} />
                      )}
                    </div>
                  ))}
                </div>
                
                {/* 当前阶段信息 */}
                <div className="p-4 rounded-lg mb-6" style={{ backgroundColor: 'var(--muted)' }}>
                  <div className="flex items-center gap-3 mb-3">
                    <span className="text-2xl">👤</span>
                    <div>
                      <h3 className="font-medium">主导：{WORKFLOW_PHASES[currentPhase]?.leader || 'AI团队'}</h3>
                    </div>
                  </div>
                  <p className="text-sm opacity-80">
                    <strong>下一步：</strong>{WORKFLOW_PHASES[currentPhase]?.userAction || '继续操作'}
                  </p>
                </div>
                
                {/* 提示 */}
                <div className="p-4 rounded-lg mb-6 border-l-4" style={{ borderColor: 'var(--primary)', backgroundColor: 'var(--muted)' }}>
                  <p className="text-sm">
                    💡 在下方输入框描述您的想法，或直接按提示操作
                  </p>
                </div>
                
                <button
                  onClick={() => setShowPhaseGuide(false)}
                  className="w-full py-3 rounded-lg text-white font-medium"
                  style={{ backgroundColor: 'var(--primary)' }}
                >
                  继续
                </button>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

// 真相文件面板组件
function TruthFilePanel({ projectId }: { projectId?: string }) {
  const [truthData, setTruthData] = useState<{
    world_state: any;
    summaries: any[];
    resources: any;
    interactions: any;
    emotional_arcs: any;
    snapshots: any[];
  } | null>(null);
  const [loading, setLoading] = useState(false);
  const [regenerating, setRegenerating] = useState(false);
  const [activeTab, setActiveTab] = useState<'state' | 'summaries' | 'hooks' | 'matrix'>('state');

  useEffect(() => {
    if (projectId) {
      loadTruthData();
    }
  }, [projectId]);

  const loadTruthData = async () => {
    if (!projectId) return;
    setLoading(true);
    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
      const response = await fetch(`${apiUrl}/projects/${projectId}/truth/status`);
      if (response.ok) {
        const data = await response.json();
        setTruthData(data);
      }
    } catch (error) {
      console.error('加载真相文件失败:', error);
    } finally {
      setLoading(false);
    }
  };

  const regenerateTruthData = async () => {
    if (!projectId) return;
    setRegenerating(true);
    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
      const response = await fetch(`${apiUrl}/projects/${projectId}/truth/regenerate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ start_volume: 1, start_chapter: 1, max_chapters: 0 }),
      });
      if (response.ok) {
        const result = await response.json();
        console.log('刷新真相数据结果:', result);
        // 重新加载数据
        await loadTruthData();
      }
    } catch (error) {
      console.error('刷新真相数据失败:', error);
    } finally {
      setRegenerating(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-8">
        <Loader2 className="w-6 h-6 animate-spin" style={{ color: 'var(--primary)' }} />
      </div>
    );
  }

  if (!truthData) {
    return (
      <div className="text-center py-8" style={{ color: 'var(--muted-foreground)' }}>
        <Brain size={32} className="mx-auto mb-2 opacity-50" />
        <p className="text-sm">暂无真相文件数据</p>
        <p className="text-xs mt-1">开始创作后将自动生成</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* 操作按钮 */}
      <div className="flex justify-between items-center">
        {/* 子标签 */}
        <div className="flex gap-2 text-xs">
        {[
          { id: 'state', label: '世界状态' },
          { id: 'summaries', label: '章节摘要' },
          { id: 'hooks', label: '伏笔追踪' },
          { id: 'matrix', label: '角色矩阵' },
        ].map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id as any)}
            className="px-2 py-1 rounded transition-colors"
            style={{
              backgroundColor: activeTab === tab.id ? 'var(--primary)' : 'var(--muted)',
              color: activeTab === tab.id ? 'white' : 'var(--foreground)',
            }}
          >
            {tab.label}
          </button>
        ))}
        </div>
        {/* 刷新按钮 */}
        <button
          onClick={regenerateTruthData}
          disabled={regenerating}
          className="flex items-center gap-1 px-2 py-1 text-xs rounded transition-colors disabled:opacity-50"
          style={{
            backgroundColor: 'var(--primary)',
            color: 'white',
          }}
          title="重新生成所有章节的真相数据"
        >
          {regenerating ? (
            <>
              <Loader2 size={12} className="animate-spin" />
              <span>处理中...</span>
            </>
          ) : (
            <>
              <RefreshCw size={12} />
              <span>刷新数据</span>
            </>
          )}
        </button>
      </div>

      {/* 世界状态 */}
      {activeTab === 'state' && (
        <div className="space-y-3">
          <div className="p-3 rounded-lg" style={{ backgroundColor: 'var(--muted)' }}>
            <h4 className="text-sm font-medium mb-2 flex items-center gap-2">
              <Globe size={14} style={{ color: 'var(--primary)' }} />
              当前世界
            </h4>
            <div className="text-xs space-y-1" style={{ color: 'var(--muted-foreground)' }}>
              <p>时间：{truthData.world_state?.world_time || '未设定'}</p>
              <p>地点：{truthData.world_state?.world_location || '未设定'}</p>
              <p>当前章节：第{truthData.world_state?.current_chapter || 0}章</p>
            </div>
          </div>

          {/* 角色状态 */}
          <div className="p-3 rounded-lg" style={{ backgroundColor: 'var(--muted)' }}>
            <h4 className="text-sm font-medium mb-2 flex items-center gap-2">
              <User size={14} style={{ color: 'var(--primary)' }} />
              角色状态
            </h4>
            <div className="space-y-2">
              {Object.entries(truthData.world_state?.characters || {}).slice(0, 5).map(([name, state]: [string, any]) => (
                <div key={name} className="text-xs p-2 rounded" style={{ backgroundColor: 'var(--background)' }}>
                  <div className="font-medium">{name}</div>
                  <div style={{ color: 'var(--muted-foreground)' }}>
                    {state.location && `📍 ${state.location}`}
                    {state.status && ` · ${state.status}`}
                  </div>
                </div>
              ))}
              {Object.keys(truthData.world_state?.characters || {}).length === 0 && (
                <p className="text-xs" style={{ color: 'var(--muted-foreground)' }}>暂无角色状态</p>
              )}
            </div>
          </div>
        </div>
      )}

      {/* 章节摘要 */}
      {activeTab === 'summaries' && (
        <div className="space-y-3">
          <div className="flex items-center justify-between text-xs">
            <span style={{ color: 'var(--muted-foreground)' }}>
              共 {((truthData.summaries as any)?.total) || 0} 章摘要
            </span>
          </div>
          <div className="space-y-2 max-h-96 overflow-y-auto">
            {(((truthData.summaries as any)?.latest) ? [(truthData.summaries as any).latest] : []).map((summary: any, idx: number) => (
              <div key={idx} className="p-3 rounded-lg" style={{ backgroundColor: 'var(--muted)' }}>
                <div className="font-medium text-sm mb-2">
                  第{summary.volume}卷 第{summary.chapter}章
                </div>
                {summary.characters_appeared?.length > 0 && (
                  <div className="text-xs mb-1" style={{ color: 'var(--muted-foreground)' }}>
                    出场：{summary.characters_appeared.join('、')}
                  </div>
                )}
                {summary.key_events?.length > 0 && (
                  <div className="text-xs space-y-1">
                    {summary.key_events.slice(0, 3).map((event: string, i: number) => (
                      <p key={i}>• {event}</p>
                    ))}
                  </div>
                )}
                <div className="text-xs mt-2" style={{ color: 'var(--muted-foreground)' }}>
                  字数：{summary.word_count?.toLocaleString() || 0}
                </div>
              </div>
            ))}
            {(!(truthData.summaries as any)?.latest) && (
              <p className="text-xs text-center py-4" style={{ color: 'var(--muted-foreground)' }}>
                暂无章节摘要
              </p>
            )}
          </div>
        </div>
      )}

      {/* 伏笔追踪 */}
      {activeTab === 'hooks' && (
        <div className="space-y-3">
          <div className="p-3 rounded-lg" style={{ backgroundColor: 'var(--muted)' }}>
            <h4 className="text-sm font-medium mb-2 flex items-center gap-2">
              <Target size={14} style={{ color: 'var(--primary)' }} />
              伏笔统计
            </h4>
            <div className="grid grid-cols-3 gap-2 text-center text-xs">
              <div>
                <div className="text-lg font-bold" style={{ color: 'var(--primary)' }}>
                  {(truthData.interactions as any)?.total || 0}
                </div>
                <div style={{ color: 'var(--muted-foreground)' }}>总计</div>
              </div>
              <div>
                <div className="text-lg font-bold text-yellow-500">
                  {(truthData.emotional_arcs?.by_character && Object.values(truthData.emotional_arcs.by_character).reduce((a: number, b: any) => a + b, 0)) || 0}
                </div>
                <div style={{ color: 'var(--muted-foreground)' }}>待回收</div>
              </div>
              <div>
                <div className="text-lg font-bold text-green-500">
                  {Math.round((((truthData.interactions as any)?.total || 0) - ((truthData.emotional_arcs?.by_character && Object.values(truthData.emotional_arcs.by_character).reduce((a: number, b: any) => a + b, 0)) || 0)) / Math.max((truthData.interactions as any)?.total || 1, 1) * 100)}%
                </div>
                <div style={{ color: 'var(--muted-foreground)' }}>回收率</div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* 角色矩阵 */}
      {activeTab === 'matrix' && (
        <div className="space-y-3">
          <div className="p-3 rounded-lg" style={{ backgroundColor: 'var(--muted)' }}>
            <h4 className="text-sm font-medium mb-2 flex items-center gap-2">
              <User size={14} style={{ color: 'var(--primary)' }} />
              角色交互矩阵
            </h4>
            <div className="text-xs space-y-2">
              {Object.entries((truthData.interactions as any)?.matrix || {}).slice(0, 5).map(([char1, relations]: [string, any]) => (
                <div key={char1} className="p-2 rounded" style={{ backgroundColor: 'var(--background)' }}>
                  <div className="font-medium">{char1}</div>
                  <div className="flex flex-wrap gap-1 mt-1">
                    {Object.entries(relations).slice(0, 4).map(([char2, count]: [string, any]) => (
                      <span key={char2} className="px-1 rounded text-xs" style={{ backgroundColor: 'var(--muted)' }}>
                        {char2}: {count}次
                      </span>
                    ))}
                  </div>
                </div>
              ))}
              {Object.keys((truthData.interactions as any)?.matrix || {}).length === 0 && (
                <p style={{ color: 'var(--muted-foreground)' }}>暂无交互记录</p>
              )}
            </div>
          </div>
        </div>
      )}

      {/* 快照信息 */}
      {(truthData.snapshots as any)?.total > 0 && (
        <div className="p-3 rounded-lg text-xs" style={{ backgroundColor: 'var(--muted)' }}>
          <div className="flex items-center justify-between">
            <span style={{ color: 'var(--muted-foreground)' }}>
              📦 状态快照：{(truthData.snapshots as any).total} 个
            </span>
            <span style={{ color: 'var(--muted-foreground)' }}>
              最新：第{(truthData.snapshots as any).latest?.chapter}章
            </span>
          </div>
        </div>
      )}
    </div>
  );
}