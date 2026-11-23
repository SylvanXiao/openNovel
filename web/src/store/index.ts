import { create } from 'zustand';
import { api, Project, Chapter, Foreshadow, WorkflowProgress } from '@/lib/api';
import { API_BASE } from '@/lib/apiBase';

// 主题类型
export type ThemeMode = 'minimal' | 'cyberpunk' | 'book' | 'dark';
export const THEME_STORAGE_KEY = 'opennovel_theme';

// 模型提供商类型
export type ModelProvider = 
  // 国内供应商
  | 'iflow' 
  | 'zhipu' 
  | 'qwen' 
  | 'baidu' 
  | 'moonshot' 
  | 'deepseek' 
  | 'spark' 
  | 'doubao'
  // 国外供应商
  | 'openrouter' 
  | 'openai' 
  | 'anthropic' 
  | 'google' 
  | 'mistral' 
  | 'cohere'
  | 'nvidia'
  // 本地
  | 'local';

// 单个Agent的模型配置
export interface AgentModelConfig {
  provider: ModelProvider;
  apiKey: string;
  baseUrl?: string;
  model: string;
}

// 全局模型配置（按Agent ID存储）
export interface ModelConfig {
  [agentId: string]: AgentModelConfig;
}

// 默认模型配置
export const DEFAULT_AGENT_CONFIG: AgentModelConfig = {
  provider: 'iflow',
  apiKey: '',
  baseUrl: 'https://api.iflow.cn/v1',
  model: 'glm-5',
};

// 用户类型
export interface User {
  id: string;
  username: string;
  email?: string;
  created_at: string;
}

// Agent类型
export interface Agent {
  id: string;
  name: string;
  role: string;
  description: string;
  color: string;
  icon: string;
  status: 'idle' | 'working' | 'completed' | 'error';
}

// 消息类型
export interface Message {
  id: string;
  fromAgent: string;
  toAgent?: string;
  content: string;
  timestamp: Date;
  type: 'chat' | 'task' | 'notification';
}

// ============== 工作流阶段定义 ==============

// 工作流阶段枚举
export type WorkflowPhase = 
  | 'idea'        // 构思阶段
  | 'book_name'   // 书名阶段
  | 'worldview'   // 世界观阶段
  | 'characters'  // 角色阶段
  | 'outline'     // 大纲阶段
  | 'writing'     // 写作阶段
  | 'review'      // 审核阶段
  | 'completed';  // 完成（解锁自由对话）

// 工作流阶段配置
export const WORKFLOW_PHASES: Record<WorkflowPhase, {
  label: string;
  description: string;
  leader: string;
  leaderIcon: string;
  userAction: string;
}> = {
  idea: {
    label: '构思',
    description: '描述您的创作想法',
    leader: '流光',
    leaderIcon: '🤖',
    userAction: '描述构思',
  },
  book_name: {
    label: '书名',
    description: 'AI团队讨论确定书名',
    leader: 'AI团队',
    leaderIcon: '📚',
    userAction: '选择书名',
  },
  worldview: {
    label: '世界观',
    description: '构建小说世界观设定',
    leader: '世建',
    leaderIcon: '🌍',
    userAction: '确认设定',
  },
  characters: {
    label: '角色',
    description: '设计主角和主要角色',
    leader: '人设',
    leaderIcon: '👤',
    userAction: '确认角色',
  },
  outline: {
    label: '大纲',
    description: '规划剧情大纲结构',
    leader: '情策',
    leaderIcon: '📖',
    userAction: '确认大纲',
  },
  writing: {
    label: '写作',
    description: '逐章撰写正文内容',
    leader: '笔墨',
    leaderIcon: '✍️',
    userAction: '确认章节',
  },
  review: {
    label: '审核',
    description: '校审核对完成作品',
    leader: '校审',
    leaderIcon: '📝',
    userAction: '确认修改',
  },
  completed: {
    label: '完成',
    description: '创作完成，解锁自由对话',
    leader: '全员',
    leaderIcon: '🎉',
    userAction: '自由对话',
  },
};

