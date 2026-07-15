import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { Message } from "../types";
import { AGENT_META } from "../types";

function AgentSteps({ message, isStreaming }: { message: Message; isStreaming: boolean }) {
  const steps = message.steps ?? [];
  if (steps.length === 0 && !message.synthesizing) return null;

  return (
    <div className="flex flex-wrap gap-1.5 mb-2">
      {steps.map((s, i) => {
        const meta = AGENT_META[s.agent] ?? { label: s.agent, emoji: "🤖" };
        const working = s.phase === "working";
        return (
          <span
            key={`${s.agent}-${i}`}
            className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[11px] border ${
              working
                ? "border-indigo-500/40 bg-indigo-500/10 text-indigo-300"
                : "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
            }`}
          >
            <span>{meta.emoji}</span>
            <span>{meta.label}</span>
            {working ? (
              <span className="w-2.5 h-2.5 border-[1.5px] border-indigo-400/40 border-t-indigo-300 rounded-full animate-spin" />
            ) : (
              <span>✓</span>
            )}
          </span>
        );
      })}
      {message.synthesizing && !message.content && isStreaming && (
        <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[11px] border border-slate-600 bg-slate-700/30 text-slate-300">
          <span>✍️</span>
          <span>Composing answer</span>
          <span className="w-2.5 h-2.5 border-[1.5px] border-slate-500 border-t-slate-300 rounded-full animate-spin" />
        </span>
      )}
    </div>
  );
}

export default function MessageBubble({
  message,
  isStreaming,
}: {
  message: Message;
  isStreaming: boolean;
}) {
  const isUser = message.role === "user";

  return (
    <div className={`flex gap-3 py-3 ${isUser ? "justify-end" : "justify-start"}`}>
      {!isUser && (
        <div className="flex-shrink-0 w-8 h-8 rounded-full bg-gradient-to-br from-slate-600 to-slate-700 flex items-center justify-center mt-0.5">
          <svg className="w-4 h-4 text-slate-300" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M9.813 15.904 9 18.75l-.813-2.846a4.5 4.5 0 0 0-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 0 0 3.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 0 0 3.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 0 0-3.09 3.09ZM18.259 8.715 18 9.75l-.259-1.035a3.375 3.375 0 0 0-2.455-2.456L14.25 6l1.036-.259a3.375 3.375 0 0 0 2.455-2.456L18 2.25l.259 1.035a3.375 3.375 0 0 0 2.455 2.456L21.75 6l-1.036.259a3.375 3.375 0 0 0-2.455 2.456Z" />
          </svg>
        </div>
      )}

      <div
        className={`text-sm leading-relaxed ${
          isUser
            ? "max-w-[75%] rounded-2xl px-4 py-2.5 bg-indigo-600 text-white rounded-br-md"
            : "max-w-full min-w-0 flex-1 text-slate-200"
        }`}
      >
        {isUser ? (
          <p className="whitespace-pre-wrap">{message.content}</p>
        ) : (
          <>
            <AgentSteps message={message} isStreaming={isStreaming} />
            {message.content ? (
              <div className="prose prose-invert prose-sm max-w-none prose-p:my-1 prose-headings:my-2 prose-ul:my-1 prose-ol:my-1 prose-li:my-0.5 prose-pre:my-2 prose-pre:bg-slate-900 prose-pre:border prose-pre:border-slate-700 prose-code:text-indigo-300 prose-code:before:content-none prose-code:after:content-none prose-th:border prose-th:border-slate-600 prose-th:bg-slate-900 prose-th:px-3 prose-th:py-1.5 prose-th:text-left prose-th:font-semibold prose-td:border prose-td:border-slate-700 prose-td:px-3 prose-td:py-1.5">
                <Markdown
                  remarkPlugins={[remarkGfm]}
                  components={{
                    table: ({ children }) => (
                      <div className="overflow-x-auto my-2">
                        <table className="w-full border-collapse">{children}</table>
                      </div>
                    ),
                  }}
                >
                  {message.content}
                </Markdown>
              </div>
            ) : isStreaming && (message.steps?.length ?? 0) === 0 && !message.synthesizing ? (
              <div className="flex items-center gap-1.5 py-1">
                <span className="w-1.5 h-1.5 bg-slate-400 rounded-full animate-bounce [animation-delay:0ms]" />
                <span className="w-1.5 h-1.5 bg-slate-400 rounded-full animate-bounce [animation-delay:150ms]" />
                <span className="w-1.5 h-1.5 bg-slate-400 rounded-full animate-bounce [animation-delay:300ms]" />
              </div>
            ) : null}
          </>
        )}

        {isStreaming && message.content && (
          <span className="inline-block w-1.5 h-4 bg-indigo-400 rounded-sm ml-0.5 animate-pulse align-text-bottom" />
        )}
      </div>

      {isUser && (
        <div className="flex-shrink-0 w-8 h-8 rounded-full bg-gradient-to-br from-indigo-500 to-blue-600 flex items-center justify-center mt-0.5">
          <svg className="w-4 h-4 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M15.75 6a3.75 3.75 0 1 1-7.5 0 3.75 3.75 0 0 1 7.5 0ZM4.501 20.118a7.5 7.5 0 0 1 14.998 0A17.933 17.933 0 0 1 12 21.75c-2.676 0-5.216-.584-7.499-1.632Z" />
          </svg>
        </div>
      )}
    </div>
  );
}
