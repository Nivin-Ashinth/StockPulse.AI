from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import logging
from typing import Callable, Dict
from app.agents.base import AgentResult, execute_agent_safely
from app.agents.financial_intelligence_agent import run_financial_intelligence_agent
from app.agents.fundamental_agent import run_fundamental_agent
from app.agents.institutional_agent import run_institutional_agent
from app.agents.macro_agent import run_macro_agent
from app.agents.market_agent import run_market_agent
from app.agents.news_research_agent import run_news_research_agent
from app.agents.sector_agent import run_sector_agent
from app.agents.sentiment_agent import run_sentiment_agent
from app.agents.stock_monitor_agent import run_stock_monitor_agent
from app.agents.technical_agent import run_technical_agent
from app.database.session import SessionLocal
from app.models.entities import AgentExecution, AgentReport
from app.orchestrator.state import InvestigationState
from app.websocket.manager import ws_manager

logger = logging.getLogger("stockpulse.orchestrator")


def _mark_execution(investigation_id: int, agent_key: str, status: str, result: AgentResult | None = None) -> None:
    db = SessionLocal()
    try:
        row = (
            db.query(AgentExecution)
            .filter(AgentExecution.investigation_id == investigation_id, AgentExecution.agent_key == agent_key)
            .first()
        )
        now = datetime.now(timezone.utc)
        if row:
            row.status = status
            if status == "Running":
                row.started_at = now
            if result is not None:
                row.attempts = result.attempts
                row.execution_time_ms = result.execution_time_ms
                row.summary = result.summary
                row.error_message = result.error_message
                row.completed_at = now
                db.add(
                    AgentReport(
                        investigation_id=investigation_id,
                        agent_key=result.agent_key,
                        agent_name=result.agent_name,
                        status=result.status,
                        confidence_score=result.confidence_score,
                        data_freshness=result.data_freshness,
                        payload=result.payload,
                    )
                )
            db.commit()
    finally:
        db.close()

    ws_manager.broadcast_sync(
        "agent_status",
        {
            "investigation_id": investigation_id,
            "agent_key": agent_key,
            "status": status,
            "summary": result.summary if result else None,
            "execution_time_ms": result.execution_time_ms if result else None,
        },
    )


def _run_with_db(agent_key: str, agent_name: str, investigation_id: int, fn: Callable) -> AgentResult:
    _mark_execution(investigation_id, agent_key, "Running")

    def wrapped() -> AgentResult:
        db = SessionLocal()
        try:
            return fn(db)
        finally:
            db.close()

    res = execute_agent_safely(agent_key, agent_name, wrapped)
    _mark_execution(investigation_id, agent_key, res.status, res)
    return res


def stock_monitor_node(state: InvestigationState) -> InvestigationState:
    inv_id = state["investigation_id"]
    symbol = state["symbol"]
    period = state.get("period", "1D")

    res = _run_with_db(
        "stock_monitor",
        "Stock Monitoring Agent",
        inv_id,
        lambda db: run_stock_monitor_agent(db, symbol, period),
    )
    results = dict(state.get("agent_results") or {})
    results["stock_monitor"] = res
    pct = float((res.payload or {}).get("pct_change") or 0.0)
    return {**state, "agent_results": results, "stock_pct_change": pct}


def parallel_research_node(state: InvestigationState) -> InvestigationState:
    inv_id = state["investigation_id"]
    symbol = state["symbol"]
    company_name = state["company_name"]
    sector_name = state["sector_name"]
    pct_change = float(state.get("stock_pct_change") or 0.0)

    tasks = {
        "fundamental": ("Fundamental Analysis Agent", lambda db: run_fundamental_agent(db, symbol)),
        "news_research": ("News Research Agent", lambda db: run_news_research_agent(db, symbol, company_name, sector_name)),
        "sector": ("Sector Analysis Agent", lambda db: run_sector_agent(db, symbol, pct_change)),
        "market": ("Market Analysis Agent", lambda db: run_market_agent(db, symbol, pct_change)),
        "technical": ("Technical Analysis Agent", lambda db: run_technical_agent(db, symbol)),
        "institutional": ("Institutional Activity Agent", lambda db: run_institutional_agent(db, symbol)),
        "macro": ("Macroeconomic Agent", lambda db: run_macro_agent(db, symbol)),
    }

    results = dict(state.get("agent_results") or {})
    with ThreadPoolExecutor(max_workers=7) as executor:
        future_map = {
            executor.submit(_run_with_db, key, name, inv_id, fn): key
            for key, (name, fn) in tasks.items()
        }
        for fut in as_completed(future_map):
            key = future_map[fut]
            try:
                results[key] = fut.result()
            except Exception as exc:
                logger.exception("Parallel agent %s crashed: %s", key, exc)

    return {**state, "agent_results": results}


def sentiment_node(state: InvestigationState) -> InvestigationState:
    inv_id = state["investigation_id"]
    symbol = state["symbol"]
    results = dict(state.get("agent_results") or {})
    news_res = results.get("news_research")
    articles = (news_res.payload or {}).get("articles", []) if news_res and news_res.status == "Completed" else []

    res = _run_with_db(
        "sentiment",
        "Sentiment Analysis Agent",
        inv_id,
        lambda db: run_sentiment_agent(db, articles, symbol),
    )
    results["sentiment"] = res
    return {**state, "agent_results": results}


def intelligence_node(state: InvestigationState) -> InvestigationState:
    inv_id = state["investigation_id"]
    symbol = state["symbol"]
    company_name = state["company_name"]
    period = state.get("period", "1D")
    results: Dict[str, AgentResult] = dict(state.get("agent_results") or {})

    _mark_execution(inv_id, "financial_intelligence", "Running")
    res = execute_agent_safely(
        "financial_intelligence",
        "Final Financial Intelligence Agent",
        lambda: run_financial_intelligence_agent(symbol, company_name, period, results),
    )
    _mark_execution(inv_id, "financial_intelligence", res.status, res)
    results["financial_intelligence"] = res
    return {**state, "agent_results": results, "final_report": res.payload, "status": "completed"}
