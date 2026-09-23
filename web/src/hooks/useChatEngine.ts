import { useState, useCallback, useRef, useEffect } from 'react';
import { api } from '@/lib/api';

export interface ChatMessage {
  id: string;
  fromAgent: string;
  toAgent?: string;
  content: string;
  timestamp: Date;
  type: 'chat' | 'task' | 'notification';
}

export interface ChatEngineState {
  messages: ChatMessage[];
  inputValue: string;
  inputHistory: string[];
  historyIndex: number;
  isProcessing: boolean;
  showMentionList: boolean;
  mentionFilter: string;
  mentionStartPos: number;
  showSlashCommands: boolean;
  slashFilter: string;
}

export interface UseChatEngineOptions {
  projectId?: string;
  currentPhase?: string;
  chaptersExist?: boolean;
  onAgentMessage?: (agent: string, message: string) => void;
}

let messageIdCounter = 0;
const generateMessageId = () => {
  const random = Math.random().toString(36).substring(2, 8);
  return `msg-${Date.now()}-${++messageIdCounter}-${random}`;
};

export function useChatEngine(options: UseChatEngineOptions = {}) {
  const { projectId, currentPhase, chaptersExist = false, onAgentMessage } = options;

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputValue, setInputValue] = useState('');
  const [inputHistory, setInputHistory] = useState<string[]>([]);
  const [historyIndex, setHistoryIndex] = useState(-1);
  const [isProcessing, setIsProcessing] = useState(false);
  const [showMentionList, setShowMentionList] = useState(false);
  const [mentionFilter, setMentionFilter] = useState('');
  const [mentionStartPos, setMentionStartPos] = useState(-1);
  const [showSlashCommands, setShowSlashCommands] = useState(false);
  const [slashFilter, setSlashFilter] = useState('');

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  // 滚动到最新消息
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // 持久化对话历史
  useEffect(() => {
    if (projectId && messages.length > 0) {
      const key = `chat_history_${projectId}`;
      const savedMessages = messages.slice(-100).map(m => ({
        ...m,
        timestamp: m.timestamp.toISOString(),
      }));
      localStorage.setItem(key, JSON.stringify(savedMessages));
    }
  }, [messages, projectId]);

  // 恢复对话历史
  useEffect(() => {
    if (projectId && messages.length === 0) {
      const key = `chat_history_${projectId}`;
      const saved = localStorage.getItem(key);
      if (saved) {
        try {
          const savedMessages = JSON.parse(saved);
          savedMessages.slice(-20).forEach((m: any) => {
            setMessages(prev => [...prev, {
              ...m,
              id: generateMessageId(),
              timestamp: new Date(m.timestamp),
            }]);
          });
        } catch (e) {
          console.error('恢复对话历史失败:', e);
        }
      }
    }
  }, [projectId]);

  // 添加消息
  const addMessage = useCallback((message: Omit<ChatMessage, 'id'>) => {
    setMessages(prev => [...prev, {
      ...message,
      id: generateMessageId(),
    }]);
  }, []);

  // 更新消息
  const updateMessage = useCallback((messageId: string, updates: Partial<ChatMessage>) => {
    setMessages(prev => prev.map(msg =>
      msg.id === messageId ? { ...msg, ...updates } : msg
    ));
  }, []);

  // 清除消息
  const clearMessages = useCallback(() => {
    setMessages([]);
  }, []);

  // 发送消息
  const sendMessage = useCallback(async (content: string) => {
    const trimmed = content.trim();
    if (!trimmed || isProcessing) return;

    // 保存到输入历史
    setInputHistory(prev => {
      const newHistory = [trimmed, ...prev.filter(h => h !== trimmed)].slice(0, 50);
      return newHistory;
    });
    setHistoryIndex(-1);
    setInputValue('');

    // 添加用户消息
    addMessage({
      fromAgent: '用户',
      content: trimmed,
      timestamp: new Date(),
      type: 'chat',
    });

    setIsProcessing(true);

    try {
      await analyzeAndDispatch(trimmed);
    } catch (error) {
      console.error('处理错误:', error);
      addMessage({
        fromAgent: '流光',
        content: `处理出错：${(error as Error).message}\n\n请刷新页面重试。`,
        timestamp: new Date(),
        type: 'notification',
      });
    } finally {
      setIsProcessing(false);
    }
  }, [isProcessing, addMessage]);

  // 根据 action 执行对应操作，返回反馈消息
  const executeAction = async (action: string, params: Record<string, unknown>): Promise<string | null> => {
    if (!projectId) return null;
    const volume = Number(params.volume) || 1;
    const chapter = Number(params.chapter) || 1;

    try {
      switch (action) {
        case 'write': {
          const result = await api.writeChapter(projectId, { volume, chapter });
          if (result.success) {
            return `第${volume}卷 第${chapter}章已生成（${result.word_count ?? 0}字）。`;
          }
          return `写作失败：${result.error || '未知错误'}`;
        }
        case 'modify':
        case 'revise': {
          const instruction = String(params.instruction || params.modify_instruction || '请根据最新要求修改本章内容');
          const result = await api.modifyChapter(projectId, { volume, chapter, modify_instruction: instruction });
          if (result.success) {
            return `第${volume}卷 第${chapter}章已按您的意见修改完成（${result.word_count ?? 0}字）。`;
          }
          return `修改失败：${result.error || '未知错误'}`;
        }
        case 'review': {
          if (params.review_all) {
            const result = await api.reviewContent(projectId, { volume, chapter, review_type: 'text' });
            return result.success
              ? `已审核第${volume}卷 第${chapter}章。`
              : `审核失败：${result.error || '未知错误'}`;
          }
          const result = await api.chapterReview(projectId, { volume, chapter });
          if (result.success) {
            const issues = (result.issues || []).length;
            return `第${volume}卷 第${chapter}章审核完成：评分 ${result.score ?? 0}，发现 ${issues} 个问题。可在章节阅读页查看详情。`;
          }
          return `审核失败：${result.error || '未知错误'}`;
        }
        case 'batch_write': {
          const result = await api.batchWriteChapters(projectId, {
            start_volume: volume,
            start_chapter: chapter,
          });
          return `批量写作完成：${result.written_count} 章，共 ${result.total_words} 字。${result.message || ''}`;
        }
        case 'worldview': {
          const result = await api.buildWorld(projectId, {
            era: params.era ? String(params.era) : undefined,
            setting: params.setting ? String(params.setting) : undefined,
          });
          return result.success ? '世界观已构建完成。' : `世界观构建失败：${result.error || '未知错误'}`;
        }
        case 'character': {
          const result = await api.designCharacter(projectId, {
            character_type: params.character_type ? String(params.character_type) : 'protagonist',
            name: params.name ? String(params.name) : undefined,
          });
          return result.success ? '角色设计完成。' : `角色设计失败：${result.error || '未知错误'}`;
        }
        case 'outline': {
          const result = await api.createOutline(projectId, {});
          return result.success ? '大纲已生成。' : `大纲生成失败：${result.error || '未知错误'}`;
        }
        case 'check': {
          const result = await api.listChapters(projectId);
          const count = result.chapters ? result.chapters.length : 0;
          return `当前项目共 ${count} 章，共 ${result.total_words ?? 0} 字。`;
        }
        case 'rename_title': {
          const result = await api.renameChapterTitle(projectId, volume, chapter, String(params.new_title || ''));
          return result.success
            ? `第${volume}卷 第${chapter}章标题已改为「${result.new_title}」。`
            : `重命名失败：${result.message || '未知错误'}`;
        }
        case 'regenerate_titles': {
          const result = await api.fixChapterTitles(projectId);
          return result.success
            ? `章节标题修复完成，共修复 ${result.fixed} 个。`
            : `修复失败：${result.message || '未知错误'}`;
        }
        case 'export': {
          const result = await api.exportBook(projectId);
          if (result.success) {
            const files = Object.keys(result.files || {}).join('、');
            return `导出完成：${files}。`;
          }
          return `导出失败：${result.error || '未知错误'}`;
        }
        default:
          return null;
      }
    } catch (error) {
      console.error(`执行动作 ${action} 失败:`, error);
      return `执行「${action}」时出错：${(error as Error).message}`;
    }
  };

  // 分析用户意图并分发给AI团队
  const analyzeAndDispatch = async (userInput: string) => {
    if (!projectId) {
      addMessage({
        fromAgent: '流光',
        content: '请先选择或创建项目。',
        timestamp: new Date(),
        type: 'chat',
      });
      return;
    }

    try {
      // 调用AI意图识别
      const intentResult = await api.recognizeIntent({
        user_input: userInput,
        project_id: projectId,
        current_phase: currentPhase,
        has_chapters: chaptersExist,
      });

      // 显示AI的回复
      if (intentResult.reply) {
        addMessage({
          fromAgent: '流光',
          content: intentResult.reply,
          timestamp: new Date(),
          type: 'notification',
        });
      }

      // 根据action执行操作
      const action = intentResult.action || intentResult.intent;
      const params = intentResult.params || {};

      // 分发执行具体的操作（chat/navigate 仅展示回复，不执行）
      if (action !== 'chat' && action !== 'navigate') {
        const feedback = await executeAction(action, params);
        if (feedback) {
          addMessage({
            fromAgent: '流光',
            content: feedback,
            timestamp: new Date(),
            type: 'notification',
          });
        }
      }

    } catch (error) {
      console.error('意图识别失败:', error);
      addMessage({
        fromAgent: '流光',
        content: `处理您的请求时遇到问题：${(error as Error).message}\n\n请检查后端服务是否运行。`,
        timestamp: new Date(),
        type: 'chat',
      });
    }
  };

  // 停止当前处理
  const stopProcessing = useCallback(() => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort(new DOMException('用户取消操作', 'AbortError'));
      abortControllerRef.current = null;
    }
    setIsProcessing(false);
  }, []);

  // 输入历史导航
  const navigateHistory = useCallback((direction: 'up' | 'down') => {
    if (inputHistory.length === 0) return;

    if (direction === 'up') {
      const newIndex = historyIndex < inputHistory.length - 1 ? historyIndex + 1 : historyIndex;
      setHistoryIndex(newIndex);
      setInputValue(inputHistory[newIndex] || '');
    } else {
      if (historyIndex === 0) {
        setHistoryIndex(-1);
        setInputValue('');
      } else if (historyIndex > 0) {
        const newIndex = historyIndex - 1;
        setHistoryIndex(newIndex);
        setInputValue(inputHistory[newIndex] || '');
      }
    }
  }, [inputHistory, historyIndex]);

  // @ 提及处理
  const handleMention = useCallback((text: string, cursorPos: number) => {
    const beforeCursor = text.slice(0, cursorPos);
    const lastAtIndex = beforeCursor.lastIndexOf('@');

    if (lastAtIndex !== -1 && (lastAtIndex === 0 || /\s/.test(beforeCursor[lastAtIndex - 1]))) {
      const filter = beforeCursor.slice(lastAtIndex + 1);
      if (!filter.includes(' ')) {
        setShowMentionList(true);
        setMentionFilter(filter);
        setMentionStartPos(lastAtIndex);
        return;
      }
    }

    setShowMentionList(false);
    setMentionFilter('');
    setMentionStartPos(-1);
  }, []);

  // 快捷指令处理
  const handleSlashCommand = useCallback((text: string, cursorPos: number) => {
    const beforeCursor = text.slice(0, cursorPos);
    const lastSlashIndex = beforeCursor.lastIndexOf('/');

    if (lastSlashIndex !== -1 && (lastSlashIndex === 0 || /\s/.test(beforeCursor[lastSlashIndex - 1]))) {
      const filter = beforeCursor.slice(lastSlashIndex + 1);
      if (!filter.includes(' ')) {
        setShowSlashCommands(true);
        setSlashFilter(filter);
        return;
      }
    }

    setShowSlashCommands(false);
    setSlashFilter('');
  }, []);

  // 导出对话记录
  const exportChat = useCallback(() => {
    if (messages.length === 0) return null;

    const timestamp = new Date().toLocaleString('zh-CN').replace(/[/:]/g, '-');
    let content = `# 对话记录\n\n导出时间：${new Date().toLocaleString('zh-CN')}\n\n---\n\n`;

    messages.forEach((msg) => {
      const time = msg.timestamp instanceof Date
        ? msg.timestamp.toLocaleTimeString('zh-CN')
        : new Date(msg.timestamp).toLocaleTimeString('zh-CN');
      content += `### ${msg.fromAgent} (${time})\n\n${msg.content}\n\n`;
    });

    return { content, filename: `对话记录-${timestamp}.md` };
  }, [messages]);

  return {
    // State
    messages,
    inputValue,
    setInputValue,
    inputHistory,
    isProcessing,
    showMentionList,
    mentionFilter,
    mentionStartPos,
    showSlashCommands,
    slashFilter,
    messagesEndRef,

    // Actions
    sendMessage,
    addMessage,
    updateMessage,
    clearMessages,
    stopProcessing,
    navigateHistory,
    handleMention,
    handleSlashCommand,
    setShowMentionList,
    setShowSlashCommands,
    exportChat,
  };
}

// 快捷指令定义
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

// Agent 名称映射
export const AGENT_MAP: Record<string, { id: string; name: string; role: string }> = {
  '世建': { id: 'shijian', name: '世建', role: '世界观架构师' },
  '情策': { id: 'qingce', name: '情策', role: '剧情策划师' },
  '人设': { id: 'renshe', name: '人设', role: '角色设计师' },
  '笔墨': { id: 'bimo', name: '笔墨', role: '主笔作家' },
  '校审': { id: 'jiaoshen', name: '校审', role: '编辑校对' },
  '科渊': { id: 'keyuan', name: '科渊', role: '科学顾问' },
  '史料': { id: 'shiliao', name: '史料', role: '历史顾问' },
  '流光': { id: 'coordinator', name: '流光', role: '协调者' },
};