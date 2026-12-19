from sqlalchemy.orm import Session
from app.agents.base import AgentResult
from app.models.entities import Company, MacroeconomicEvent, Stock
from app.services.macro_providers.macro_service import fetch_live_macro_snapshot


def run_macro_agent(db: Session, symbol: str) -> AgentResult:
    stock = db.query(Stock).filter(Stock.symbol == symbol).first()
    company = db.query(Company).filter(Company.id == stock.company_id).first() if stock else None
    sector = company.sector_name if company else "General"

    live_macro = fetch_live_macro_snapshot()
    db_events = db.query(MacroeconomicEvent).order_by(MacroeconomicEvent.event_date.desc()).limit(6).all()

    events_list = [
        {
            "title": ev.title,
            "category": ev.category,
            "region": ev.region,
            "indicator_value": ev.indicator_value,
            "impact_direction": ev.impact_direction,
            "summary": ev.summary,
            "source": ev.source,
            "source_url": ev.source_url,
            "event_date": ev.event_date.isoformat(),
            "is_demo_data": ev.is_demo_data,
        }
        for ev in db_events
    ]

    relevance_notes = []
    crude = next((m for m in live_macro if m["symbol"] == "BZ=F"), None)
    usdinr = next((m for m in live_macro if m["symbol"] == "INR=X"), None)
    us10y = next((m for m in live_macro if m["symbol"] == "^TNX"), None)

    if sector == "Energy" and crude:
        relevance_notes.append(f"Energy sector sensitivity: Brent Crude moved {crude['change_pct']:+.2f}% to ${crude['value']}/bbl.")
    if sector == "Information Technology" and usdinr:
        relevance_notes.append(f"IT exporter currency sensitivity: USD/INR at {usdinr['value']} ({usdinr['change_pct']:+.2f}%).")
    if sector == "Financial Services" and us10y:
        relevance_notes.append(f"Rate/yield backdrop: US 10Y yield at {us10y['value']}% ({us10y['change_pct']:+.2f}%).")
    if not relevance_notes:
        relevance_notes.append(f"Macro indicators monitored for {sector} exposure (rates, FX, commodities, central bank policy).")

    freshness = "live" if live_macro else "demo"
    summary = " ".join(relevance_notes)

    return AgentResult(
        agent_key="macro",
        agent_name="Macroeconomic Agent",
        status="Completed",
        confidence_score=0.80 if live_macro else 0.58,
        data_freshness=freshness,
        summary=summary,
        payload={
            "sector": sector,
            "live_indicators": live_macro,
            "macro_events": events_list,
            "company_relevance": relevance_notes,
            "data_mode": freshness,
        },
        evidence=[
            {
                "factor_title": f"Macro & External Environment ({sector})",
                "explanation": summary,
                "impact_direction": "Neutral",
                "evidence_strength": "Moderate" if live_macro else "Weak",
                "fact_classification": "Market Observation",
                "source": "Macro Data Feed (Commodities / FX / Rates)",
                "published_at": "Current Session",
                "confidence_score": 0.74 if live_macro else 0.52,
            }
        ],
    )
