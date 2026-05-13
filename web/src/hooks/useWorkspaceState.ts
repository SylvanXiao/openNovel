import { useState, useRef, useCallback, useEffect } from 'react';

export interface WorkspaceState {
  // 聊天状态
  inputValue: string;
  inputHistory: string[];
  historyIndex: number;
  showMentionList: boolean;
  mentionFilter: string;
  mentionStartPos: number;
  showSlashCommands: boolean;
  slashFilter: string;

  // 处理状态
  isProcessing: boolean;
  isWriting: boolean;
  isDiscussing: boolean;

  // 模式状态
  workspaceMode: 'classic' | 'content-first';
  initState: 'auth-checking' | 'checking' | 'select' | 'create' | 'ready';

  // 项目创建状态
  newProjectStep: 'idle' | 'idea' | 'genre' | 'style' | 'confirm';
  newProjectGenre: string;
  newProjectStyle: string;
  newProjectIdea: string;
  isCreatingProject: boolean;

  // 书名讨论状态
  bookNameSuggestions: any[];
  finalBookNames: any[];
  discussionLog: string[];
  isDiscussing: boolean;

  // UI 状态
  showModelSettings: boolean;
  showGuide: boolean;
  showPhaseGuide: boolean;
  guideStep: number;
  talkingToAgent: string | null;

  // 资源面板
  resourcePanel: {
    type: 'characters' | 'worldview' | 'outline' | null;
    data: any;
    loading: boolean;
  };

  // 章节相关
  chapterContent: string;
  readingChapter: {
    volume: number;
    chapter: number;
    title: string;
    content: string;
    wordCount: number;
  } | null;
  chapterLoading: boolean;
  renameChapter: {
    volume: number;
    chapter: number;
    currentTitle: string;
  } | null;
  newTitle: string;

  // 审核相关
  lastReviewResult: {
    volume: number;
    chapter: number;
    score: number;
    issues: string[];
    reviewContent: string;
    timestamp: number;
  } | null;
  reviewResultsList: Array<{
    volume: number;
    chapter: number;
    score: number;
    issues: string[];
    reviewContent: string;
    timestamp: number;
  }>;

  // 工作流状态
  phaseConfirmed: boolean;
  phaseOutput: string | null;
  currentBookName: string | null;

  // 上传和语音
  uploadedFiles: File[];
  isUploading: boolean;
  isRecording: boolean;

  // 超时重试
  taskTimeout: boolean;
  lastTaskParams: {
    type: 'write' | 'review' | 'worldview' | 'character' | 'outline';
    params: any;
  } | null;

  // 修订预览
  revisionPreview: {
    volume: number;
    chapter: number;
    originalContent: string;
    revisedContent: string;
    originalWordCount: number;
    revisedWordCount: number;
    reviewScore: number;
    loading: boolean;
  } | null;

  pendingProject: {
    idea: string;
    genre: string;
    style: string;
  };
}

export interface WorkspaceActions {
  setInputValue: (value: string) => void;
  setInputHistory: (history: string[]) => void;
  addToHistory: (value: string) => void;
  navigateHistory: (direction: 'up' | 'down') => void;
  setShowMentionList: (show: boolean) => void;
  setMentionFilter: (filter: string) => void;
  setMentionStartPos: (pos: number) => void;
  setShowSlashCommands: (show: boolean) => void;
  setSlashFilter: (filter: string) => void;

  setIsProcessing: (processing: boolean) => void;
  setIsWriting: (writing: boolean) => void;
  setIsDiscussing: (discussing: boolean) => void;
  stopProcessing: () => void;

  setWorkspaceMode: (mode: 'classic' | 'content-first') => void;
  setInitState: (state: 'auth-checking' | 'checking' | 'select' | 'create' | 'ready') => void;

  setNewProjectStep: (step: 'idle' | 'idea' | 'genre' | 'style' | 'confirm') => void;
  setNewProjectGenre: (genre: string) => void;
  setNewProjectStyle: (style: string) => void;
  setNewProjectIdea: (idea: string) => void;
  setIsCreatingProject: (creating: boolean) => void;
  setPendingProject: (project: { idea: string; genre: string; style: string }) => void;

  setBookNameSuggestions: (suggestions: any[]) => void;
  setFinalBookNames: (names: any[]) => void;
  addDiscussionLog: (log: string) => void;

  setShowModelSettings: (show: boolean) => void;
  setShowGuide: (show: boolean) => void;
  setShowPhaseGuide: (show: boolean) => void;
  setGuideStep: (step: number) => void;
  setTalkingToAgent: (agent: string | null) => void;

  setResourcePanel: (panel: WorkspaceState['resourcePanel']) => void;

  setChapterContent: (content: string) => void;
  setReadingChapter: (chapter: WorkspaceState['readingChapter']) => void;
  setChapterLoading: (loading: boolean) => void;
  setRenameChapter: (chapter: WorkspaceState['renameChapter']) => void;
  setNewTitle: (title: string) => void;

