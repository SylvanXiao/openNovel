"use client";

import React, { useState } from "react";
import { Button } from "@/components/ui/Button";
import { ChapterChatTab } from "./ChapterChatTab";
import { TeamChatTab } from "./TeamChatTab";
import { MessageCircle, BookOpen, Users, PanelLeftClose } from "lucide-react";

export interface ChatMessage {
  id: string;
  type: "user" | "assistant" | "system";
  role?: string;
  content: string;
  timestamp: number;
  chapterId?: string;
  annotations?: ChatAnnotation[];
}

export interface ChatAnnotation {
  id: string;
  type: "suggestion" | "question" | "reference";
  start: number;
  end: number;
  content: string;
  resolved?: boolean;
}

type TabType = "chapter" | "team";

interface ChatPanelProps {
  chapterId?: string;
  messages: ChatMessage[];
  onSendMessage: (content: string, chapterId?: string) => void;
  onApplyAnnotation?: (messageId: string, annotationId: string) => void;
  onIgnoreAnnotation?: (messageId: string, annotationId: string) => void;
  loading?: boolean;
  collapsed?: boolean;
  onToggleCollapse?: () => void;
}

export const ChatPanel: React.FC<ChatPanelProps> = ({
  chapterId,
  messages,
  onSendMessage,
  onApplyAnnotation,
  onIgnoreAnnotation,
  loading,
  collapsed,
  onToggleCollapse,
}) => {
  const [activeTab, setActiveTab] = useState<TabType>("chapter");

  if (collapsed) {
    return (
      <div className="w-10 h-full border-l border-[var(--border)] flex flex-col items-center py-4 bg-[var(--muted)]">
        <Button
          variant="ghost"
          size="sm"
          onClick={onToggleCollapse}
          className="mb-4"
          title="展开对话"
        >
          <MessageCircle size={18} />
        </Button>
        <div className="flex flex-col gap-4">
          <Button
            variant={activeTab === "chapter" ? "secondary" : "ghost"}
            size="sm"
            onClick={() => {
              setActiveTab("chapter");
              onToggleCollapse?.();
            }}
            title="章节对话"
          >
            <BookOpen size={18} />
          </Button>
          <Button
            variant={activeTab === "team" ? "secondary" : "ghost"}
            size="sm"
            onClick={() => {
              setActiveTab("team");
              onToggleCollapse?.();
            }}
            title="团队对话"
          >
            <Users size={18} />
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="w-80 h-full border-l border-[var(--border)] flex flex-col bg-[var(--muted)]">
      <div className="flex items-center justify-between px-4 py-2 border-b border-[var(--border)]">
        <div className="flex">
          <button
            onClick={() => setActiveTab("chapter")}
            className={`px-3 py-1.5 text-sm rounded-md transition-colors flex items-center gap-1.5 ${
              activeTab === "chapter"
                ? "bg-[var(--card)] shadow-sm text-[var(--foreground)]"
                : "text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
            }`}
          >
            <BookOpen size={14} />
            章节对话
          </button>
          <button
            onClick={() => setActiveTab("team")}
            className={`px-3 py-1.5 text-sm rounded-md transition-colors flex items-center gap-1.5 ${
              activeTab === "team"
                ? "bg-[var(--card)] shadow-sm text-[var(--foreground)]"
                : "text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
            }`}
          >
            <Users size={14} />
            团队对话
          </button>
        </div>
        <Button variant="ghost" size="sm" onClick={onToggleCollapse} title="收起对话">
          <PanelLeftClose size={16} />
        </Button>
      </div>

      <div className="flex-1 overflow-hidden">
        {activeTab === "chapter" ? (
          <ChapterChatTab
            chapterId={chapterId}
            messages={messages.filter((m) => m.chapterId || !m.chapterId)}
            onSendMessage={onSendMessage}
            onApplyAnnotation={onApplyAnnotation}
            onIgnoreAnnotation={onIgnoreAnnotation}
            loading={loading && activeTab === "chapter"}
          />
        ) : (
          <TeamChatTab
            messages={messages.filter((m) => !m.chapterId)}
            onSendMessage={(content) => onSendMessage(content)}
            loading={loading && activeTab === "team"}
          />
        )}
      </div>
    </div>
  );
};