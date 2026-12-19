from sqlalchemy.orm import Session
from app.agents.base import AgentResult
from app.analytics.indicators import compute_technical_indicators
from app.models.entities import Stock, StockPrice, TechnicalIndicator
from app.services.providers.registry import provider_registry


def run_technical_agent(db: Session, symbol: str) -> AgentResult:
    stock = db.query(Stock).filter(Stock.symbol == symbol).first()
    bars = provider_registry.get_history(symbol, period="6M", interval="1d")
    freshness = "historical"

    bar_dicts = []
    if bars:
        bar_dicts = [
            {
                "timestamp": b.timestamp.isoformat(),
                "open": b.open,
                "high": b.high,
                "low": b.low,
                "close": b.close,
                "volume": b.volume,
            }
            for b in bars
        ]
    elif stock:
        db_bars = (
            db.query(StockPrice)
            .filter(StockPrice.stock_id == stock.id)
            .order_by(StockPrice.timestamp.asc())
            .all()
        )
        bar_dicts = [
            {
                "timestamp": b.timestamp.isoformat(),
                "open": b.open,
                "high": b.high,
                "low": b.low,
                "close": b.close,
                "volume": b.volume,
            }
            for b in db_bars
        ]
        freshness = "demo"

    if not bar_dicts:
        return AgentResult(
            agent_key="technical",
            agent_name="Technical Analysis Agent",
            status="Failed",
            confidence_score=0.0,
            data_freshness="unavailable",
            summary=f"No historical OHLCV data available for technical analysis of {symbol}.",
            error_message="Historical OHLCV bars unavailable.",
        )

    tech = compute_technical_indicators(bar_dicts)
    if tech.get("insufficient_data"):
        return AgentResult(
            agent_key="technical",
            agent_name="Technical Analysis Agent",
            status="Completed",
            confidence_score=0.4,
            data_freshness=freshness,
            summary=tech["observations"][0],
            payload=tech,
        )

    if stock:
        db.add(
            TechnicalIndicator(
                stock_id=stock.id,
                rsi_14=tech.get("rsi_14"),
                macd=tech.get("macd"),
                macd_signal=tech.get("macd_signal"),
                macd_hist=tech.get("macd_hist"),
                sma_20=tech.get("sma_20"),
                sma_50=tech.get("sma_50"),
                sma_200=tech.get("sma_200"),
                ema_20=tech.get("ema_20"),
                bb_upper=tech.get("bb_upper"),
                bb_lower=tech.get("bb_lower"),
                vwap=tech.get("vwap"),
                atr_14=tech.get("atr_14"),
                relative_volume=tech.get("relative_volume"),
                historical_volatility=tech.get("historical_volatility"),
                support_level=tech.get("support_level"),
                resistance_level=tech.get("resistance_level"),
                signals=tech.get("signals"),
            )
        )
        db.commit()

    sigs = tech.get("signals") or {}
    rsi_val = tech.get("rsi_14")
    rel_vol = tech.get("relative_volume")
    summary = (
        f"RSI(14): {rsi_val if rsi_val is not None else 'N/A'}, "
        f"Momentum: {sigs.get('momentum_bias', 'Neutral')}, "
        f"RelVol: {rel_vol}x, Support: {tech.get('support_level')}, Resistance: {tech.get('resistance_level')}."
    )

    return AgentResult(
        agent_key="technical",
        agent_name="Technical Analysis Agent",
        status="Completed",
        confidence_score=0.85 if freshness != "demo" else 0.62,
        data_freshness=freshness,
        summary=summary,
        payload={**tech, "data_mode": freshness},
        evidence=[
            {
                "factor_title": f"Technical Structure ({sigs.get('momentum_bias', 'Neutral')} Momentum, RelVol {rel_vol}x)",
                "explanation": " ".join(tech.get("observations", [])[:3]),
                "impact_direction": "Positive" if sigs.get("momentum_bias") == "Bullish" else "Negative" if sigs.get("momentum_bias") == "Bearish" else "Neutral",
                "evidence_strength": "Moderate" if sigs.get("breakout") or sigs.get("breakdown") or sigs.get("unusual_volume") else "Weak",
                "fact_classification": "Market Observation",
                "source": "Technical Indicator Engine (OHLCV)",
                "published_at": "Latest Bar",
                "confidence_score": 0.78,
            }
        ],
    )