  setLastReviewResult: (result: WorkspaceState['lastReviewResult']) => void;
  addReviewResult: (result: WorkspaceState['reviewResultsList'][0]) => void;

  setPhaseConfirmed: (confirmed: boolean) => void;
  setPhaseOutput: (output: string | null) => void;
  setCurrentBookName: (name: string | null) => void;

  setUploadedFiles: (files: File[]) => void;
  addUploadedFile: (file: File) => void;
  setIsUploading: (uploading: boolean) => void;
  setIsRecording: (recording: boolean) => void;

  setTaskTimeout: (timeout: boolean) => void;
  setLastTaskParams: (params: WorkspaceState['lastTaskParams']) => void;

  setRevisionPreview: (preview: WorkspaceState['revisionPreview']) => void;

  reset: () => void;
}

const initialState: WorkspaceState = {
  inputValue: '',
  inputHistory: [],
  historyIndex: -1,
  showMentionList: false,
  mentionFilter: '',
  mentionStartPos: -1,
  showSlashCommands: false,
  slashFilter: '',
  isProcessing: false,
  isWriting: false,
  isDiscussing: false,
  workspaceMode: 'classic',
  initState: 'auth-checking',
  newProjectStep: 'idle',
  newProjectGenre: '科幻',
  newProjectStyle: '轻松幽默',
  newProjectIdea: '',
  isCreatingProject: false,
  bookNameSuggestions: [],
  finalBookNames: [],
  discussionLog: [],
  isDiscussing: false,
  showModelSettings: false,
  showGuide: false,
  showPhaseGuide: false,
  guideStep: 0,
  talkingToAgent: null,
  resourcePanel: { type: null, data: null, loading: false },
  chapterContent: '',
  readingChapter: null,
  chapterLoading: false,
  renameChapter: null,
  newTitle: '',
  lastReviewResult: null,
  reviewResultsList: [],
  phaseConfirmed: false,
  phaseOutput: null,
  currentBookName: null,
  uploadedFiles: [],
  isUploading: false,
  isRecording: false,
  taskTimeout: false,
  lastTaskParams: null,
  revisionPreview: null,
  pendingProject: { idea: '', genre: '', style: '' },
};