// 工作流阶段顺序
export const PHASE_ORDER: WorkflowPhase[] = [
  'idea', 'book_name', 'worldview', 'characters', 'outline', 'writing', 'review', 'completed'
];

// 获取下一阶段
export function getNextPhase(current: WorkflowPhase): WorkflowPhase | null {
  const index = PHASE_ORDER.indexOf(current);
  if (index < PHASE_ORDER.length - 1) {
    return PHASE_ORDER[index + 1];
  }
  return null;
}

// 阶段数据（每个阶段生成的数据）
export interface PhaseData {
  idea?: {
    content: string;
    genre: string;
    style: string;
  };
  book_name?: {
    name: string;
    alternatives: string[];
    discussion?: string;
  };
  worldview?: {
    content: string;
    wordCount: number;
  };
  characters?: {
    protagonist: string;
    heroine: string;
    others: string[];
    profiles: Record<string, string>;
  };
  outline?: {
    content: string;
    volumes: number;
    chapters: number;
  };
  writing?: {
    currentVolume: number;
    currentChapter: number;
    totalWords: number;
    chapters: { volume: number; chapter: number; title: string; wordCount: number }[];
  };
  review?: {
    issues: string[];
    fixes: string[];
  };
}

// 章节列表项类型
export interface ChapterListItem {
  volume: number;
  chapter: number;
  title: string;
  word_count: number;
  file_path: string;
  created_at: number;
  modified_at: number;
  has_title?: boolean; // 是否有真正的标题（非"第X章"格式）
  status?: 'reviewed' | 'draft' | 'empty'; // 后端按真实产物给出的章节状态
}

// 无标题章节信息
export interface MissingTitleChapter {
  volume: number;
  chapter: number;
  file_path: string;
  suggestion: string;
}

// 全局状态
interface AppState {
  // 用户认证
  user: User | null;
  isAuthenticated: boolean;
  rehydrate: () => void;
  setUser: (user: User | null) => void;
  login: (username: string, password: string) => Promise<boolean>;
  register: (username: string, password: string, email?: string, inviteCode?: string) => Promise<boolean>;
  logout: () => void;
  
  // 主题
  theme: ThemeMode;
  setTheme: (theme: ThemeMode) => void;
  
  // 模型设置（按Agent ID配置）
  modelConfig: ModelConfig;
  setModelConfig: (agentId: string, config: Partial<AgentModelConfig>) => void;
  getAgentModelConfig: (agentId: string) => AgentModelConfig;
  
  // 项目
  currentProject: Project | null;
  projects: Project[];
  setCurrentProject: (project: Project | null) => void;
  loadProjects: () => Promise<void>;
  loadProject: (projectId: string) => Promise<void>;
  createProject: (data: {
    name?: string;
    genre: string;
    style: string;
    target_words?: number;
    chapter_words?: number;
    protagonist_name?: string;
    heroine_name?: string;
    project_idea?: string;
  }) => Promise<Project | null>;
  deleteProject: (projectId: string) => Promise<boolean>;
  
  // Agents
  agents: Agent[];
  activeAgent: string | null;
  setActiveAgent: (agentId: string | null) => void;
  updateAgentStatus: (agentId: string, status: Agent['status']) => void;
  
  // 消息历史
  messages: Message[];
  addMessage: (message: Message) => void;
  updateMessage: (id: string, updates: Partial<Message>) => void;
  clearMessages: () => void;
  
  // ============== 引导式工作流 ==============
  // 当前阶段
  currentPhase: WorkflowPhase;
  // 阶段数据
  phaseData: PhaseData;
  // 是否已完成（解锁自由对话）
  isWorkflowCompleted: boolean;
  // 当前阶段的选项（如书名选项）
  currentPhaseOptions: any[];
  // 当前阶段生成的内容
  currentPhaseContent: string;
  // 设置当前阶段
  setCurrentPhase: (phase: WorkflowPhase) => void;
  // 更新阶段数据
  updatePhaseData: (data: Partial<PhaseData>) => void;
  // 前进到下一阶段
  advanceToNextPhase: () => void;
  // 设置当前阶段选项
  setCurrentPhaseOptions: (options: any[]) => void;
  // 设置当前阶段内容
  setCurrentPhaseContent: (content: string) => void;
  // 完成工作流
  completeWorkflow: () => void;
  // 重置工作流
  resetWorkflow: () => void;
  
