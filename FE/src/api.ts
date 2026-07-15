import type { ChatThread, Message } from "./types";

export async function fetchThreads(clientId: string): Promise<ChatThread[]> {
  const res = await fetch(`/api/threads/${clientId}`);
  if (!res.ok) return [];
  return res.json();
}

export async function fetchMessages(threadId: string): Promise<Message[]> {
  const res = await fetch(`/api/messages/${threadId}`);
  if (!res.ok) return [];
  const data = await res.json();
  return data.map((m: { id: string; role: string; content: string }) => ({
    id: m.id,
    role: m.role as "user" | "assistant",
    content: m.content,
  }));
}

export async function deleteThread(
  threadId: string,
  clientId: string
): Promise<boolean> {
  const res = await fetch(
    `/api/threads/${threadId}?client_id=${clientId}`,
    { method: "DELETE" }
  );
  return res.ok;
}

export interface EvalCaseResult {
  case_id: number;
  client_id: string;
  category: string;
  query: string;
  expected_answer: string;
  actual_answer: string;
  passed: boolean;
  reason: string;
  elapsed_ms: number;
}

export interface EvalRunResponse {
  run_id: string;
  total: number;
  passed: number;
  failed: number;
  pass_pct: number;
  elapsed_ms: number;
  results: EvalCaseResult[];
}

export async function runEval(): Promise<EvalRunResponse> {
  const res = await fetch("/api/eval/run", { method: "POST" });
  if (!res.ok) {
    throw new Error(`Evaluation failed: ${res.status}`);
  }
  return res.json();
}

export interface EvalCaseInfo {
  case_id: number;
  client_id: string;
  category: string;
  query: string;
  expected_answer: string;
}

export interface EvalProgress {
  completed: number;
  total: number;
  passed: number;
  failed: number;
}

export interface EvalStreamHandlers {
  onCases: (cases: EvalCaseInfo[], concurrency: number) => void;
  onResult: (result: EvalCaseResult, progress: EvalProgress) => void;
  onSummary: (summary: {
    total: number;
    passed: number;
    failed: number;
    pass_pct: number;
    elapsed_ms: number;
  }) => void;
  onError: (message: string) => void;
}

export async function streamEval(
  handlers: EvalStreamHandlers,
  signal?: AbortSignal
): Promise<void> {
  const res = await fetch("/api/eval/stream", { method: "POST", signal });
  if (!res.ok || !res.body) {
    throw new Error(`Evaluation failed: ${res.status}`);
  }

  const reader = res.body.getReader();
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
      if (payload === "[DONE]") return;

      try {
        const msg = JSON.parse(payload);
        if (msg.type === "cases") handlers.onCases(msg.cases, msg.concurrency);
        else if (msg.type === "result") handlers.onResult(msg.result, msg.progress);
        else if (msg.type === "summary") handlers.onSummary(msg);
        else if (msg.type === "error") handlers.onError(msg.error);
      } catch {
        // ignore malformed chunk
      }
    }
  }
}
