from datetime import datetime, timezone
import logging
from typing import Optional
from sqlalchemy.orm import Session
from app.models.entities import (
    AgentExecution,
    AgentReport,
    Company,
    Investigation,
    InvestigationEvidence,
    Notification,
    Stock,
)
from app.orchestrator.graph import investigation_graph
from app.services.providers.registry import provider_registry
from app.websocket.manager import ws_manager

logger = logging.getLogger("stockpulse.workflow")

AGENT_CATALOG = [
    ("stock_monitor", "Stock Monitoring Agent"),
    ("fundamental", "Fundamental Analysis Agent"),
    ("news_research", "News Research Agent"),
    ("sentiment", "Sentiment Analysis Agent"),
    ("sector", "Sector Analysis Agent"),
    ("market", "Market Analysis Agent"),
    ("technical", "Technical Analysis Agent"),
    ("institutional", "Institutional Activity Agent"),
    ("macro", "Macroeconomic Agent"),
    ("financial_intelligence", "Final Financial Intelligence Agent"),
]


def _ensure_stock_exists(db: Session, symbol: str, exchange: str = "NSE") -> Stock:
    sym = symbol.upper().strip()
    stock = db.query(Stock).filter(Stock.symbol == sym).first()
    if stock:
        return stock

    quote = provider_registry.get_quote(sym)
    company_name = (quote.company_name if quote and quote.company_name else sym.split(".")[0])
    sector_name = (quote.sector if quote and quote.sector else "Technology" if not sym.endswith((".NS", ".BO")) else "Financial Services")
    industry = (quote.industry if quote and quote.industry else "Equities")

    comp = Company(
        name=company_name,
        ticker_root=sym.replace(".", "_"),
        sector_name=sector_name,
        industry=industry,
        country="India" if sym.endswith((".NS", ".BO")) else "United States",
        currency="INR" if sym.endswith((".NS", ".BO")) else "USD",
    )
    db.add(comp)
    db.flush()

    stock = Stock(
        symbol=sym,
        exchange=quote.exchange if quote else exchange,
        company_id=comp.id,
        current_price=quote.current_price if quote else 100.0,
        previous_close=quote.previous_close if quote else 100.0,
        volume=quote.volume if quote else 0.0,
        avg_volume=quote.avg_volume if quote else 0.0,
        market_cap=quote.market_cap if quote else None,
        data_mode=quote.data_mode if quote else "demo",
        data_source=quote.data_source if quote else "Manual Lookup",
    )
    db.add(stock)
    db.commit()
    db.refresh(stock)
    return stock


def create_investigation_record(
    db: Session,
    symbol: str,
    period: str = "1D",
    trigger_type: str = "manual",
    movement_id: Optional[int] = None,
) -> Investigation:
    stock = _ensure_stock_exists(db, symbol)
    company = db.query(Company).filter(Company.id == stock.company_id).first()
    inv = Investigation(
        stock_id=stock.id,
        movement_id=movement_id,
        symbol=stock.symbol,
        company_name=company.name if company else stock.symbol,
        period=period,
        trigger_type=trigger_type,
        status="running",
        data_mode=stock.data_mode or "hybrid",
    )
    db.add(inv)
    db.flush()

    for key, name in AGENT_CATALOG:
        db.add(
            AgentExecution(
                investigation_id=inv.id,
                agent_key=key,
                agent_name=name,
                status="Pending",
            )
        )
    db.commit()
    db.refresh(inv)
    return inv


def execute_investigation(db: Session, investigation_id: int) -> Investigation:
    inv = db.query(Investigation).filter(Investigation.id == investigation_id).first()
    if not inv:
        raise ValueError(f"Investigation {investigation_id} not found")

    stock = db.query(Stock).filter(Stock.id == inv.stock_id).first()
    company = db.query(Company).filter(Company.id == stock.company_id).first() if stock else None

    # Clear prior reports/evidence on refresh
    db.query(AgentReport).filter(AgentReport.investigation_id == inv.id).delete()
    db.query(InvestigationEvidence).filter(InvestigationEvidence.investigation_id == inv.id).delete()
    for exec_row in db.query(AgentExecution).filter(AgentExecution.investigation_id == inv.id).all():
        exec_row.status = "Pending"
        exec_row.summary = None
        exec_row.error_message = None
        exec_row.execution_time_ms = None
    inv.status = "running"
    db.commit()

    try:
        final_state = investigation_graph.invoke({
            "investigation_id": inv.id,
            "symbol": inv.symbol,
            "company_name": inv.company_name,
            "sector_name": company.sector_name if company else "General",
            "period": inv.period,
            "agent_results": {},
        })

        results = final_state.get("agent_results") or {}
        mon_res = results.get("stock_monitor")
        mkt_res = results.get("market")
        intel_res = results.get("financial_intelligence")

        mon_p = mon_res.payload if mon_res else {}
        mkt_p = mkt_res.payload if mkt_res else {}
        intel_p = intel_res.payload if intel_res else {}

        inv.status = "completed"
        inv.data_mode = mon_p.get("data_mode") or inv.data_mode
        inv.price_at_investigation = mon_p.get("current_price")
        inv.previous_close = mon_p.get("previous_close")
        inv.pct_change = mon_p.get("pct_change")
        inv.volume_change_pct = mon_p.get("volume_change_pct")
        inv.benchmark_pct_change = mkt_p.get("benchmark_change_pct")
        inv.movement_scope = intel_p.get("movement_scope")
        inv.confidence_level = intel_p.get("confidence_level")
        inv.confidence_score = intel_p.get("confidence_score")
        inv.main_reason = intel_p.get("main_reason")
        inv.executive_summary = intel_p.get("executive_summary")
        inv.report_payload = intel_p.get("report_payload")
        inv.completed_at = datetime.now(timezone.utc)

        ranked_ev = (intel_p.get("report_payload") or {}).get("primary_factors") or []
        for ev in ranked_ev:
            db.add(
                InvestigationEvidence(
                    investigation_id=inv.id,
                    rank=int(ev.get("rank", 1)),
                    factor_title=str(ev.get("factor_title", "Factor"))[:250],
                    explanation=str(ev.get("explanation", "")),
                    impact_direction=str(ev.get("impact_direction", "Neutral")),
                    evidence_strength=str(ev.get("evidence_strength", "Moderate")),
                    fact_classification=str(ev.get("fact_classification", "Market Observation")),
                    source=str(ev.get("source", "StockPulse AI"))[:145],
                    source_url=ev.get("source_url"),
                    published_at=str(ev.get("published_at", "")),
                    confidence_score=float(ev.get("confidence_score") or 0.5),
                )
            )

        db.add(
            Notification(
                symbol=inv.symbol,
                title=f"AI Investigation Complete: {inv.symbol}",
                message=inv.main_reason or f"Investigation #{inv.id} completed.",
                severity="bullish" if (inv.pct_change or 0) > 0 else "bearish" if (inv.pct_change or 0) < 0 else "info",
                investigation_id=inv.id,
            )
        )
        db.commit()
        db.refresh(inv)
        ws_manager.broadcast_sync(
            "investigation_completed",
            {"investigation_id": inv.id, "symbol": inv.symbol, "pct_change": inv.pct_change, "status": inv.status},
        )
        return inv
    except Exception as exc:
        logger.exception("Investigation %d failed: %s", inv.id, exc)
        inv.status = "failed"
        inv.executive_summary = f"Investigation failed: {exc}"
        db.commit()
        db.refresh(inv)
        return inv
