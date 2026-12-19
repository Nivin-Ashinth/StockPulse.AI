from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.agents.base import AgentResult
from app.analytics.movement_detector import classify_movement
from app.core.config import get_settings
from app.models.entities import Stock, StockPrice
from app.services.providers.registry import provider_registry

settings = get_settings()


def run_stock_monitor_agent(db: Session, symbol: str, period: str = "1D") -> AgentResult:
    stock = db.query(Stock).filter(Stock.symbol == symbol).first()
    live_quote = provider_registry.get_quote(symbol)

    if live_quote is not None:
        current_price = live_quote.current_price
        previous_close = live_quote.previous_close
        volume = live_quote.volume
        avg_volume = live_quote.avg_volume or (stock.avg_volume if stock else None)
        data_mode = live_quote.data_mode
        data_source = live_quote.data_source
        detected_at = live_quote.timestamp
        if stock:
            stock.current_price = current_price
            stock.previous_close = previous_close
            stock.day_high = live_quote.day_high or stock.day_high
            stock.day_low = live_quote.day_low or stock.day_low
            stock.week_52_high = live_quote.week_52_high or stock.week_52_high
            stock.week_52_low = live_quote.week_52_low or stock.week_52_low
            stock.volume = volume
            stock.avg_volume = avg_volume or stock.avg_volume
            stock.market_cap = live_quote.market_cap or stock.market_cap
            stock.data_mode = data_mode
            stock.data_source = data_source
            stock.last_updated = detected_at
            db.commit()
    elif stock is not None and stock.current_price is not None:
        current_price = stock.current_price
        previous_close = stock.previous_close or stock.current_price
        volume = stock.volume or 0.0
        avg_volume = stock.avg_volume
        data_mode = stock.data_mode or "demo"
        data_source = stock.data_source or "StockPulse Seed Baseline"
        detected_at = stock.last_updated or datetime.now(timezone.utc)
    else:
        return AgentResult(
            agent_key="stock_monitor",
            agent_name="Stock Monitoring Agent",
            status="Failed",
            confidence_score=0.0,
            data_freshness="unavailable",
            summary=f"No price data available for {symbol}.",
            payload={"available": False},
            error_message=f"Symbol {symbol} not found in live provider or database.",
        )

    latest_bar = None
    if stock:
        latest_bar = (
            db.query(StockPrice)
            .filter(StockPrice.stock_id == stock.id)
            .order_by(StockPrice.timestamp.desc())
            .first()
        )

    detection = classify_movement(
        symbol=symbol,
        current_price=current_price,
        previous_close=previous_close,
        volume=volume,
        avg_volume=avg_volume,
        open_price=latest_bar.open if latest_bar else None,
        pct_threshold=settings.DEFAULT_MOVEMENT_THRESHOLD_PCT,
        volume_multiplier=settings.DEFAULT_VOLUME_MULTIPLIER,
    )

    direction = "upward" if detection.pct_change > 0 else "downward" if detection.pct_change < 0 else "flat"
    vol_change_pct = round((detection.volume_ratio - 1.0) * 100.0, 2)
    summary = (
        f"{symbol} moved {detection.pct_change:+.2f}% ({detection.previous_close} -> {detection.current_price}), "
        f"volume {detection.volume_ratio:.2f}x average ({detection.movement_type})."
    )

    return AgentResult(
        agent_key="stock_monitor",
        agent_name="Stock Monitoring Agent",
        status="Completed",
        confidence_score=0.96 if data_mode != "demo" else 0.72,
        data_freshness=data_mode,
        summary=summary,
        payload={
            "symbol": symbol,
            "period": period,
            "current_price": detection.current_price,
            "previous_close": detection.previous_close,
            "price_change": detection.price_change,
            "pct_change": detection.pct_change,
            "direction": direction,
            "volume": detection.volume,
            "avg_volume": detection.avg_volume,
            "volume_ratio": detection.volume_ratio,
            "volume_change_pct": vol_change_pct,
            "movement_classification": detection.movement_type,
            "is_significant": detection.is_significant,
            "threshold_triggered": detection.threshold_triggered,
            "detection_timestamp": detected_at.isoformat(),
            "data_source": data_source,
            "data_mode": data_mode,
        },
        evidence=[
            {
                "factor_title": f"Observed Price & Volume Move ({detection.pct_change:+.2f}%)",
                "explanation": summary,
                "impact_direction": "Positive" if detection.pct_change > 0 else "Negative" if detection.pct_change < 0 else "Neutral",
                "evidence_strength": "Strong" if abs(detection.pct_change) >= 3.0 or detection.volume_ratio >= 2.0 else "Moderate",
                "fact_classification": "Confirmed Fact" if data_mode != "demo" else "Market Observation",
                "source": data_source,
                "published_at": detected_at.isoformat(),
                "confidence_score": 0.95 if data_mode != "demo" else 0.7,
            }
        ],
    )
