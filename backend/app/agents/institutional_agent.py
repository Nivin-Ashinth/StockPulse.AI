from sqlalchemy.orm import Session
from app.agents.base import AgentResult
from app.models.entities import InstitutionalActivity, Stock
from app.services.providers.registry import provider_registry


def run_institutional_agent(db: Session, symbol: str) -> AgentResult:
    stock = db.query(Stock).filter(Stock.symbol == symbol).first()
    live_inst = provider_registry.get_institutional(symbol)

    if live_inst is not None:
        freshness = "historical"
        payload = {**live_inst, "data_mode": "historical"}
        if stock:
            db.add(
                InstitutionalActivity(
                    stock_id=stock.id,
                    reporting_date=str(live_inst.get("reporting_date") or "Latest Reported"),
                    data_frequency=str(live_inst.get("data_frequency") or "Quarterly"),
                    institutional_ownership_pct=live_inst.get("institutional_ownership_pct"),
                    promoter_holding_pct=live_inst.get("promoter_or_insider_pct"),
                    insider_transactions=live_inst.get("insider_transactions") or [],
                    source=str(live_inst.get("source") or "yfinance"),
                )
            )
            db.commit()
    elif stock:
        rec = (
            db.query(InstitutionalActivity)
            .filter(InstitutionalActivity.stock_id == stock.id)
            .order_by(InstitutionalActivity.id.desc())
            .first()
        )
        if not rec:
            return AgentResult(
                agent_key="institutional",
                agent_name="Institutional Activity Agent",
                status="Completed",
                confidence_score=0.4,
                data_freshness="unavailable",
                summary=f"No reliable institutional ownership filings available for {symbol}.",
                payload={"available": False, "data_frequency": "Unavailable", "reporting_date": "N/A"},
            )
        freshness = "demo"
        payload = {
            "reporting_date": rec.reporting_date,
            "data_frequency": rec.data_frequency,
            "fii_holding_pct": rec.fii_holding_pct,
            "dii_holding_pct": rec.dii_holding_pct,
            "mutual_fund_pct": rec.mutual_fund_pct,
            "promoter_holding_pct": rec.promoter_holding_pct,
            "promoter_pledge_pct": rec.promoter_pledge_pct,
            "institutional_ownership_pct": rec.institutional_ownership_pct,
            "recent_bulk_block_deals": rec.recent_bulk_block_deals or [],
            "insider_transactions": rec.insider_transactions or [],
            "source": rec.source,
            "data_mode": "demo",
            "note": "Delayed quarterly disclosure baseline; does not represent live intraday institutional trading.",
        }
    else:
        return AgentResult(
            agent_key="institutional",
            agent_name="Institutional Activity Agent",
            status="Failed",
            confidence_score=0.0,
            data_freshness="unavailable",
            summary=f"Institutional data unavailable for {symbol}.",
            error_message="Stock not found.",
        )

    inst_pct = payload.get("institutional_ownership_pct")
    rep_date = payload.get("reporting_date", "N/A")
    freq = payload.get("data_frequency", "Quarterly")

    summary = (
        f"Institutional ownership: {inst_pct if inst_pct is not None else 'N/A'}% "
        f"(Reported: {rep_date}, Frequency: {freq}). Delayed disclosure—not live intraday flow."
    )

    return AgentResult(
        agent_key="institutional",
        agent_name="Institutional Activity Agent",
        status="Completed",
        confidence_score=0.72 if freshness != "demo" else 0.55,
        data_freshness=freshness,
        summary=summary,
        payload=payload,
        evidence=[
            {
                "factor_title": f"Institutional Ownership Disclosure ({freq} as of {rep_date})",
                "explanation": summary,
                "impact_direction": "Neutral",
                "evidence_strength": "Weak",
                "fact_classification": "Confirmed Fact" if freshness != "demo" else "Market Observation",
                "source": payload.get("source", "Exchange Filings"),
                "published_at": f"{rep_date} ({freq})",
                "confidence_score": 0.65,
            }
        ],
    )
