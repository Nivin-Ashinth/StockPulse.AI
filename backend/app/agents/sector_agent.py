from sqlalchemy.orm import Session
from app.agents.base import AgentResult
from app.models.entities import Company, MarketIndex, Sector, SectorPerformance, Stock
from app.services.providers.registry import provider_registry


def run_sector_agent(db: Session, symbol: str, stock_pct_change: float) -> AgentResult:
    stock = db.query(Stock).filter(Stock.symbol == symbol).first()
    if not stock:
        return AgentResult(
            agent_key="sector",
            agent_name="Sector Analysis Agent",
            status="Failed",
            confidence_score=0.0,
            data_freshness="unavailable",
            summary=f"Stock {symbol} metadata unavailable for sector comparison.",
            error_message="Stock not found.",
        )

    company = db.query(Company).filter(Company.id == stock.company_id).first()
    sector_name = company.sector_name if company else "Unknown"
    sector_obj = db.query(Sector).filter(Sector.name == sector_name).first()
    benchmark_sym = sector_obj.benchmark_index if sector_obj else None

    sector_chg = None
    sector_source = "StockPulse Seed Baseline"
    freshness = "demo"

    if benchmark_sym:
        q = provider_registry.get_quote(benchmark_sym)
        if q and q.previous_close:
            sector_chg = round(((q.current_price - q.previous_close) / q.previous_close) * 100.0, 2)
            sector_source = q.data_source
            freshness = q.data_mode

    if sector_chg is None and sector_obj:
        idx_row = db.query(MarketIndex).filter(MarketIndex.symbol == benchmark_sym).first() if benchmark_sym else None
        if idx_row:
            sector_chg = idx_row.change_pct
            sector_source = idx_row.source
            freshness = idx_row.data_mode
        else:
            perf = db.query(SectorPerformance).filter(SectorPerformance.sector_id == sector_obj.id).order_by(SectorPerformance.id.desc()).first()
            if perf:
                sector_chg = perf.day_change_pct

    # Compare sector peers
    peers_comp = db.query(Company).filter(Company.sector_name == sector_name, Company.id != stock.company_id).limit(5).all()
    peer_rows = []
    for p_comp in peers_comp:
        p_stock = db.query(Stock).filter(Stock.company_id == p_comp.id).first()
        if not p_stock:
            continue
        pq = provider_registry.get_quote(p_stock.symbol)
        if pq and pq.previous_close:
            pchg = round(((pq.current_price - pq.previous_close) / pq.previous_close) * 100.0, 2)
            p_price = pq.current_price
        elif p_stock.current_price and p_stock.previous_close:
            pchg = round(((p_stock.current_price - p_stock.previous_close) / p_stock.previous_close) * 100.0, 2)
            p_price = p_stock.current_price
        else:
            continue
        peer_rows.append({"symbol": p_stock.symbol, "company": p_comp.name, "price": p_price, "pct_change": pchg})

    sector_chg = sector_chg or 0.0
    same_dir_peers = sum(1 for p in peer_rows if (p["pct_change"] * stock_pct_change) > 0)
    if abs(sector_chg) >= 1.2 and (sector_chg * stock_pct_change) > 0 and same_dir_peers >= max(1, len(peer_rows) // 2):
        driver_class = "Sector-Driven Move"
    elif abs(stock_pct_change - sector_chg) >= 2.0:
        driver_class = "Company-Specific Divergence"
    else:
        driver_class = "Mixed Company & Sector Influence"

    commodity_note = None
    if sector_name == "Energy":
        crude = provider_registry.get_quote("BZ=F")
        if crude and crude.previous_close:
            c_chg = round(((crude.current_price - crude.previous_close) / crude.previous_close) * 100.0, 2)
            commodity_note = f"Brent Crude at ${crude.current_price:.2f}/bbl ({c_chg:+.2f}%)."

    summary = (
        f"{sector_name} benchmark ({benchmark_sym or 'N/A'}) moved {sector_chg:+.2f}% vs {symbol} {stock_pct_change:+.2f}%. "
        f"Classification: {driver_class}."
    )

    return AgentResult(
        agent_key="sector",
        agent_name="Sector Analysis Agent",
        status="Completed",
        confidence_score=0.86 if freshness != "demo" else 0.65,
        data_freshness=freshness,
        summary=summary,
        payload={
            "sector_name": sector_name,
            "industry": company.industry if company else None,
            "benchmark_index": benchmark_sym,
            "sector_change_pct": sector_chg,
            "stock_vs_sector_spread_pct": round(stock_pct_change - sector_chg, 2),
            "driver_classification": driver_class,
            "peers": peer_rows,
            "commodity_context": commodity_note,
            "source": sector_source,
            "data_mode": freshness,
        },
        evidence=[
            {
                "factor_title": f"Sector Context: {sector_name} ({sector_chg:+.2f}%)",
                "explanation": summary + (f" {commodity_note}" if commodity_note else ""),
                "impact_direction": "Positive" if sector_chg > 0.4 else "Negative" if sector_chg < -0.4 else "Neutral",
                "evidence_strength": "Strong" if driver_class == "Sector-Driven Move" else "Moderate",
                "fact_classification": "Market Observation",
                "source": sector_source,
                "published_at": "Session Comparison",
                "confidence_score": 0.82,
            }
        ],
    )