  // 旧工作流（保留兼容）
  workflowProgress: WorkflowProgress | null;
  loadWorkflowProgress: () => Promise<void>;
  confirmPhase: (phase: string, confirmed: boolean, feedback?: string) => Promise<void>;
  
  // 章节撰写
  writeChapter: (volume: number, chapter: number, outline?: string) => Promise<{
    success: boolean;
    content?: string;
    word_count: number;
    error?: string;
  }>;
  
  // 伏笔
  foreshadows: Foreshadow[];
  loadForeshadows: () => Promise<void>;
  addForeshadow: (data: {
    description: string;
    planted_chapter: number;
    importance?: string;
  }) => Promise<void>;
  
  // 章节列表（全局共享，用于Sidebar和工作区）
  chaptersList: ChapterListItem[];
  totalChaptersWords: number;
  chaptersLoading: boolean;
  missingTitleChapters: MissingTitleChapter[]; // 无标题章节列表
  loadChaptersList: (projectId?: string) => Promise<void>;
  
  // UI状态
  sidebarCollapsed: boolean;
  toggleSidebar: () => void;
  
  rightPanelTab: string;
  setRightPanelTab: (tab: string) => void;
  
  // 加载状态
  isLoading: boolean;
  error: string | null;
  setError: (error: string | null) => void;
}

// 默认Agent数据
const defaultAgents: Agent[] = [
  { id: 'shijian', name: '世建', role: '世界观架构师', description: '设定背景、规则、势力', color: '#6366f1', icon: '🌍', status: 'idle' },
  { id: 'qingce', name: '情策', role: '剧情策划师', description: '规划情节走向、伏笔、高潮', color: '#8b5cf6', icon: '📖', status: 'idle' },
  { id: 'renshe', name: '人设', role: '角色设计师', description: '塑造人物、关系、成长弧线', color: '#ec4899', icon: '👤', status: 'idle' },
  { id: 'bimo', name: '笔墨', role: '主笔作家', description: '实际撰写正文', color: '#f59e0b', icon: '✍️', status: 'idle' },
  { id: 'jiaoshen', name: '校审', role: '编辑校对', description: '审核质量、修正问题', color: '#10b981', icon: '📝', status: 'idle' },
  { id: 'keyuan', name: '科渊', role: '科学顾问', description: '硬核设定、技术可行性', color: '#06b6d4', icon: '🔬', status: 'idle' },
  { id: 'shiliao', name: '史料', role: '历史顾问', description: '时代细节、文化背景', color: '#84cc16', icon: '📜', status: 'idle' },
];

