"use client";

import React, { useState, useRef, useEffect } from "react";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import type { ChatMessage, ChatAnnotation } from "./ChatPanel";

interface ChapterChatTabProps {
  chapterId?: string;
  messages: ChatMessage[];
  onSendMessage: (content: string, chapterId?: string) => void;
  onApplyAnnotation?: (messageId: string, annotationId: string) => void;
  onIgnoreAnnotation?: (messageId: string, annotationId: string) => void;
  loading?: boolean;
}

export const ChapterChatTab: React.FC<ChapterChatTabProps> = ({
  chapterId,
  messages,
  onSendMessage,
  onApplyAnnotation,
  onIgnoreAnnotation,
  loading,
}) => {
  const [input, setInput] = useState("");
  const [mentionedChapterId, setMentionedChapterId] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSend = () => {
    if (!input.trim() || loading) return;
    onSendMessage(input.trim(), mentionedChapterId || chapterId);
    setInput("");
    setMentionedChapterId(null);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleSuggestionClick = (type: "suggest" | "question" | "reference") => {
    const templates = {
      suggest: "请帮我优化这段内容：",
      question: "关于这段内容，我有一个问题：",
      reference: "请参考以下章节：",
    };
    setInput(templates[type]);
    textareaRef.current?.focus();
  };

  const renderMessageContent = (message: ChatMessage) => {
    if (!message.annotations || message.annotations.length === 0) {
      return <p className="text-sm whitespace-pre-wrap">{message.content}</p>;
    }

    const sortedAnnotations = [...message.annotations].sort((a, b) => a.start - b.start);
    const parts: React.ReactNode[] = [];
    let lastIndex = 0;

    sortedAnnotations.forEach((annotation, idx) => {
      if (annotation.start > lastIndex) {
        parts.push(
          <span key={`text-${idx}`}>
            {message.content.slice(lastIndex, annotation.start)}
          </span>
        );
      }

      parts.push(
        <span
          key={`ann-${annotation.id}`}
          className={`inline-flex items-center gap-1 mx-0.5 px-1.5 py-0.5 rounded text-xs cursor-pointer transition-colors ${
            annotation.resolved
              ? "bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-300 line-through"
              : "bg-[color-mix(in_srgb,var(--primary)_14%,transparent)] text-blue-700 dark:text-blue-300 hover:bg-blue-200 dark:hover:bg-blue-900/50"
          }`}
          title={annotation.content}
          onClick={() => {
            if (!annotation.resolved) {
              onApplyAnnotation?.(message.id, annotation.id);
            }
          }}
        >
          {annotation.type === "suggestion" && "💡"}
          {annotation.type === "question" && "❓"}
          {annotation.type === "reference" && "📎"}
          {!annotation.resolved && (
            <button
              onClick={(e) => {
                e.stopPropagation();
                onIgnoreAnnotation?.(message.id, annotation.id);
              }}
              className="hover:text-red-500 ml-1"
            >
              ×
            </button>
          )}
          <span>{message.content.slice(annotation.start, annotation.end)}</span>
        </span>
      );

      lastIndex = annotation.end;
    });

    if (lastIndex < message.content.length) {
      parts.push(
        <span key="text-last">{message.content.slice(lastIndex)}</span>
      );
    }

    return <p className="text-sm whitespace-pre-wrap">{parts}</p>;
  };

  return (
    <div className="flex flex-col h-full">
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-center text-[var(--muted-foreground)]">
            <div className="mb-4 text-4xl">📖</div>
            <p className="text-sm mb-4">开始与AI讨论当前章节</p>
            <div className="flex flex-wrap gap-2 justify-center">
              <Button
                size="sm"
                variant="secondary"
                onClick={() => handleSuggestionClick("suggest")}
              >
                💡 优化建议
              </Button>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => handleSuggestionClick("question")}
              >
                ❓ 提问
              </Button>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => handleSuggestionClick("reference")}
              >
                📎 参考
              </Button>
            </div>
          </div>
        ) : (
          messages.map((message) => (
            <div
              key={message.id}
              className={`flex ${
                message.type === "user" ? "justify-end" : "justify-start"
              }`}
            >
              <div
                className={`max-w-[85%] rounded-lg px-3 py-2 ${
                  message.type === "user"
                    ? "bg-[var(--primary)] text-[var(--primary-foreground)]"
                    : message.type === "system"
                    ? "bg-[var(--muted)] text-gray-600 dark:text-[var(--muted-foreground)] text-xs"
                    : "bg-white dark:bg-gray-700 shadow-sm"
                }`}
              >
                <div className="flex items-center gap-1 mb-1">
                  {message.role && (
                    <span className="text-xs opacity-70">{message.role}</span>
                  )}
                </div>
                {renderMessageContent(message)}
                <span className="text-xs opacity-50 mt-1 block">
                  {new Date(message.timestamp).toLocaleTimeString()}
                </span>
              </div>
            </div>
          ))
        )}
        {loading && (
          <div className="flex justify-start">
            <div className="bg-white dark:bg-gray-700 rounded-lg px-3 py-2 shadow-sm">
              <div className="flex items-center gap-2 text-[var(--muted-foreground)]">
                <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" />
                <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce [animation-delay:0.2s]" />
                <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce [animation-delay:0.4s]" />
              </div>
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      <div className="p-4 border-t border-[var(--border)]">
        <div className="flex gap-2">
          <textarea
            ref={textareaRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="输入消息... (Enter发送, Shift+Enter换行)"
            className="flex-1 resize-none rounded-md border border-[var(--border)] bg-white dark:bg-gray-700 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[var(--ring)]"
            rows={2}
          />
          <Button onClick={handleSend} disabled={!input.trim() || loading}>
            发送
          </Button>
        </div>
      </div>
    </div>
  );
};