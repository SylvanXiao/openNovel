"use client";

import React, { useState, useCallback } from "react";
import { PanelLeftClose, PanelLeft, Send, Sparkles, MessageSquare } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";

interface ChatMessage {
  id: string;
  type: "user" | "assistant" | "system";
  role?: string;
  content: string;
  timestamp: number;
  chapterId?: string;
}

interface Chapter {
  volume: number;
  chapter: number;
  title: string;
  word_count: number;
  has_title: boolean;
}

interface NewWorkspaceLayoutProps {
  projectId: string;
  chapters: Chapter[];
  onChapterSelect: (volume: number, chapter: number) => void;
  onChapterChat: (chapterId: string, message: string) => Promise<string>;
  onChapterReview: (volume: number, chapter: number) => Promise<ReviewData | null>;
  onApplySuggestion: (chapterId: string, suggestion: string, original: string) => Promise<boolean>;
  chatMessages: ChatMessage[];
  teamMessages: ChatMessage[];
  onSendChat: (content: string, chapterId?: string) => void;
  onSendTeamMessage: (content: string) => void;
}

interface ReviewData {
  score: number;
  issues: ReviewIssue[];
  summary: string;
}

interface ReviewIssue {
  id: string;
  type: "error" | "warning" | "suggestion";
  category: string;
  location: string;
  original: string;
  suggested: string;
  reason: string;
}

type RightTab = "chapter" | "team";