export const useAppStore = create<AppState>((set, get) => ({
  // 用户认证 - 初始化为null/false，在客户端通过rehydrate同步
  user: null,
  isAuthenticated: false,
  
  // 客户端水合函数
  rehydrate: () => {
    if (typeof window !== 'undefined') {
      const token = localStorage.getItem('token');
      const userStr = localStorage.getItem('user');
      const modelConfigStr = localStorage.getItem('modelConfig');
      
      if (token && userStr) {
        try {
          const user = JSON.parse(userStr);
          // 同步 token 到 API 客户端
          api.setToken(token);
          set({ user, isAuthenticated: true });
        } catch {
          set({ user: null, isAuthenticated: false });
        }
      }
      
      if (modelConfigStr) {
        try {
          const modelConfig = JSON.parse(modelConfigStr);
          set({ modelConfig });
        } catch {
          // 使用默认配置
        }
      }

      // 恢复主题
      const savedTheme = localStorage.getItem(THEME_STORAGE_KEY) as ThemeMode | null;
      if (savedTheme && ['minimal', 'cyberpunk', 'book', 'dark'].includes(savedTheme)) {
        document.documentElement.setAttribute('data-theme', savedTheme);
        set({ theme: savedTheme });
      }
    }
  },
  
  setUser: (user) => {
    set({ user, isAuthenticated: !!user });
    if (typeof window !== 'undefined') {
      if (user) {
        localStorage.setItem('user', JSON.stringify(user));
      } else {
        localStorage.removeItem('user');
        localStorage.removeItem('token');
      }
    }
  },
  
    login: async (username: string, password: string) => {
      try {
        const response = await fetch(`${API_BASE}/auth/login`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ username, password }),
        });
  
        const data = await response.json();
  
        if (data.success && data.token) {
          localStorage.setItem('token', data.token);
          localStorage.setItem('user', JSON.stringify(data.user));
          // 同步 token 到 API 客户端
          api.setToken(data.token);
          set({ user: data.user, isAuthenticated: true });
          return true;
        }
        return false;
      } catch (error) {
        console.error('Login error:', error);
        return false;
      }
    },  
  register: async (username: string, password: string, email?: string, inviteCode?: string) => {
    try {
      const response = await fetch(`${API_BASE}/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password, email, invite_code: inviteCode }),
      });
      
      const data = await response.json();
      
      if (data.success && data.token) {
        localStorage.setItem('token', data.token);
        localStorage.setItem('user', JSON.stringify(data.user));
        set({ user: data.user, isAuthenticated: true });
        return true;
      }
      return false;
    } catch (error) {
      console.error('Register error:', error);
      return false;
    }
  },
  
  logout: () => {
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    // 清除 API 客户端的 token
    api.setToken(null);
    set({ user: null, isAuthenticated: false, currentProject: null });
  },
  
  // 主题
  theme: 'minimal',
  setTheme: (theme) => {
    // 持久化 + 应用 data-theme 属性（让 CSS [data-theme] 选择器生效）
    if (typeof window !== 'undefined') {
      localStorage.setItem(THEME_STORAGE_KEY, theme);
      document.documentElement.setAttribute('data-theme', theme);
    }
    set({ theme });
  },
  
  // 模型设置（按Agent ID存储配置）
  modelConfig: {},
  setModelConfig: (agentId, config) => {
    set((state) => {
      const newConfig = { 
        ...state.modelConfig, 
        [agentId]: { ...state.modelConfig[agentId], ...config } 
      };
      // 持久化到 localStorage（在同一个状态更新中完成）
      if (typeof window !== 'undefined') {
        localStorage.setItem('modelConfig', JSON.stringify(newConfig));
      }
      return { modelConfig: newConfig };
    });
  },
  getAgentModelConfig: (agentId) => {
    const config = get().modelConfig[agentId];
    return config || DEFAULT_AGENT_CONFIG;
  },
  
  // 项目
  currentProject: null,
  projects: [],
  setCurrentProject: (project) => set({ currentProject: project }),
  
  loadProjects: async () => {
    try {
      set({ isLoading: true, error: null });
      const result = await api.listProjects();
      set({ projects: result.projects, isLoading: false });
    } catch (error) {
      set({ error: (error as Error).message, isLoading: false });
    }
  },
  
  loadProject: async (projectId: string) => {
    try {
      set({ isLoading: true, error: null });
      const result = await api.getProject(projectId);
      
      // 获取项目资源状态
      let resources: any = {};
      try {
        resources = await api.getProjectResources(projectId);
      } catch (e) {
        console.error('Failed to load resources:', e);
      }
      
      // 从后端status同步工作流阶段
      const statusToPhase: Record<string, WorkflowPhase> = {
        'init': 'idea',
        'book_name': 'book_name',
        'world_building': 'worldview',
        'character_design': 'characters',
        'outline': 'outline',
        'writing': 'writing',
        'review': 'review',
        'completed': 'completed',
      };
      
      let projectStatus = (result.project as any).status || 'init';
      
      // 根据资源状态推断更准确的阶段（如果后端状态没有更新）
      if (projectStatus === 'init' || projectStatus === 'book_name' || projectStatus === 'writing' || projectStatus === 'review') {
        // 如果有审核记录，需要判断审核是否完成
        if (resources.hasReviews && resources.chapterCount > 0) {
          // 获取已审核的章节数（去重）
          const reviewedCount = resources.reviewedChapters?.length || resources.reviewCount || 0;
          const totalChapters = resources.chapterCount;
          
          // 如果审核的章节数 >= 总章节数，表示审核完成，进入完成阶段
          if (reviewedCount >= totalChapters) {
            projectStatus = 'completed';
          } else {
            projectStatus = 'review';
          }
        } else if (resources.hasReviews) {
          // 有审核记录但没有章节信息，保持在审核阶段
          projectStatus = 'review';
        } else if (resources.hasChapters) {
          projectStatus = 'writing';
        } else if (resources.hasOutline) {
          projectStatus = 'outline';
        } else if (resources.hasCharacters && resources.hasWorldview) {
          projectStatus = 'outline';
        } else if (resources.hasWorldview) {
          projectStatus = 'character_design';
        } else if (resources.hasCharacters) {
          projectStatus = 'world_building';
        } else if ((result.project as any).name && (result.project as any).name !== `未命名-${(result.project as any).genre}小说`) {
          // 有书名，进入世界观阶段
          projectStatus = 'world_building';
        }
      }
      
      const workflowPhase = statusToPhase[projectStatus] || 'idea';
      
      set({ 
        currentProject: result.project, 
        currentPhase: workflowPhase,
        isLoading: false 
      });
    } catch (error) {
      set({ error: (error as Error).message, isLoading: false });
    }
  },
  
  createProject: async (data) => {
    try {
      set({ isLoading: true, error: null });
      const result = await api.createProject(data);
      set((state) => ({
        projects: [...state.projects, result.project],
        currentProject: result.project,
        isLoading: false,
      }));
      return result.project;
    } catch (error) {
      set({ error: (error as Error).message, isLoading: false });
      return null;
    }
  },
  
  deleteProject: async (projectId: string) => {
    try {
      set({ isLoading: true, error: null });
      await api.deleteProject(projectId);
      set((state) => ({
        projects: state.projects.filter((p) => p.project_id !== projectId),
        currentProject: state.currentProject?.project_id === projectId ? null : state.currentProject,
        isLoading: false,
      }));
      return true;
    } catch (error) {
      set({ error: (error as Error).message, isLoading: false });
      return false;
    }
  },
  
  // Agents
  agents: defaultAgents,
  activeAgent: null,
  setActiveAgent: (agentId) => set({ activeAgent: agentId }),
  updateAgentStatus: (agentId, status) => set((state) => ({
    agents: state.agents.map((a) => a.id === agentId ? { ...a, status } : a)
  })),
  
  // 消息
  messages: [],
  addMessage: (message) => set((state) => ({ messages: [...state.messages, message] })),
  updateMessage: (id, updates) => set((state) => ({
    messages: state.messages.map((m) => m.id === id ? { ...m, ...updates } : m)
  })),
  clearMessages: () => set({ messages: [] }),
  
  // ============== 引导式工作流 ==============
  currentPhase: 'idea',
  phaseData: {},
  isWorkflowCompleted: false,
  currentPhaseOptions: [],
  currentPhaseContent: '',
  
  setCurrentPhase: (phase) => set({ currentPhase: phase }),
  
  updatePhaseData: (data) => set((state) => ({
    phaseData: { ...state.phaseData, ...data }
  })),
  
  advanceToNextPhase: () => {
    const { currentPhase } = get();
    const nextPhase = getNextPhase(currentPhase);
    if (nextPhase) {
      set({ currentPhase: nextPhase, currentPhaseOptions: [], currentPhaseContent: '' });
      // 如果到达完成阶段，解锁自由对话
      if (nextPhase === 'completed') {
        set({ isWorkflowCompleted: true });
      }
    }
  },
  
  setCurrentPhaseOptions: (options) => set({ currentPhaseOptions: options }),
  setCurrentPhaseContent: (content) => set({ currentPhaseContent: content }),
  
  completeWorkflow: () => {
    set({ currentPhase: 'completed', isWorkflowCompleted: true });
  },
  
  resetWorkflow: () => {
    set({
      currentPhase: 'idea',
      phaseData: {},
      isWorkflowCompleted: false,
      currentPhaseOptions: [],
      currentPhaseContent: '',
    });
  },
  
  // 旧工作流（保留兼容）
  workflowProgress: null,
  
  loadWorkflowProgress: async () => {
    try {
      const progress = await api.getCurrentPhase();
      set({ workflowProgress: progress });
    } catch (error) {
      console.error('Failed to load workflow progress:', error);
    }
  },
  
  confirmPhase: async (phase: string, confirmed: boolean, feedback?: string) => {
    const { currentProject } = get();
    if (!currentProject) return;
    
    try {
      await api.confirmPhase(currentProject.project_id, phase, confirmed, feedback);
      await get().loadWorkflowProgress();
    } catch (error) {
      set({ error: (error as Error).message });
    }
  },
  
  // 章节撰写
  writeChapter: async (volume: number, chapter: number, outline?: string) => {
    const { currentProject, agents, activeAgent } = get();
    if (!currentProject) {
      return { success: false, word_count: 0, error: '没有选中项目' };
    }
    
    // 设置笔墨为工作状态
    const bimoAgent = agents.find(a => a.id === 'bimo');
    if (bimoAgent) {
      set((state) => ({
        agents: state.agents.map(a => 
          a.id === 'bimo' ? { ...a, status: 'working' as const } : a
        )
      }));
    }
    
    try {
      const result = await api.writeChapter(currentProject.project_id, {
        volume,
        chapter,
        outline: outline || '',
      });
      
      if (result.success) {
        // 更新项目字数
        set((state) => ({
          currentProject: state.currentProject ? {
            ...state.currentProject,
            current_words: state.currentProject.current_words + result.word_count,
          } : null,
          agents: state.agents.map(a => 
            a.id === 'bimo' ? { ...a, status: 'completed' as const } : a
          ),
        }));
        
        // 添加成功消息
        get().addMessage({
          id: `msg-${Date.now()}`,
          fromAgent: '笔墨',
          content: `第${volume}卷第${chapter}章撰写完成，共${result.word_count}字`,
          timestamp: new Date(),
          type: 'task',
        });
      }
      
      return result;
    } catch (error) {
      // 恢复笔墨状态
      set((state) => ({
        agents: state.agents.map(a => 
          a.id === 'bimo' ? { ...a, status: 'error' as const } : a
        ),
        error: (error as Error).message,
      }));
      
      return { success: false, word_count: 0, error: (error as Error).message };
    }
  },
  
  // 伏笔
  foreshadows: [],
  
  loadForeshadows: async () => {
    const { currentProject } = get();
    if (!currentProject) return;
    
    try {
      const result = await api.listForeshadows(currentProject.project_id);
      set({ foreshadows: result.foreshadows });
    } catch (error) {
      console.error('Failed to load foreshadows:', error);
    }
  },
  
  addForeshadow: async (data) => {
    const { currentProject } = get();
    if (!currentProject) return;
    
    try {
      await api.createForeshadow(currentProject.project_id, {
        description: data.description,
        planted_chapter: data.planted_chapter,
        importance: data.importance || 'medium',
      });
      await get().loadForeshadows();
    } catch (error) {
      set({ error: (error as Error).message });
    }
  },
  
  // 章节列表
  chaptersList: [],
  totalChaptersWords: 0,
  chaptersLoading: false,
  missingTitleChapters: [],
  
  loadChaptersList: async (projectId?: string) => {
    const { currentProject } = get();
    const id = projectId || currentProject?.project_id;
    if (!id) return;
    
    set({ chaptersLoading: true });
    try {
      const data = await api.listChapters(id);
      
      if (data.success) {
        set({ 
          chaptersList: data.chapters || [], 
          totalChaptersWords: data.total_words || 0,
          missingTitleChapters: data.missing_title_chapters || []
        });
      }
    } catch (error) {
      console.error('Failed to load chapters list:', error);
    } finally {
      set({ chaptersLoading: false });
    }
  },
  
  // UI
  sidebarCollapsed: false,
  toggleSidebar: () => set((state) => ({ sidebarCollapsed: !state.sidebarCollapsed })),
  
  rightPanelTab: 'agents',
  setRightPanelTab: (tab) => set({ rightPanelTab: tab }),
  
  // 加载状态
  isLoading: false,
  error: null,
  setError: (error) => set({ error }),
}));