# StockPulse AI — Intelligent Stock Price Movement Analysis Platform

StockPulse AI is a full-stack, multi-agent financial intelligence platform that detects significant stock price and volume movements and orchestrates 10 specialized AI agents via **LangGraph** to synthesize evidence-grounded explanations.

## Architecture Overview

- **Frontend**: React 18 + TypeScript + Vite + Tailwind CSS + Framer Motion + Recharts + TanStack Query + Zustand
- **Backend**: Python 3.12 + FastAPI + SQLAlchemy 2 + Alembic + APScheduler + WebSockets + ReportLab PDF export
- **Database & Cache**: PostgreSQL 16 (`pgvector` for 384-dim news embeddings) + Redis (with automatic SQLite & FakeRedis fallback for zero-dependency local quickstart)
- **Multi-Agent Orchestrator (LangGraph)**:
  1. **Stock Market Monitoring Agent** — Price/volume surveillance & movement classification
  2. **Company Fundamental Analysis Agent** — Revenue, profit, EBITDA, P/E, P/B, ROE, D/E, margins & QoQ deltas
  3. **Company News Research Agent** — Yahoo Finance + Google News RSS + optional NewsAPI/GNews with URL & cosine-similarity deduplication
  4. **News Sentiment Analysis Agent** — VADER + financial lexicon + optional LLM refinement (`-1` to `+1`)
  5. **Sector Analysis Agent** — Sector index & peer comparison + commodity linkages
  6. **Overall Market Analysis Agent** — NIFTY 50, SENSEX, BANK NIFTY, INDIA VIX, NIFTY IT, NIFTY AUTO, S&P 500, NASDAQ
  7. **Technical Analysis Agent** — RSI, MACD, SMA 20/50/200, EMA, Bollinger Bands, VWAP, ATR, relative volume, volatility, support/resistance
  8. **Institutional Activity Agent** — Quarterly/delayed exchange institutional & insider filings (explicitly labeled with reporting dates)
  9. **Macroeconomic & External Events Agent** — Crude oil, Gold, USD/INR, US 10Y yield, central bank & policy events
  10. **Final Financial Intelligence Agent** — Ranked evidence synthesis separating Confirmed Facts, Market Observations, and AI Hypotheses + Bullish/Bearish/Neutral scenarios

## Quick Start (Local Development)

### 1. Configure Environment
```bash
cp .env.example .env
```
By default, `DATA_MODE=hybrid`, `USE_SQLITE_FALLBACK=true`, and `USE_FAKEREDIS_FALLBACK=true` allow immediate local execution without needing external database daemons or paid API keys. To enable PostgreSQL + pgvector + Redis, set `USE_SQLITE_FALLBACK=false` and `USE_FAKEREDIS_FALLBACK=false` and supply `DATABASE_URL` and `REDIS_URL`.

### 2. Start Backend (FastAPI + LangGraph)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
- Swagger API Docs: `http://localhost:8000/docs`
- Demo Analyst Login: `analyst@stockpulse.ai` / `StockPulse@2026`

### 3. Start Frontend (React + Vite)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### 4. Run Automated Tests
```bash
cd backend
.venv/bin/pytest -v
```

## Production Deployment

### Docker Compose (PostgreSQL + pgvector + Redis + Backend + Frontend)
```bash
cp .env.example .env
# Edit .env with strong SECRET_KEY, PostgreSQL credentials, and optional API keys
docker compose up --build -d
```

### Managed Cloud Deployment
- **Frontend (Vercel)**: Deploy `frontend/` with build command `npm run build`, output directory `dist`, and environment variables `VITE_API_BASE_URL` / `VITE_WS_BASE_URL` pointing to your backend URL.
- **Backend (Render / Railway)**: Deploy `backend/` using `backend/Dockerfile` or start command `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
- **Database & Redis**: Provision managed PostgreSQL with the `vector` (`pgvector`) extension enabled and managed Redis, then set `DATABASE_URL`, `REDIS_URL`, `USE_SQLITE_FALLBACK=false`, and `USE_FAKEREDIS_FALLBACK=false`.

## Disclaimer
StockPulse AI provides financial data aggregation, quantitative indicators, and AI-assisted research synthesis for educational and informational purposes only. It does not prove single-factor causality or provide personalized investment advice.
## Stock_Pulse
