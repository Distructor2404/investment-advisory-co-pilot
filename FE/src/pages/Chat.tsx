import { useState, useCallback, useEffect, useRef } from "react";
import type { User, ChatThread } from "../types";
import { useChat } from "../hooks/useChat";
import { fetchThreads, fetchMessages, deleteThread } from "../api";
import MessageBubble from "../components/MessageBubble";
import ChatInput from "../components/ChatInput";

function getInitials(name: string) {
  return name
    .split(" ")
    .map((w) => w[0])
    .join("")
    .toUpperCase();
}

export default function Chat({
  user,
  onLogout,
}: {
  user: User;
  onLogout: () => void;
}) {
  const [threadId, setThreadId] = useState<string>(() => crypto.randomUUID());
  const [threads, setThreads] = useState<ChatThread[]>([]);
  const [activeThreadId, setActiveThreadId] = useState<string | null>(null);

  const { messages, isStreaming, sendMessage, clearMessages, loadMessages } =
    useChat(user.client_id, threadId);

  const bottomRef = useRef<HTMLDivElement>(null);

  // Load threads on mount
  useEffect(() => {
    fetchThreads(user.client_id).then(setThreads);
  }, [user.client_id]);

  // Auto-scroll
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  // Refresh thread list after a message is sent (when streaming ends)
  const prevStreaming = useRef(isStreaming);
  useEffect(() => {
    if (prevStreaming.current && !isStreaming) {
      fetchThreads(user.client_id).then(setThreads);
    }
    prevStreaming.current = isStreaming;
  }, [isStreaming, user.client_id]);

  const handleNewChat = useCallback(() => {
    clearMessages();
    const newId = crypto.randomUUID();
    setThreadId(newId);
    setActiveThreadId(null);
  }, [clearMessages]);

  const handleSelectThread = useCallback(
    async (thread: ChatThread) => {
      if (isStreaming) return;
      // The backend thread id is "{client_id}_{thread_id}", strip the prefix
      const rawThreadId = thread.id.startsWith(user.client_id + "_")
        ? thread.id.slice(user.client_id.length + 1)
        : thread.id;

      setThreadId(rawThreadId);
      setActiveThreadId(thread.id);

      const msgs = await fetchMessages(thread.id);
      loadMessages(msgs);
    },
    [user.client_id, isStreaming, loadMessages]
  );

  const handleDeleteThread = useCallback(
    async (e: React.MouseEvent, thread: ChatThread) => {
      e.stopPropagation();
      const ok = await deleteThread(thread.id, user.client_id);
      if (ok) {
        setThreads((prev) => prev.filter((t) => t.id !== thread.id));
        if (activeThreadId === thread.id) {
          handleNewChat();
        }
      }
    },
    [user.client_id, activeThreadId, handleNewChat]
  );

  const fullThreadId = `${user.client_id}_${threadId}`;

  return (
    <div className="h-screen flex">
      {/* Sidebar */}
      <aside className="w-64 flex-shrink-0 bg-slate-900 border-r border-slate-800 flex flex-col">
        {/* Brand */}
        <div className="p-4 border-b border-slate-800">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-indigo-500 to-blue-600 flex items-center justify-center">
              <svg
                className="w-4 h-4 text-white"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
                strokeWidth={2}
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d="M3 13.125C3 12.504 3.504 12 4.125 12h2.25c.621 0 1.125.504 1.125 1.125v6.75C7.5 20.496 6.996 21 6.375 21h-2.25A1.125 1.125 0 0 1 3 19.875v-6.75ZM9.75 8.625c0-.621.504-1.125 1.125-1.125h2.25c.621 0 1.125.504 1.125 1.125v11.25c0 .621-.504 1.125-1.125 1.125h-2.25a1.125 1.125 0 0 1-1.125-1.125V8.625ZM16.5 4.125c0-.621.504-1.125 1.125-1.125h2.25C20.496 3 21 3.504 21 4.125v15.75c0 .621-.504 1.125-1.125 1.125h-2.25a1.125 1.125 0 0 1-1.125-1.125V4.125Z"
                />
              </svg>
            </div>
            <span className="text-sm font-semibold text-white">
              Advisory Co-Pilot
            </span>
          </div>
        </div>

        {/* New Chat */}
        <div className="p-3">
          <button
            onClick={handleNewChat}
            className="w-full flex items-center gap-2 px-3 py-2.5 rounded-lg border border-slate-700 hover:bg-slate-800 text-slate-300 hover:text-white text-sm transition-colors cursor-pointer"
          >
            <svg
              className="w-4 h-4"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth={2}
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M12 4.5v15m7.5-7.5h-15"
              />
            </svg>
            New Chat
          </button>
        </div>

        {/* Thread History */}
        <div className="flex-1 overflow-y-auto px-2 pb-2">
          {threads.length > 0 && (
            <p className="text-[10px] uppercase tracking-wider text-slate-500 px-2 py-1.5">
              Recent chats
            </p>
          )}
          {threads.map((t) => (
            <button
              key={t.id}
              onClick={() => handleSelectThread(t)}
              className={`w-full group flex items-center gap-2 px-3 py-2 rounded-lg text-left text-sm transition-colors cursor-pointer mb-0.5 ${
                fullThreadId === t.id
                  ? "bg-slate-800 text-white"
                  : "text-slate-400 hover:bg-slate-800/50 hover:text-slate-200"
              }`}
            >
              <svg
                className="w-3.5 h-3.5 flex-shrink-0 text-slate-500"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
                strokeWidth={1.5}
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d="M7.5 8.25h9m-9 3H12m-9.75 1.51c0 1.6 1.123 2.994 2.707 3.227 1.129.166 2.27.293 3.423.379.35.026.67.21.865.501L12 21l2.755-4.133a1.14 1.14 0 0 1 .865-.501 48.172 48.172 0 0 0 3.423-.379c1.584-.233 2.707-1.626 2.707-3.228V6.741c0-1.602-1.123-2.995-2.707-3.228A48.394 48.394 0 0 0 12 3c-2.392 0-4.744.175-7.043.513C3.373 3.746 2.25 5.14 2.25 6.741v6.018Z"
                />
              </svg>
              <span className="truncate flex-1">{t.title || "Untitled"}</span>
              <svg
                onClick={(e) => handleDeleteThread(e, t)}
                className="w-3.5 h-3.5 flex-shrink-0 text-slate-600 hover:text-red-400 opacity-0 group-hover:opacity-100 transition-opacity cursor-pointer"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
                strokeWidth={1.5}
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d="m14.74 9-.346 9m-4.788 0L9.26 9m9.968-3.21c.342.052.682.107 1.022.166m-1.022-.165L18.16 19.673a2.25 2.25 0 0 1-2.244 2.077H8.084a2.25 2.25 0 0 1-2.244-2.077L4.772 5.79m14.456 0a48.108 48.108 0 0 0-3.478-.397m-12 .562c.34-.059.68-.114 1.022-.165m0 0a48.11 48.11 0 0 1 3.478-.397m7.5 0v-.916c0-1.18-.91-2.164-2.09-2.201a51.964 51.964 0 0 0-3.32 0c-1.18.037-2.09 1.022-2.09 2.201v.916m7.5 0a48.667 48.667 0 0 0-7.5 0"
                />
              </svg>
            </button>
          ))}
        </div>

        {/* User Info */}
        <div className="p-4 border-t border-slate-800">
          <div className="flex items-center gap-3 mb-3">
            <div className="w-9 h-9 rounded-full bg-gradient-to-br from-indigo-500 to-blue-600 flex items-center justify-center text-white text-xs font-semibold">
              {getInitials(user.name)}
            </div>
            <div className="min-w-0">
              <p className="text-sm text-white font-medium truncate">
                {user.name}
              </p>
              <p className="text-xs text-slate-500 font-mono">
                {user.client_id}
              </p>
            </div>
          </div>
          <button
            onClick={onLogout}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg text-slate-400 hover:text-red-400 hover:bg-slate-800 text-sm transition-colors cursor-pointer"
          >
            <svg
              className="w-4 h-4"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth={2}
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M15.75 9V5.25A2.25 2.25 0 0 0 13.5 3h-6a2.25 2.25 0 0 0-2.25 2.25v13.5A2.25 2.25 0 0 0 7.5 21h6a2.25 2.25 0 0 0 2.25-2.25V15m3 0 3-3m0 0-3-3m3 3H9"
              />
            </svg>
            Logout
          </button>
        </div>
      </aside>

      {/* Main Chat Area */}
      <main className="flex-1 flex flex-col min-w-0 bg-slate-950">
        {/* Messages */}
        <div className="flex-1 overflow-y-auto">
          {messages.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-slate-500 px-4">
              <div className="w-16 h-16 rounded-2xl bg-slate-800/50 flex items-center justify-center mb-4">
                <svg
                  className="w-8 h-8 text-slate-600"
                  fill="none"
                  viewBox="0 0 24 24"
                  stroke="currentColor"
                  strokeWidth={1.5}
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    d="M7.5 8.25h9m-9 3H12m-9.75 1.51c0 1.6 1.123 2.994 2.707 3.227 1.129.166 2.27.293 3.423.379.35.026.67.21.865.501L12 21l2.755-4.133a1.14 1.14 0 0 1 .865-.501 48.172 48.172 0 0 0 3.423-.379c1.584-.233 2.707-1.626 2.707-3.228V6.741c0-1.602-1.123-2.995-2.707-3.228A48.394 48.394 0 0 0 12 3c-2.392 0-4.744.175-7.043.513C3.373 3.746 2.25 5.14 2.25 6.741v6.018Z"
                  />
                </svg>
              </div>
              <p className="text-lg font-medium text-slate-400">
                Start a conversation
              </p>
              <p className="text-sm mt-1 text-slate-600">
                Ask about your investments, portfolio, or market insights.
              </p>
            </div>
          ) : (
            <div className="max-w-3xl mx-auto px-4 py-6 space-y-1">
              {messages.map((msg) => (
                <MessageBubble
                  key={msg.id}
                  message={msg}
                  isStreaming={
                    isStreaming &&
                    msg.role === "assistant" &&
                    msg.id === messages[messages.length - 1]?.id
                  }
                />
              ))}
              <div ref={bottomRef} />
            </div>
          )}
        </div>

        {/* Input */}
        <div className="border-t border-slate-800/50 bg-slate-950">
          <div className="max-w-3xl mx-auto px-4 py-4">
            <ChatInput onSend={sendMessage} disabled={isStreaming} />
          </div>
        </div>
      </main>
    </div>
  );
}
