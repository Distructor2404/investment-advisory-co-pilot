# Investment Advisory Co-Pilot — Runbook & Architecture

A multi-agent investment advisory system for **Motilal Capital**.

- **Backend (`BE/`)** — FastAPI + LangGraph multi-agent supervisor, Azure OpenAI (GPT-4.1), PostgreSQL.
- **Frontend (`FE/`)** — React + TypeScript + Vite + Tailwind chat UI with a login page and an evaluation suite.

---

## 1. Prerequisites

- Python 3.12+
- Node.js 18+
- PostgreSQL 16 (local or via the provided `docker-compose.yml`)
- An Azure OpenAI deployment (GPT-4.1)
- A [Serper](https://serper.dev) API key (for news search)

---

## 2. Start PostgreSQL

```bash
docker-compose up -d
```

This starts Postgres on `localhost:5432`. All tables are **auto-created and seeded on backend startup** — no manual migrations needed.

---

## 3. Run the Backend (`BE/`)

```bash
cd BE

# 1. Create & activate a virtual environment
python3 -m venv venv
source venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
#    then edit .env and fill in your values (see below)

# 4. Run
python main.py
```

The API starts on **http://localhost:8000**.

### `.env` variables

```
AZURE_OPENAI_API_KEY=...
AZURE_OPENAI_ENDPOINT=https://<resource>.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT=gpt-4.1
AZURE_OPENAI_VERSION=2025-04-01-preview
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/investment_advisor
SERPER_API_KEY=...
```

### What happens on startup (`BE/main.py` → `lifespan`)

1. `init_portfolios()` — creates + seeds the `portfolios` table (`db/portfolio_db.py`).
2. `get_checkpointer()` — creates LangGraph checkpoint tables (`db/checkpointer.py`).
3. `ChatStore()` — creates `chat_threads` + `chat_messages` (`db/chat_store.py`).
4. `EvalStore()` — creates + seeds `eval_cases`, creates `eval_results` (`db/eval_store.py`).
5. `create_graph()` — builds the multi-agent graph (`graph/workflow.py`).

---

## 4. Run the Frontend (`FE/`)

```bash
cd FE
npm install
npm run dev
```

The UI starts on **http://localhost:5173** and proxies `/api/*` to `http://localhost:8000` (see `FE/vite.config.ts`).

- **Login page** — pick one of 10 hardcoded users (`FE/src/types/index.ts`), each mapped to a `client_id` (CLT-001 … CLT-010).
- **Chat** — streaming responses, markdown tables, per-user chat history (`FE/src/pages/Chat.tsx`).
- **Run Tests** (top-right of login) — opens the live evaluation suite (`FE/src/components/EvalModal.tsx`).

---

## 5. Multi-Agent Flow

The system is a **supervisor multi-agent graph**. Each specialist is its own LangGraph node with its own LLM, prompt, and tools. The supervisor routes between them; the synthesizer composes the final answer.

```mermaid
flowchart TD
    START([User query + client_id]) --> SUP{supervisor}
    SUP -->|portfolio| P[portfolio agent]
    SUP -->|market| M[market agent]
    SUP -->|securities| SE[securities agent]
    SUP -->|risk| R[risk agent]
    SUP -->|performance| PF[performance agent]
    P --> SUP
    M --> SUP
    SE --> SUP
    R --> SUP
    PF --> SUP
    SUP -->|FINISH| SYN[synthesize] --> END([Streamed answer])
```

**How data flows:** each specialist appends its findings as a named `AIMessage` to the shared state (`MessagesState`). The supervisor and every later specialist see those prior findings, so agents build on each other's work. Only the **synthesize** node's tokens are streamed to the user; specialist reasoning happens behind the scenes.

- Graph definition: `BE/graph/workflow.py` → `create_graph()`
- Supervisor node: `supervisor_node()` (routes via `RouteDecision` structured output, capped at `MAX_SPECIALIST_STEPS = 5`)
- Specialist node factory: `_make_specialist_node()`
- Synthesizer node: `synthesize_node()`
- Shared LLM factory: `build_llm()`

### Example routing

| Query | Agents invoked |
|-------|----------------|
| "What stocks do I own?" | `portfolio` → FINISH |
| "How many shares of Apple?" | `portfolio` → FINISH |
| "Do you see impact of a Fed rate cut on my portfolio? What should I do?" | `market → portfolio → risk → performance → securities` → FINISH |

---

## 6. Agents, Prompts & Tools

All specialist prompts live in **`BE/agents/prompts.py`**. Tool lists per agent live in **`BE/agents/<agent>.py`**. Tool implementations live in **`BE/tools/`**.

### Supervisor
- **Prompt:** `SUPERVISOR_PROMPT` — `BE/agents/prompts.py`
- **Logic:** `supervisor_node()` — `BE/graph/workflow.py`
- Decides the next specialist or `FINISH` using structured output (`RouteDecision`).

### Synthesizer
- **Prompt:** `SYNTHESIS_PROMPT` — `BE/agents/prompts.py`
- **Logic:** `synthesize_node()` — `BE/graph/workflow.py`
- Composes the final answer, enforces data-privacy, formatting, and reasoning rules.

### 1. Portfolio Analysis Agent
- **Prompt:** `PORTFOLIO_AGENT_PROMPT` — `BE/agents/prompts.py`
- **Tool list:** `PORTFOLIO_TOOLS` — `BE/agents/portfolio.py`
- **Tools:** `BE/tools/portfolio_tools.py`
  - `get_holdings` — all positions for a client
  - `get_portfolio_summary` — total invested value + allocation %
  - `get_holding_detail` — detail for one holding
  - `get_sector_allocation` — sector breakdown
  - `get_asset_class_allocation` — asset-class breakdown

### 2. Market Research Agent
- **Prompt:** `MARKET_AGENT_PROMPT` — `BE/agents/prompts.py`
- **Tool list:** `MARKET_TOOLS` — `BE/agents/market.py`
- **Tools:**
  - `get_stock_price`, `get_stock_history` — `BE/tools/market_tools.py` (yfinance)
  - `search_stock_news` — company/ticker news — `BE/tools/news_tools.py` (Serper)
  - `search_news` — any-topic / macro news — `BE/tools/news_tools.py` (Serper)

### 3. Securities Analysis Agent
- **Prompt:** `SECURITIES_AGENT_PROMPT` — `BE/agents/prompts.py`
- **Tool list:** `SECURITIES_TOOLS` — `BE/agents/securities.py`
- **Tools:** `BE/tools/market_tools.py`
  - `get_technical_indicators` — SMA-20/50/200, EMA-12/26, RSI-14, trend/RSI signals

### 4. Risk Assessment Agent
- **Prompt:** `RISK_AGENT_PROMPT` — `BE/agents/prompts.py`
- **Tool list:** `RISK_TOOLS` — `BE/agents/risk.py`
- **Tools:** `BE/tools/risk_tools.py`
  - `get_concentration_risk` — holding/sector concentration flags (10% / 30% thresholds)
  - `get_diversification_score` — 0-100 score (HHI, sector count, cash balance)
  - `get_portfolio_risk_metrics` — cash ratio, top-5 concentration, risk-class breakdown

### 5. Performance Analysis Agent
- **Prompt:** `PERFORMANCE_AGENT_PROMPT` — `BE/agents/prompts.py`
- **Tool list:** `PERFORMANCE_TOOLS` — `BE/agents/performance.py`
- **Tools:** `BE/tools/performance_tools.py`
  - `get_position_performance` — return since purchase for one holding
  - `get_portfolio_performance` — current value + return for all holdings, ranked
  - `get_ytd_performance` — YTD return per holding, ranked

---

## 7. API Endpoints (`BE/main.py`)

| Method | Path | Purpose |
|--------|------|---------|
| `GET`  | `/api/health` | Health check |
| `POST` | `/api/chat` | Chat with the agents (SSE stream). Body: `{message, client_id, thread_id}` |
| `GET`  | `/api/threads/{client_id}` | List a user's chat threads |
| `GET`  | `/api/messages/{thread_id}` | Messages in a thread |
| `DELETE` | `/api/threads/{thread_id}?client_id=...` | Delete a thread |
| `POST` | `/api/eval/run` | Run the eval suite (blocking JSON) |
| `POST` | `/api/eval/stream` | Run the eval suite live (SSE, 5 concurrent) |

---

## 8. Evaluation Suite

Tests the agents against ground-truth answers using an LLM-as-judge.

- **Test cases:** `BE/db/seed_eval_cases.sql` (seeded into `eval_cases`)
- **Runner + judge:** `BE/eval_runner.py`
  - `run_agent_for_case()` — runs the graph for one case
  - `judge_answer()` — LLM judge (`JUDGE_SYSTEM_PROMPT`) returns PASS/FAIL + reason
  - `run_one_case()`, `run_evaluation()` — orchestration
- **Results stored in:** `eval_results` table (`db/eval_store.py`)
- **UI:** `FE/src/components/EvalModal.tsx` — live streaming, per-case pass/fail, pass %.

### Run from the UI
Login page → **Run Tests** (top-right) → the modal streams every case with 5 running concurrently.

### Run from the CLI
```bash
cd BE
python run_eval.py                       # uses http://localhost:8000
python run_eval.py --url http://host:8000
```
Exit code is non-zero if any case fails (CI-friendly).

---

## 9. Backend File Map

```
BE/
├── main.py                 # FastAPI app, endpoints, SSE streaming, lifespan
├── config.py               # Settings (Azure, DB, Serper) from .env
├── logging_config.py       # Structured JSON logging
├── eval_runner.py          # Eval orchestration + LLM judge
├── run_eval.py             # Standalone CLI eval runner
├── requirements.txt
├── graph/
│   └── workflow.py         # Multi-agent supervisor StateGraph
├── agents/
│   ├── prompts.py          # ALL prompts (specialists, supervisor, synthesizer)
│   ├── portfolio.py        # PORTFOLIO_TOOLS
│   ├── market.py           # MARKET_TOOLS
│   ├── securities.py       # SECURITIES_TOOLS
│   ├── risk.py             # RISK_TOOLS
│   └── performance.py      # PERFORMANCE_TOOLS
├── tools/
│   ├── portfolio_tools.py  # DB-backed portfolio queries
│   ├── market_tools.py     # yfinance price/history/technicals
│   ├── news_tools.py       # Serper news search
│   ├── risk_tools.py       # concentration/diversification/risk metrics
│   └── performance_tools.py# return since purchase / YTD
├── db/
│   ├── checkpointer.py     # LangGraph PostgresSaver
│   ├── chat_store.py       # chat_threads + chat_messages
│   ├── eval_store.py       # eval_cases + eval_results
│   ├── portfolio_db.py     # portfolios table + seed loader
│   ├── seed_portfolios.sql # portfolio seed data (12 clients)
│   └── seed_eval_cases.sql # evaluation test cases
└── schemas/
    └── models.py           # Pydantic request/response models
```

---

## 10. Hardcoded Frontend Users

| Name | Client ID |
|------|-----------|
| Rajesh Sharma | CLT-001 |
| Priya Mehta | CLT-002 |
| Arjun Reddy | CLT-003 |
| Sneha Kapoor | CLT-004 |
| Amit Patel | CLT-005 |
| Neha Verma | CLT-006 |
| Vikram Singh | CLT-007 |
| Ananya Iyer | CLT-008 |
| Rohan Desai | CLT-009 |
| Kavya Nair | CLT-010 |

Each user only ever sees their own portfolio (data privacy is enforced in the prompts and tools).