export const NewWorkspaceLayout: React.FC<NewWorkspaceLayoutProps> = ({
  projectId,
  chapters,
  onChapterSelect,
  onChapterChat,
  onChapterReview,
  onApplySuggestion,
  chatMessages,
  teamMessages,
  onSendChat,
  onSendTeamMessage,
}) => {
  const [leftSidebarCollapsed, setLeftSidebarCollapsed] = useState(false);
  const [rightPanelCollapsed, setRightPanelCollapsed] = useState(false);
  const [activeTab, setActiveTab] = useState<RightTab>("chapter");
  
  const [selectedChapter, setSelectedChapter] = useState<Chapter | null>(null);
  const [chatInput, setChatInput] = useState("");
  const [teamInput, setTeamInput] = useState("");
  const [loading, setLoading] = useState(false);
  
  const [currentReview, setCurrentReview] = useState<ReviewData | null>(null);
  const [reviewLoading, setReviewLoading] = useState(false);

  const handleChapterClick = useCallback((chapter: Chapter) => {
    setSelectedChapter(chapter);
    onChapterSelect(chapter.volume, chapter.chapter);
  }, [onChapterSelect]);

  const handleSendChat = useCallback(async () => {
    if (!chatInput.trim() || !selectedChapter || loading) return;
    
    const chapterId = `${selectedChapter.volume}-${selectedChapter.chapter}`;
    onSendChat(chatInput.trim(), chapterId);
    setChatInput("");
    
    setLoading(true);
    try {
      const response = await onChapterChat(chapterId, chatInput.trim());
    } catch (error) {
      console.error("Chat error:", error);
    } finally {
      setLoading(false);
    }
  }, [chatInput, selectedChapter, loading, onSendChat, onChapterChat]);

  const handleSendTeamMessage = useCallback(() => {
    if (!teamInput.trim() || loading) return;
    onSendTeamMessage(teamInput.trim());
    setTeamInput("");
  }, [teamInput, loading, onSendTeamMessage]);

  const handleStartReview = useCallback(async () => {
    if (!selectedChapter) return;
    
    setReviewLoading(true);
    try {
      const result = await onChapterReview(selectedChapter.volume, selectedChapter.chapter);
      if (result) {
        setCurrentReview(result);
      }
    } catch (error) {
      console.error("Review error:", error);
    } finally {
      setReviewLoading(false);
    }
  }, [selectedChapter, onChapterReview]);

  const handleApplySuggestion = useCallback(async (issue: ReviewIssue) => {
    if (!selectedChapter) return;
    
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

  return (
    <div className="flex h-full">
      {/* 左侧边栏 - 章节列表 */}
      <aside
        className={`border-r flex flex-col transition-all ${leftSidebarCollapsed ? "w-12" : "w-64"}`}
        style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}
      >
        <div className="flex items-center justify-between p-3 border-b" style={{ borderColor: "var(--border)" }}>
          {!leftSidebarCollapsed && <span className="font-medium text-sm">章节列表</span>}
          <button
            onClick={() => setLeftSidebarCollapsed(!leftSidebarCollapsed)}
            className="p-1 rounded hover:bg-gray-100 dark:hover:bg-gray-800"
          >
            {leftSidebarCollapsed ? <PanelLeft size={18} /> : <PanelLeftClose size={18} />}
          </button>
        </div>
        
        {!leftSidebarCollapsed && (
          <div className="flex-1 overflow-y-auto">
            {chapters.length === 0 ? (
              <div className="p-4 text-center text-sm text-gray-500">暂无章节</div>
            ) : (
              <div className="p-2 space-y-1">
                {chapters.map((chapter) => (
                  <button
                    key={`${chapter.volume}-${chapter.chapter}`}
                    onClick={() => handleChapterClick(chapter)}
                    className={`w-full p-2 rounded-lg text-left text-sm transition-colors ${
                      selectedChapter?.volume === chapter.volume && selectedChapter?.chapter === chapter.chapter
                        ? "bg-blue-100 dark:bg-blue-900/30"
                        : "hover:bg-gray-100 dark:hover:bg-gray-800"
                    }`}
                  >
                    <div className="font-medium">
                      第{chapter.chapter}章 {chapter.title}
                    </div>
                    <div className="text-xs opacity-60 mt-0.5">
                      {chapter.word_count.toLocaleString()}字
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
      </aside>

      {/* 中心区域 - 主内容 */}
      <main className="flex-1 flex flex-col overflow-hidden">
        {/* 顶部工具栏 */}
        <div className="flex items-center justify-between p-3 border-b" style={{ borderColor: "var(--border)" }}>
          <div className="flex items-center gap-2">
            <span className="font-medium">
              {selectedChapter
                ? `第${selectedChapter.volume}卷 第${selectedChapter.chapter}章`
                : "选择章节"}
            </span>
            {selectedChapter && (
              <span className="text-sm opacity-60">{selectedChapter.title}</span>
            )}
          </div>
          
          <div className="flex items-center gap-2">
            <button
              onClick={handleStartReview}
              disabled={!selectedChapter || reviewLoading}
              className="px-3 py-1.5 text-sm rounded-lg bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50 flex items-center gap-1"
            >
              <Sparkles size={14} />
              {reviewLoading ? "审核中..." : "AI审核"}
            </button>
          </div>
        </div>

        {/* 主内容区 */}
        <div className="flex-1 overflow-y-auto p-4">
          {!selectedChapter ? (
            <div className="flex items-center justify-center h-full text-gray-500">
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
          ) : (
            <div className="text-center py-8 text-gray-500">
              <p className="text-sm">点击「AI审核」开始章节审核</p>
              <p className="text-xs mt-1">或使用右侧对话与AI讨论章节内容</p>
            </div>
          )}
        </div>
      </main>

      {/* 右侧面板 - 章节对话 / 团队对话 */}
      <aside
        className={`border-l flex flex-col transition-all ${rightPanelCollapsed ? "w-10" : "w-80"}`}
        style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}
      >
        <div className="flex items-center border-b" style={{ borderColor: "var(--border)" }}>
          {!rightPanelCollapsed && (
            <div className="flex">
              <button
                onClick={() => setActiveTab("chapter")}
                className={`px-3 py-2 text-sm transition-colors ${
                  activeTab === "chapter" ? "bg-blue-50 dark:bg-blue-900/20 font-medium" : ""
                }`}
              >
                章节对话
              </button>
              <button
                onClick={() => setActiveTab("team")}
                className={`px-3 py-2 text-sm transition-colors ${
                  activeTab === "team" ? "bg-blue-50 dark:bg-blue-900/20 font-medium" : ""
                }`}
              >
                团队对话
              </button>
            </div>
          )}
          <button
            onClick={() => setRightPanelCollapsed(!rightPanelCollapsed)}
            className="ml-auto p-2 hover:bg-gray-100 dark:hover:bg-gray-800"
          >
            {rightPanelCollapsed ? "‹" : "›"}
          </button>
        </div>

        {!rightPanelCollapsed && (
          <>
            <div className="flex-1 overflow-y-auto p-3">
              {activeTab === "chapter" ? (
                <ChapterChatView
                  messages={chatMessages}
                  loading={loading}
                />
              ) : (
                <TeamChatView
                  messages={teamMessages}
                  loading={loading}
                />
              )}
            </div>

            {/* 输入区 */}
            <div className="p-3 border-t" style={{ borderColor: "var(--border)" }}>
              {activeTab === "chapter" ? (
                <div className="flex gap-2">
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
                    placeholder={selectedChapter ? "讨论当前章节..." : "先选择章节"}
                    disabled={!selectedChapter || loading}
                    className="flex-1 px-3 py-2 text-sm rounded-lg border focus:outline-none focus:ring-2 focus:ring-blue-500"
                  />
                  <button
                    onClick={handleSendChat}
                    disabled={!chatInput.trim() || !selectedChapter || loading}
                    className="px-3 py-2 rounded-lg bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50"
                  >
                    <Send size={16} />
                  </button>
                </div>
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
                    className="flex-1 px-3 py-2 text-sm rounded-lg border focus:outline-none focus:ring-2 focus:ring-blue-500"
                  />
                  <button
                    onClick={handleSendTeamMessage}
                    disabled={!teamInput.trim() || loading}
                    className="px-3 py-2 rounded-lg bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50"
                  >
                    <Send size={16} />
                  </button>
                </div>
              )}
            </div>
          </>
        )}
      </aside>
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
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-lg font-medium">AI审核报告</h2>
        <button
          onClick={onDismiss}
          className="px-3 py-1 text-sm rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800"
        >
          关闭
        </button>
      </div>

      <div className="p-4 rounded-lg bg-gray-50 dark:bg-gray-800 mb-4">
        <div className="text-center">
          <span className={`text-5xl font-bold ${getScoreColor(review.score)}`}>
            {review.score}
          </span>
          <p className="text-sm text-gray-500 mt-1">质量评分</p>
        </div>
        <div className="grid grid-cols-3 gap-4 mt-4 text-center">
          <div>
            <div className="text-xl font-semibold text-red-600">
              {review.issues.filter((i) => i.type === "error").length}
            </div>
            <p className="text-xs text-gray-500">问题</p>
          </div>
          <div>
            <div className="text-xl font-semibold text-yellow-600">
              {review.issues.filter((i) => i.type === "warning").length}
            </div>
            <p className="text-xs text-gray-500">警告</p>
          </div>
          <div>
            <div className="text-xl font-semibold text-blue-600">
              {review.issues.filter((i) => i.type === "suggestion").length}
            </div>
            <p className="text-xs text-gray-500">建议</p>
          </div>
        </div>
        {review.summary && (
          <p className="mt-4 text-sm text-gray-600 dark:text-gray-400">
            {review.summary}
          </p>
        )}
      </div>

      <div className="space-y-3">
        {review.issues.map((issue, idx) => (
          <div key={issue.id || idx} className="p-4 rounded-lg border bg-white dark:bg-gray-900">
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
              <span className="text-xs text-gray-500">{issue.category}</span>
            </div>
            <p className="text-sm font-medium mb-1">{issue.location}</p>
            <p className="text-xs text-gray-600 dark:text-gray-400 mb-2">{issue.reason}</p>
            
            {issue.original && issue.suggested && (
              <div className="grid grid-cols-2 gap-2 text-xs">
                <div>
                  <p className="text-gray-500 mb-1">原文:</p>
                  <div className="p-2 rounded bg-red-50 dark:bg-red-900/20 text-red-700 dark:text-red-300 whitespace-pre-wrap">
                    {issue.original}
                  </div>
                </div>
                <div>
                  <p className="text-gray-500 mb-1">修改为:</p>
                  <div className="p-2 rounded bg-green-50 dark:bg-green-900/20 text-green-700 dark:text-green-300 whitespace-pre-wrap">
                    {issue.suggested}
                  </div>
                </div>
              </div>
            )}
            
            <div className="flex justify-end gap-2 mt-3">
              <button
                onClick={() => onApply(issue)}
                className="px-3 py-1 text-xs rounded bg-blue-600 text-white hover:bg-blue-700"
              >
                应用修改
              </button>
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
}

const ChapterChatView: React.FC<ChatViewProps> = ({ messages, loading }) => {
  if (messages.length === 0) {
    return (
      <div className="text-center py-8 text-gray-500">
        <MessageSquare size={32} className="mx-auto mb-2 opacity-30" />
        <p className="text-sm">开始与AI讨论当前章节</p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {messages.map((msg) => (
        <div
          key={msg.id}
          className={`flex ${msg.type === "user" ? "justify-end" : "justify-start"}`}
        >
          <div
            className={`max-w-[85%] rounded-lg px-3 py-2 ${
              msg.type === "user"
                ? "bg-blue-500 text-white"
                : msg.type === "system"
                ? "bg-gray-200 dark:bg-gray-700 text-xs"
                : "bg-gray-100 dark:bg-gray-800"
            }`}
          >
            {msg.role && <div className="text-xs opacity-70 mb-1">{msg.role}</div>}
            <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
            <span className="text-xs opacity-50 mt-1 block">
              {new Date(msg.timestamp).toLocaleTimeString()}
            </span>
          </div>
        </div>
      ))}
      {loading && (
        <div className="flex justify-start">
          <div className="bg-gray-100 dark:bg-gray-800 rounded-lg px-3 py-2">
            <div className="flex items-center gap-1">
              <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" />
              <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce [animation-delay:0.2s]" />
              <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce [animation-delay:0.4s]" />
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

const TeamChatView: React.FC<ChatViewProps> = ({ messages, loading }) => {
  if (messages.length === 0) {
    return (
      <div className="text-center py-8 text-gray-500">
        <MessageSquare size={32} className="mx-auto mb-2 opacity-30" />
        <p className="text-sm">团队对话空间</p>
        <p className="text-xs mt-1">与团队成员和AI协作讨论</p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {messages.map((msg) => (
        <div
          key={msg.id}
          className={`flex ${msg.type === "user" ? "justify-end" : "justify-start"}`}
        >
          <div
            className={`max-w-[85%] rounded-lg px-3 py-2 ${
              msg.type === "user"
                ? "bg-blue-500 text-white"
                : msg.type === "system"
                ? "bg-gray-200 dark:bg-gray-700 text-xs"
                : "bg-gray-100 dark:bg-gray-800"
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
          <div className="bg-gray-100 dark:bg-gray-800 rounded-lg px-3 py-2">
            <div className="flex items-center gap-1">
              <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" />
              <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce [animation-delay:0.2s]" />
              <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce [animation-delay:0.4s]" />
            </div>
          </div>
        </div>
      )}
    </div>
  );
};