"use client";

import React, { useState, useRef, useEffect } from "react";
import { Button } from "@/components/ui/Button";
import type { ChatMessage } from "./ChatPanel";

interface TeamChatTabProps {
  messages: ChatMessage[];
  onSendMessage: (content: string) => void;
  loading?: boolean;
}

export const TeamChatTab: React.FC<TeamChatTabProps> = ({
  messages,
  onSendMessage,
  loading,
}) => {
  const [input, setInput] = useState("");
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSend = () => {
    if (!input.trim() || loading) return;
    onSendMessage(input.trim());
    setInput("");
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const getRoleBadgeColor = (role?: string) => {
    switch (role) {
      case "author":
        return "bg-purple-100 dark:bg-purple-900/30 text-purple-700 dark:text-purple-300";
      case "editor":
        return "bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-300";
      case "ai":
        return "bg-[color-mix(in_srgb,var(--primary)_14%,transparent)] text-blue-700 dark:text-blue-300";
      default:
        return "bg-[var(--muted)] text-[var(--foreground)]";
    }
  };

  return (
    <div className="flex flex-col h-full">
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-center text-[var(--muted-foreground)]">
            <div className="mb-4 text-4xl">👥</div>
            <p className="text-sm">团队对话空间</p>
            <p className="text-xs mt-1">与团队成员和AI协作讨论</p>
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
                {message.role && (
                  <div className="flex items-center gap-1 mb-1">
                    <span
                      className={`text-xs px-1.5 py-0.5 rounded ${getRoleBadgeColor(
                        message.role
                      )}`}
                    >
                      {message.role === "ai" ? "🤖" : ""}
                      {message.role === "author" ? "✍️" : ""}
                      {message.role === "editor" ? "📝" : ""}
                    </span>
                  </div>
                )}
                <p className="text-sm whitespace-pre-wrap">{message.content}</p>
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
            placeholder="输入团队消息... (Enter发送, Shift+Enter换行)"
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