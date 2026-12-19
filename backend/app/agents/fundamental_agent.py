from sqlalchemy.orm import Session
from app.agents.base import AgentResult
from app.models.entities import CompanyFundamental, Stock
from app.services.providers.registry import provider_registry


def run_fundamental_agent(db: Session, symbol: str) -> AgentResult:
    stock = db.query(Stock).filter(Stock.symbol == symbol).first()
    live_fund = provider_registry.get_fundamentals(symbol)

    metrics = None
    source = "StockPulse Seed Baseline"
    freshness = "demo"
    quarterly_comp = []

    if live_fund is not None:
        freshness = live_fund.data_mode
        source = live_fund.source
        quarterly_comp = live_fund.quarterly_comparison
        metrics = {
            "period_label": live_fund.period_label,
            "revenue": live_fund.revenue,
            "net_profit": live_fund.net_profit,
            "ebitda": live_fund.ebitda,
            "eps": live_fund.eps,
            "pe_ratio": live_fund.pe_ratio,
            "pb_ratio": live_fund.pb_ratio,
            "roe": live_fund.roe,
            "roce": live_fund.roce,
            "debt_to_equity": live_fund.debt_to_equity,
            "operating_margin": live_fund.operating_margin,
            "profit_margin": live_fund.profit_margin,
            "dividend_yield": live_fund.dividend_yield,
        }
        if stock:
            db.add(
                CompanyFundamental(
                    company_id=stock.company_id,
                    period_label=live_fund.period_label,
                    revenue=live_fund.revenue,
                    net_profit=live_fund.net_profit,
                    ebitda=live_fund.ebitda,
                    eps=live_fund.eps,
                    pe_ratio=live_fund.pe_ratio,
                    pb_ratio=live_fund.pb_ratio,
                    roe=live_fund.roe,
                    roce=live_fund.roce,
                    debt_to_equity=live_fund.debt_to_equity,
                    operating_margin=live_fund.operating_margin,
                    profit_margin=live_fund.profit_margin,
                    dividend_yield=live_fund.dividend_yield,
                    raw_metrics={"quarterly_comparison": quarterly_comp},
                    source=source,
                )
            )
            db.commit()
    elif stock:
        latest = (
            db.query(CompanyFundamental)
            .filter(CompanyFundamental.company_id == stock.company_id)
            .order_by(CompanyFundamental.id.desc())
            .first()
        )
        if latest:
            source = latest.source
            freshness = "demo" if "demo" in source.lower() else "historical"
            metrics = {
                "period_label": latest.period_label,
                "revenue": latest.revenue,
                "net_profit": latest.net_profit,
                "ebitda": latest.ebitda,
                "eps": latest.eps,
                "pe_ratio": latest.pe_ratio,
                "pb_ratio": latest.pb_ratio,
                "roe": latest.roe,
                "roce": latest.roce,
                "debt_to_equity": latest.debt_to_equity,
                "operating_margin": latest.operating_margin,
                "profit_margin": latest.profit_margin,
                "dividend_yield": latest.dividend_yield,
            }

    if metrics is None:
        return AgentResult(
            agent_key="fundamental",
            agent_name="Fundamental Analysis Agent",
            status="Failed",
            confidence_score=0.0,
            data_freshness="unavailable",
            summary=f"Fundamental filings unavailable for {symbol}.",
            payload={"available": False},
            error_message="No fundamental metrics returned by provider or database.",
        )

    # Quarter-over-quarter delta if at least 2 quarters exist
    qoq_rev_chg = None
    qoq_pat_chg = None
    if len(quarterly_comp) >= 2:
        r0, r1 = quarterly_comp[0].get("revenue"), quarterly_comp[1].get("revenue")
        p0, p1 = quarterly_comp[0].get("net_profit"), quarterly_comp[1].get("net_profit")
        if r0 and r1 and r1 != 0:
            qoq_rev_chg = round(((r0 - r1) / abs(r1)) * 100.0, 2)
        if p0 and p1 and p1 != 0:
            qoq_pat_chg = round(((p0 - p1) / abs(p1)) * 100.0, 2)

    missing_fields = [k for k, v in metrics.items() if v is None]
    pe_str = f"P/E {metrics['pe_ratio']:.1f}x" if metrics.get("pe_ratio") else "P/E N/A"
    roe_str = f"ROE {metrics['roe']:.1f}%" if metrics.get("roe") else "ROE N/A"
    pm_str = f"Profit Margin {metrics['profit_margin']:.1f}%" if metrics.get("profit_margin") else "Profit Margin N/A"

    explains_intraday = (
        "Quarterly financials show material sequential change that could anchor valuation re-rating."
        if (qoq_pat_chg is not None and abs(qoq_pat_chg) >= 10.0)
        else "Fundamentals provide valuation context; no single delayed balance-sheet metric alone explains an intraday move without a fresh earnings release."
    )

    summary = f"{pe_str}, {roe_str}, {pm_str}. {explains_intraday}"

    return AgentResult(
        agent_key="fundamental",
        agent_name="Fundamental Analysis Agent",
        status="Completed",
        confidence_score=0.82 if freshness != "demo" else 0.60,
        data_freshness=freshness,
        summary=summary,
        payload={
            "metrics": metrics,
            "quarterly_comparison": quarterly_comp,
            "qoq_revenue_change_pct": qoq_rev_chg,
            "qoq_net_profit_change_pct": qoq_pat_chg,
            "missing_fields": missing_fields,
            "fundamental_relevance_note": explains_intraday,
            "source": source,
            "data_mode": freshness,
        },
        evidence=[
            {
                "factor_title": f"Fundamental Valuation & Profitability ({pe_str}, {roe_str})",
                "explanation": summary,
                "impact_direction": "Positive" if (qoq_pat_chg or 0) > 5 else "Negative" if (qoq_pat_chg or 0) < -5 else "Neutral",
                "evidence_strength": "Moderate" if qoq_pat_chg is not None else "Weak",
                "fact_classification": "Confirmed Fact" if freshness != "demo" else "Market Observation",
                "source": source,
                "published_at": metrics.get("period_label") or "Latest Filing",
                "confidence_score": 0.78 if freshness != "demo" else 0.55,
            }
        ],
    )
