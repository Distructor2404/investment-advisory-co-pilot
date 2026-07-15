import { useState, useCallback, useRef } from "react";
import type { Message } from "../types";

export function useChat(clientId: string, threadId: string) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const timerRef = useRef<number | null>(null);

  const loadMessages = useCallback((msgs: Message[]) => {
    setMessages(msgs);
  }, []);

  const sendMessage = useCallback(
    async (text: string) => {
      if (!text.trim() || isStreaming) return;

      const userMsg: Message = {
        id: crypto.randomUUID(),
        role: "user",
        content: text.trim(),
      };

      const assistantId = crypto.randomUUID();
      setMessages((prev) => [
        ...prev,
        userMsg,
        { id: assistantId, role: "assistant", content: "" },
      ]);
      setIsStreaming(true);

      const controller = new AbortController();
      abortRef.current = controller;

      // Typewriter smoothing: tokens are appended to `pending`; a timer reveals
      // them progressively. This gives a word-by-word feel even when the LLM
      // gateway delivers the whole response in one buffered burst.
      let pending = "";
      let shown = "";
      let streamDone = false;

      const stopTimer = () => {
        if (timerRef.current !== null) {
          clearTimeout(timerRef.current);
          timerRef.current = null;
        }
      };

      const tick = () => {
        if (pending.length > 0) {
          // Reveal faster when a lot is buffered, slower for a trickle.
          const n = Math.max(2, Math.ceil(pending.length / 40));
          shown += pending.slice(0, n);
          pending = pending.slice(n);
          setMessages((prev) =>
            prev.map((m) => (m.id === assistantId ? { ...m, content: shown } : m))
          );
        }
        if (streamDone && pending.length === 0) {
          stopTimer();
          setIsStreaming(false);
          abortRef.current = null;
          return;
        }
        timerRef.current = window.setTimeout(tick, 16);
      };
      timerRef.current = window.setTimeout(tick, 16);

      try {
        const res = await fetch("/api/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            message: text.trim(),
            client_id: clientId,
            thread_id: threadId,
          }),
          signal: controller.signal,
        });

        if (!res.ok) {
          throw new Error(`Server error: ${res.status}`);
        }

        const reader = res.body?.getReader();
        if (!reader) throw new Error("No response stream");

        const decoder = new TextDecoder();
        let buffer = "";

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split("\n");
          buffer = lines.pop() ?? "";

          for (const line of lines) {
            const trimmed = line.trim();
            if (!trimmed.startsWith("data: ")) continue;

            const payload = trimmed.slice(6);
            if (payload === "[DONE]") break;

            try {
              const parsed = JSON.parse(payload);
              if (parsed.content) {
                pending += parsed.content;
              } else if (parsed.status === "working" && parsed.agent) {
                const agent = parsed.agent as string;
                setMessages((prev) =>
                  prev.map((m) => {
                    if (m.id !== assistantId) return m;
                    const steps = m.steps ? [...m.steps] : [];
                    if (!steps.some((s) => s.agent === agent && s.phase === "working")) {
                      steps.push({ agent, phase: "working" });
                    }
                    return { ...m, steps };
                  })
                );
              } else if (parsed.status === "done" && parsed.agent) {
                const agent = parsed.agent as string;
                setMessages((prev) =>
                  prev.map((m) => {
                    if (m.id !== assistantId) return m;
                    const steps = (m.steps ?? []).map((s) =>
                      s.agent === agent ? { ...s, phase: "done" as const } : s
                    );
                    return { ...m, steps };
                  })
                );
              } else if (parsed.status === "synthesizing") {
                setMessages((prev) =>
                  prev.map((m) =>
                    m.id === assistantId ? { ...m, synthesizing: true } : m
                  )
                );
              }
            } catch {
              // skip malformed chunks
            }
          }
        }
      } catch (err: unknown) {
        if (err instanceof Error && err.name === "AbortError") {
          streamDone = true;
          return;
        }
        const errorText =
          err instanceof Error ? err.message : "Something went wrong";
        if (shown.length === 0 && pending.length === 0) {
          pending = `Error: ${errorText}. Please try again.`;
        }
      } finally {
        streamDone = true;
      }
    },
    [clientId, threadId, isStreaming]
  );

  const clearMessages = useCallback(() => {
    if (abortRef.current) abortRef.current.abort();
    if (timerRef.current !== null) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    setMessages([]);
    setIsStreaming(false);
  }, []);

  return { messages, isStreaming, sendMessage, clearMessages, loadMessages };
}