export function useWorkspaceState() {
  const [state, setState] = useState<WorkspaceState>(initialState);
  const abortControllerRef = useRef<AbortController | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const setInputValue = useCallback((value: string) => setState(s => ({ ...s, inputValue: value })), []);
  const setInputHistory = useCallback((history: string[]) => setState(s => ({ ...s, inputHistory: history })), []);
  const setHistoryIndex = useCallback((index: number) => setState(s => ({ ...s, historyIndex: index })), []);

  const addToHistory = useCallback((value: string) => {
    setState(s => ({
      ...s,
      inputHistory: [value, ...s.inputHistory.filter(h => h !== value)].slice(0, 50),
      historyIndex: -1,
    }));
  }, []);

  const navigateHistory = useCallback((direction: 'up' | 'down') => {
    setState(s => {
      if (s.inputHistory.length === 0) return s;
      let newIndex = s.historyIndex;
      if (direction === 'up') {
        newIndex = Math.min(s.historyIndex + 1, s.inputHistory.length - 1);
      } else {
        newIndex = s.historyIndex > 0 ? s.historyIndex - 1 : -1;
      }
      return {
        ...s,
        historyIndex: newIndex,
        inputValue: newIndex >= 0 ? s.inputHistory[newIndex] : '',
      };
    });
  }, []);

  const stopProcessing = useCallback(() => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort(new DOMException('用户取消操作', 'AbortError'));
      abortControllerRef.current = null;
    }
    setState(s => ({
      ...s,
      isProcessing: false,
      isWriting: false,
      isDiscussing: false,
    }));
  }, []);

  const setResourcePanel = useCallback((panel: WorkspaceState['resourcePanel']) => {
    setState(s => ({ ...s, resourcePanel: panel }));
  }, []);

  const setReadingChapter = useCallback((chapter: WorkspaceState['readingChapter']) => {
    setState(s => ({ ...s, readingChapter: chapter }));
  }, []);

  const setRenameChapter = useCallback((chapter: WorkspaceState['renameChapter']) => {
    setState(s => ({ ...s, renameChapter: chapter }));
  }, []);

  const addReviewResult = useCallback((result: WorkspaceState['reviewResultsList'][0]) => {
    setState(s => ({ ...s, reviewResultsList: [...s.reviewResultsList, result] }));
  }, []);

  const addUploadedFile = useCallback((file: File) => {
    setState(s => ({ ...s, uploadedFiles: [...s.uploadedFiles, file] }));
  }, []);

  const setRevisionPreview = useCallback((preview: WorkspaceState['revisionPreview']) => {
    setState(s => ({ ...s, revisionPreview: preview }));
  }, []);

  const addDiscussionLog = useCallback((log: string) => {
    setState(s => ({ ...s, discussionLog: [...s.discussionLog, log] }));
  }, []);

  const reset = useCallback(() => {
    setState(initialState);
    abortControllerRef.current = null;
  }, []);

  const actions: WorkspaceActions = {
    setInputValue,
    setInputHistory,
    addToHistory,
    navigateHistory: (direction) => navigateHistory(direction),
    setShowMentionList: (show) => setState(s => ({ ...s, showMentionList: show })),
    setMentionFilter: (filter) => setState(s => ({ ...s, mentionFilter: filter })),
    setMentionStartPos: (pos) => setState(s => ({ ...s, mentionStartPos: pos })),
    setShowSlashCommands: (show) => setState(s => ({ ...s, showSlashCommands: show })),
    setSlashFilter: (filter) => setState(s => ({ ...s, slashFilter: filter })),
    setIsProcessing: (processing) => setState(s => ({ ...s, isProcessing: processing })),
    setIsWriting: (writing) => setState(s => ({ ...s, isWriting: writing })),
    setIsDiscussing: (discussing) => setState(s => ({ ...s, isDiscussing: discussing })),
    stopProcessing,
    setWorkspaceMode: (mode) => setState(s => ({ ...s, workspaceMode: mode })),
    setInitState: (state) => setState(s => ({ ...s, initState: state })),
    setNewProjectStep: (step) => setState(s => ({ ...s, newProjectStep: step })),
    setNewProjectGenre: (genre) => setState(s => ({ ...s, newProjectGenre: genre })),
    setNewProjectStyle: (style) => setState(s => ({ ...s, newProjectStyle: style })),
    setNewProjectIdea: (idea) => setState(s => ({ ...s, newProjectIdea: idea })),
    setIsCreatingProject: (creating) => setState(s => ({ ...s, isCreatingProject: creating })),
    setPendingProject: (project) => setState(s => ({ ...s, pendingProject: project })),
    setBookNameSuggestions: (suggestions) => setState(s => ({ ...s, bookNameSuggestions: suggestions })),
    setFinalBookNames: (names) => setState(s => ({ ...s, finalBookNames: names })),
    addDiscussionLog,
    setShowModelSettings: (show) => setState(s => ({ ...s, showModelSettings: show })),
    setShowGuide: (show) => setState(s => ({ ...s, showGuide: show })),
    setShowPhaseGuide: (show) => setState(s => ({ ...s, showPhaseGuide: show })),
    setGuideStep: (step) => setState(s => ({ ...s, guideStep: step })),
    setTalkingToAgent: (agent) => setState(s => ({ ...s, talkingToAgent: agent })),
    setResourcePanel,
    setChapterContent: (content) => setState(s => ({ ...s, chapterContent: content })),
    setReadingChapter,
    setChapterLoading: (loading) => setState(s => ({ ...s, chapterLoading: loading })),
    setRenameChapter,
    setNewTitle: (title) => setState(s => ({ ...s, newTitle: title })),
    setLastReviewResult: (result) => setState(s => ({ ...s, lastReviewResult: result })),
    addReviewResult,
    setPhaseConfirmed: (confirmed) => setState(s => ({ ...s, phaseConfirmed: confirmed })),
    setPhaseOutput: (output) => setState(s => ({ ...s, phaseOutput: output })),
    setCurrentBookName: (name) => setState(s => ({ ...s, currentBookName: name })),
    setUploadedFiles: (files) => setState(s => ({ ...s, uploadedFiles: files })),
    addUploadedFile,
    setIsUploading: (uploading) => setState(s => ({ ...s, isUploading: uploading })),
    setIsRecording: (recording) => setState(s => ({ ...s, isRecording: recording })),
    setTaskTimeout: (timeout) => setState(s => ({ ...s, taskTimeout: timeout })),
    setLastTaskParams: (params) => setState(s => ({ ...s, lastTaskParams: params })),
    setRevisionPreview,
    reset,
  };

  return { state, actions, abortControllerRef, fileInputRef };
}

export const SLASH_COMMANDS = [
  { cmd: '审核', desc: '审核当前章节', action: '审核' },
  { cmd: '审核全部', desc: '审核所有章节', action: '审核全部章节' },
  { cmd: '写作', desc: '写下一章', action: '写下一章' },
  { cmd: '修改', desc: '按审核意见修改', action: '按照审核意见修改' },
  { cmd: '世界观', desc: '构建世界观', action: '帮我构建世界观' },
  { cmd: '角色', desc: '设计角色', action: '帮我设计主角' },
  { cmd: '大纲', desc: '规划大纲', action: '帮我规划大纲' },
  { cmd: '书名', desc: '讨论书名', action: '讨论书名' },
  { cmd: '导出', desc: '导出作品', action: '导出作品' },
  { cmd: '统计', desc: '查看统计', action: '查看创作统计' },
];