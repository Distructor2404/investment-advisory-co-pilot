import { useState } from "react";
import { USERS } from "../types";
import type { User } from "../types";
import EvalModal from "../components/EvalModal";

const GRADIENTS = [
  "from-indigo-500 to-blue-600",
  "from-emerald-500 to-teal-600",
  "from-amber-500 to-orange-600",
  "from-rose-500 to-pink-600",
  "from-violet-500 to-purple-600",
  "from-cyan-500 to-sky-600",
  "from-lime-500 to-green-600",
  "from-fuchsia-500 to-pink-600",
  "from-red-500 to-orange-600",
  "from-teal-500 to-emerald-600",
];

function getInitials(name: string) {
  return name
    .split(" ")
    .map((w) => w[0])
    .join("")
    .toUpperCase();
}

export default function Login({ onLogin }: { onLogin: (u: User) => void }) {
  const [showEval, setShowEval] = useState(false);

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-slate-950 via-slate-900 to-slate-950 p-4">
      {/* Run Tests — top right */}
      <button
        onClick={() => setShowEval(true)}
        className="fixed top-4 right-4 flex items-center gap-2 px-3.5 py-2 rounded-lg bg-slate-800/70 border border-slate-700 hover:border-indigo-500/50 hover:bg-slate-800 text-slate-300 hover:text-white text-sm font-medium transition-colors cursor-pointer z-10"
      >
        <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M9.75 3.104v5.714a2.25 2.25 0 0 1-.659 1.591L5 14.5M9.75 3.104c-.251.023-.501.05-.75.082m.75-.082a24.301 24.301 0 0 1 4.5 0m0 0v5.714c0 .597.237 1.17.659 1.591L19.8 15.3M14.25 3.104c.251.023.501.05.75.082M19.8 15.3l-1.57.393A9.065 9.065 0 0 1 12 15a9.065 9.065 0 0 0-6.23-.693L5 14.5m14.8.8 1.402 1.402c1.232 1.232.65 3.318-1.067 3.611A48.309 48.309 0 0 1 12 21c-2.773 0-5.491-.235-8.135-.687-1.718-.293-2.3-2.379-1.067-3.61L5 14.5" />
        </svg>
        Run Tests
      </button>

      {showEval && <EvalModal onClose={() => setShowEval(false)} />}

      <div className="w-full max-w-lg">
        {/* Header */}
        <div className="text-center mb-10">
          <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-gradient-to-br from-indigo-500 to-blue-600 mb-5 shadow-lg shadow-indigo-500/20">
            <svg className="w-8 h-8 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M3 13.125C3 12.504 3.504 12 4.125 12h2.25c.621 0 1.125.504 1.125 1.125v6.75C7.5 20.496 6.996 21 6.375 21h-2.25A1.125 1.125 0 0 1 3 19.875v-6.75ZM9.75 8.625c0-.621.504-1.125 1.125-1.125h2.25c.621 0 1.125.504 1.125 1.125v11.25c0 .621-.504 1.125-1.125 1.125h-2.25a1.125 1.125 0 0 1-1.125-1.125V8.625ZM16.5 4.125c0-.621.504-1.125 1.125-1.125h2.25C20.496 3 21 3.504 21 4.125v15.75c0 .621-.504 1.125-1.125 1.125h-2.25a1.125 1.125 0 0 1-1.125-1.125V4.125Z" />
            </svg>
          </div>
          <h1 className="text-3xl font-bold text-white tracking-tight">
            Investment Advisory Co-Pilot
          </h1>
          <p className="mt-2 text-slate-400 text-sm">
            Select your account to continue
          </p>
        </div>

        {/* User Cards */}
        <div className="space-y-3">
          {USERS.map((user, i) => (
            <button
              key={user.client_id}
              onClick={() => onLogin(user)}
              className="w-full group flex items-center gap-4 p-4 rounded-xl bg-slate-800/60 border border-slate-700/50 hover:border-indigo-500/50 hover:bg-slate-800 transition-all duration-200 text-left cursor-pointer"
            >
              <div
                className={`flex-shrink-0 w-12 h-12 rounded-full bg-gradient-to-br ${GRADIENTS[i % GRADIENTS.length]} flex items-center justify-center text-white font-semibold text-sm shadow-lg`}
              >
                {getInitials(user.name)}
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-white font-medium group-hover:text-indigo-300 transition-colors">
                  {user.name}
                </p>
                <p className="text-slate-500 text-xs font-mono mt-0.5">
                  {user.client_id}
                </p>
              </div>
              <svg
                className="w-5 h-5 text-slate-600 group-hover:text-indigo-400 transition-colors"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
                strokeWidth={2}
              >
                <path strokeLinecap="round" strokeLinejoin="round" d="M8.25 4.5l7.5 7.5-7.5 7.5" />
              </svg>
            </button>
          ))}
        </div>

        <p className="text-center text-slate-600 text-xs mt-8">
          Powered by AI Advisory Engine
        </p>
      </div>
    </div>
  );
}
