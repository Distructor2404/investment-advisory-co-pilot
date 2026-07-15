export interface User {
  name: string;
  client_id: string;
}

export interface AgentStep {
  agent: string;
  phase: "working" | "done";
}

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  steps?: AgentStep[];
  synthesizing?: boolean;
}

export const AGENT_META: Record<string, { label: string; emoji: string }> = {
  portfolio: { label: "Portfolio", emoji: "📊" },
  market: { label: "Market Research", emoji: "🔍" },
  securities: { label: "Securities", emoji: "📈" },
  risk: { label: "Risk", emoji: "⚖️" },
  performance: { label: "Performance", emoji: "💹" },
};

export interface ChatThread {
  id: string;
  client_id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export const USERS: User[] = [
  { name: "Rajesh Sharma", client_id: "CLT-001" },
  { name: "Priya Mehta", client_id: "CLT-002" },
  { name: "Arjun Reddy", client_id: "CLT-003" },
  { name: "Sneha Kapoor", client_id: "CLT-004" },
  { name: "Amit Patel", client_id: "CLT-005" },
  { name: "Neha Verma", client_id: "CLT-006" },
  { name: "Vikram Singh", client_id: "CLT-007" },
  { name: "Ananya Iyer", client_id: "CLT-008" },
  { name: "Rohan Desai", client_id: "CLT-009" },
  { name: "Kavya Nair", client_id: "CLT-010" },
];
