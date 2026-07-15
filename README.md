# Investment Advisory Co-Pilot

Multi-agent LangGraph system for investment advisory, built for XYZ Capital.

## Architecture

- **Backend (BE)**: FastAPI + LangGraph with GPT-4.1 orchestrator, PostgreSQL checkpointer
- **Frontend (FE)**: React + TypeScript + Vite + Tailwind CSS

### Agents
| Agent | Responsibility |
|-------|---------------|
| Orchestrator (GPT-4.1) | Routes queries, synthesizes responses |
| Portfolio Analysis | Holdings, allocations, sector breakdowns |
| Market Research | Real-time prices, news, historical data |
| Securities Analysis | Technical indicators (SMA, EMA, RSI) |
| Risk Assessment | Concentration, diversification analysis |

## Quick Start

### 1. Start PostgreSQL

```bash
docker-compose up -d
```

### 2. Backend

```bash
cd BE
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # Edit with your OPENAI_API_KEY
python main.py
```

Backend runs at http://localhost:8000

### 3. Frontend

```bash
cd FE
npm install
npm run dev
```

Frontend runs at http://localhost:5173

## Hardcoded Users

| Name | Client ID |
|------|-----------|
| Rajesh Sharma | CLT-001 |
| Priya Mehta | CLT-002 |
| Amit Patel | CLT-005 |
