import { useEffect, useRef, useState } from "react";
import { streamEval } from "../api";
import type { EvalCaseInfo, EvalCaseResult } from "../api";

type CaseStatus = "pending" | "running" | "pass" | "fail";

interface Row {
  case_id: number;
  client_id: string;
  category: string;
  query: string;
  expected_answer: string;
  status: CaseStatus;
  actual_answer?: string;
  reason?: string;
  elapsed_ms?: number;
}

interface Summary {
  total: number;
  passed: number;
  failed: number;
  pass_pct: number;
  elapsed_ms: number;
}

export default function EvalModal({ onClose }: { onClose: () => void }) {
  const [rows, setRows] = useState<Row[]>([]);
  const [concurrency, setConcurrency] = useState(5);
  const [progress, setProgress] = useState({ completed: 0, total: 0, passed: 0, failed: 0 });
  const [summary, setSummary] = useState<Summary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<"all" | "pass" | "fail">("all");
  const started = useRef(false);
  const alive = useRef(true);

  useEffect(() => {
    alive.current = true;
    if (started.current) return;
    started.current = true;

    streamEval({
      onCases: (cases: EvalCaseInfo[], conc: number) => {
        if (!alive.current) return;
        setConcurrency(conc);
        setProgress((p) => ({ ...p, total: cases.length }));
        setRows(
          cases.map((c, i) => ({
            case_id: c.case_id,
            client_id: c.client_id,
            category: c.category,
            query: c.query,
            expected_answer: c.expected_answer,
            status: (i < conc ? "running" : "pending") as CaseStatus,
          }))
        );
      },
      onResult: (result: EvalCaseResult, prog) => {
        if (!alive.current) return;
        setProgress(prog);
        setRows((prev) => {
          const next = prev.map((r) =>
            r.case_id === result.case_id
              ? {
                  ...r,
                  status: (result.passed ? "pass" : "fail") as CaseStatus,
                  actual_answer: result.actual_answer,
                  reason: result.reason,
                  elapsed_ms: result.elapsed_ms,
                }
              : r
          );
          // Promote the next pending case to "running".
          const runningCount = next.filter((r) => r.status === "running").length;
          if (runningCount < concurrency) {
            const idx = next.findIndex((r) => r.status === "pending");
            if (idx !== -1) next[idx] = { ...next[idx], status: "running" };
          }
          return next;
        });
      },
      onSummary: (s) => {
        if (alive.current) setSummary(s);
      },
      onError: (msg) => {
        if (alive.current) setError(msg);
      },
    }).catch((e) => {
      if (alive.current && e instanceof Error) setError(e.message);
    });

    return () => {
      alive.current = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const filtered = rows.filter((r) =>
    filter === "all" ? true : filter === "pass" ? r.status === "pass" : r.status === "fail"
  );

  const pct = summary
    ? summary.pass_pct
    : progress.completed > 0
    ? Math.round((progress.passed / progress.completed) * 100)
    : 0;
  const pctColor = pct >= 80 ? "text-emerald-400" : pct >= 50 ? "text-amber-400" : "text-red-400";
  const done = summary !== null;
  const progressPct = progress.total > 0 ? (progress.completed / progress.total) * 100 : 0;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4"
      onClick={onClose}
    >
      <div
        className="w-full max-w-3xl max-h-[85vh] flex flex-col rounded-2xl bg-slate-900 border border-slate-700 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-800">
          <div className="flex items-center gap-2">
            <svg className="w-5 h-5 text-indigo-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M9.75 3.104v5.714a2.25 2.25 0 0 1-.659 1.591L5 14.5M9.75 3.104c-.251.023-.501.05-.75.082m.75-.082a24.301 24.301 0 0 1 4.5 0m0 0v5.714c0 .597.237 1.17.659 1.591L19.8 15.3M14.25 3.104c.251.023.501.05.75.082M19.8 15.3l-1.57.393A9.065 9.065 0 0 1 12 15a9.065 9.065 0 0 0-6.23-.693L5 14.5m14.8.8 1.402 1.402c1.232 1.232.65 3.318-1.067 3.611A48.309 48.309 0 0 1 12 21c-2.773 0-5.491-.235-8.135-.687-1.718-.293-2.3-2.379-1.067-3.61L5 14.5" />
            </svg>
            <h2 className="text-white font-semibold">Agent Evaluation Suite</h2>
            {!done && progress.total > 0 && (
              <span className="text-xs text-slate-400 ml-1">
                running {concurrency} at a time…
              </span>
            )}
          </div>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-white transition-colors cursor-pointer"
          >
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M6 18 18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-5">
          {error && (
            <div className="py-4 mb-3 text-center rounded-xl bg-red-500/10 border border-red-500/30">
              <p className="text-red-400 font-medium">{error}</p>
              <p className="text-slate-500 text-sm mt-1">
                Make sure the backend is running on port 8000.
              </p>
            </div>
          )}

          {rows.length === 0 && !error && (
            <div className="flex flex-col items-center justify-center py-16 text-slate-400">
              <div className="w-10 h-10 border-2 border-slate-600 border-t-indigo-400 rounded-full animate-spin mb-4" />
              <p className="font-medium">Loading test cases…</p>
            </div>
          )}

          {rows.length > 0 && (
            <>
              {/* Summary cards */}
              <div className="grid grid-cols-4 gap-3 mb-4">
                <div className="rounded-xl bg-slate-800/60 border border-slate-700 p-3 text-center">
                  <p className="text-2xl font-bold text-white">
                    {progress.completed}/{progress.total}
                  </p>
                  <p className="text-xs text-slate-400 mt-0.5">Completed</p>
                </div>
                <div className="rounded-xl bg-emerald-500/10 border border-emerald-500/30 p-3 text-center">
                  <p className="text-2xl font-bold text-emerald-400">{progress.passed}</p>
                  <p className="text-xs text-slate-400 mt-0.5">Passed</p>
                </div>
                <div className="rounded-xl bg-red-500/10 border border-red-500/30 p-3 text-center">
                  <p className="text-2xl font-bold text-red-400">{progress.failed}</p>
                  <p className="text-xs text-slate-400 mt-0.5">Failed</p>
                </div>
                <div className="rounded-xl bg-slate-800/60 border border-slate-700 p-3 text-center">
                  <p className={`text-2xl font-bold ${pctColor}`}>{pct}%</p>
                  <p className="text-xs text-slate-400 mt-0.5">Pass Rate</p>
                </div>
              </div>

              {/* Progress bar (job progress) */}
              <div className="h-2 w-full rounded-full bg-slate-800 overflow-hidden mb-1">
                <div
                  className={`h-full transition-all duration-300 ${
                    done ? "bg-gradient-to-r from-emerald-500 to-teal-400" : "bg-gradient-to-r from-indigo-500 to-blue-400"
                  }`}
                  style={{ width: `${progressPct}%` }}
                />
              </div>
              <p className="text-xs text-slate-500 mb-4">
                {done
                  ? `Completed in ${(summary!.elapsed_ms / 1000).toFixed(1)}s`
                  : `Processing ${progress.completed} of ${progress.total}…`}
              </p>

              {/* Filter tabs */}
              <div className="flex gap-2 mb-3">
                {(["all", "pass", "fail"] as const).map((f) => (
                  <button
                    key={f}
                    onClick={() => setFilter(f)}
                    className={`px-3 py-1 rounded-lg text-xs font-medium transition-colors cursor-pointer ${
                      filter === f
                        ? "bg-indigo-600 text-white"
                        : "bg-slate-800 text-slate-400 hover:text-white"
                    }`}
                  >
                    {f === "all" ? "All" : f === "pass" ? "Passed" : "Failed"}
                  </button>
                ))}
              </div>

              {/* Live results list */}
              <div className="space-y-2">
                {filtered.map((r) => (
                  <div
                    key={r.case_id}
                    className={`rounded-xl border p-3 transition-colors ${
                      r.status === "pass"
                        ? "border-emerald-500/20 bg-emerald-500/5"
                        : r.status === "fail"
                        ? "border-red-500/20 bg-red-500/5"
                        : "border-slate-700/60 bg-slate-800/30"
                    }`}
                  >
                    <div className="flex items-start gap-2">
                      <StatusBadge status={r.status} />
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="text-[10px] font-mono text-slate-500">{r.client_id}</span>
                          <span className="text-[10px] uppercase tracking-wide px-1.5 py-0.5 rounded bg-slate-700/60 text-slate-400">
                            {r.category}
                          </span>
                          {r.elapsed_ms !== undefined && (
                            <span className="text-[10px] text-slate-600">
                              {(r.elapsed_ms / 1000).toFixed(1)}s
                            </span>
                          )}
                        </div>
                        <p className="text-sm text-white mt-1">{r.query}</p>
                        <p className="text-xs text-slate-400 mt-1">
                          <span className="text-slate-500">Expected:</span> {r.expected_answer}
                        </p>
                        {r.status === "fail" && (
                          <>
                            <p className="text-xs text-slate-400 mt-1">
                              <span className="text-slate-500">Actual:</span>{" "}
                              {r.actual_answer ? r.actual_answer.slice(0, 240) : "(empty response)"}
                            </p>
                            <p className="text-xs text-red-300/80 mt-1">
                              <span className="text-slate-500">Reason:</span> {r.reason}
                            </p>
                          </>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

function StatusBadge({ status }: { status: CaseStatus }) {
  if (status === "pending") {
    return (
      <span className="flex-shrink-0 mt-0.5 inline-flex items-center justify-center w-5 h-5 rounded-full bg-slate-700/40 text-slate-500 text-[11px]">
        •
      </span>
    );
  }
  if (status === "running") {
    return (
      <span className="flex-shrink-0 mt-0.5 inline-flex items-center justify-center w-5 h-5">
        <span className="w-4 h-4 border-2 border-slate-600 border-t-indigo-400 rounded-full animate-spin" />
      </span>
    );
  }
  const pass = status === "pass";
  return (
    <span
      className={`flex-shrink-0 mt-0.5 inline-flex items-center justify-center w-5 h-5 rounded-full text-[11px] font-bold ${
        pass ? "bg-emerald-500/20 text-emerald-400" : "bg-red-500/20 text-red-400"
      }`}
    >
      {pass ? "\u2713" : "\u2717"}
    </span>
  );
}
