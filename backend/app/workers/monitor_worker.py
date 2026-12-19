import logging
from typing import Any, Dict, List
from sqlalchemy.orm import Session
from app.analytics.movement_detector import classify_movement
from app.core.config import get_settings
from app.database.session import SessionLocal
from app.models.entities import DetectedMovement, Notification, Stock, UserAlert
from app.orchestrator.workflow import create_investigation_record, execute_investigation
from app.services.providers.registry import provider_registry
from app.websocket.manager import ws_manager

logger = logging.getLogger("stockpulse.monitor")
settings = get_settings()


def scan_market_movements(db: Session, auto_investigate: bool = True, max_investigations: int = 2) -> Dict[str, Any]:
    """
    Scan monitored stocks for significant movements (>=3% or >=2x volume).
    Deduplicates by event_fingerprint so the same move is not investigated repeatedly.
    """
    stocks = db.query(Stock).all()
    scanned = 0
    detected_events: List[Dict[str, Any]] = []
    triggered_investigations: List[int] = []

    for stock in stocks:
        scanned += 1
        quote = provider_registry.get_quote(stock.symbol)
        if quote is not None:
            stock.current_price = quote.current_price
            stock.previous_close = quote.previous_close
            stock.day_high = quote.day_high or stock.day_high
            stock.day_low = quote.day_low or stock.day_low
            stock.volume = quote.volume
            stock.avg_volume = quote.avg_volume or stock.avg_volume
            stock.market_cap = quote.market_cap or stock.market_cap
            stock.data_mode = quote.data_mode
            stock.data_source = quote.data_source
            stock.last_updated = quote.timestamp
            db.commit()

        if stock.current_price is None or not stock.previous_close:
            continue

        # Check custom user alert threshold if configured, else platform default
        custom_alert = (
            db.query(UserAlert)
            .filter(UserAlert.symbol == stock.symbol, UserAlert.is_active.is_(True), UserAlert.alert_type == "pct_move")
            .first()
        )
        pct_thresh = custom_alert.threshold_value if custom_alert else settings.DEFAULT_MOVEMENT_THRESHOLD_PCT

        res = classify_movement(
            symbol=stock.symbol,
            current_price=stock.current_price,
            previous_close=stock.previous_close,
            volume=stock.volume or 0.0,
            avg_volume=stock.avg_volume,
            pct_threshold=pct_thresh,
            volume_multiplier=settings.DEFAULT_VOLUME_MULTIPLIER,
        )

        if not res.is_significant:
            continue

        existing = db.query(DetectedMovement).filter(DetectedMovement.event_fingerprint == res.event_fingerprint).first()
        if existing:
            continue

        mv = DetectedMovement(
            stock_id=stock.id,
            symbol=stock.symbol,
            movement_type=res.movement_type,
            current_price=res.current_price,
            previous_close=res.previous_close,
            price_change=res.price_change,
            pct_change=res.pct_change,
            volume=res.volume,
            volume_ratio=res.volume_ratio,
            threshold_triggered=res.threshold_triggered,
            event_fingerprint=res.event_fingerprint,
        )
        db.add(mv)
        db.flush()

        db.add(
            Notification(
                symbol=stock.symbol,
                title=f"Movement Detected: {stock.symbol} ({res.pct_change:+.2f}%)",
                message=f"{res.movement_type} detected ({res.threshold_triggered}). Volume ratio: {res.volume_ratio}x.",
                severity="bullish" if res.pct_change > 0 else "bearish",
            )
        )
        db.commit()
        db.refresh(mv)

        detected_events.append({
            "id": mv.id,
            "symbol": mv.symbol,
            "movement_type": mv.movement_type,
            "pct_change": mv.pct_change,
            "volume_ratio": mv.volume_ratio,
        })

        if auto_investigate and len(triggered_investigations) < max_investigations:
            inv = create_investigation_record(db, stock.symbol, period="1D", trigger_type="automated", movement_id=mv.id)
            execute_investigation(db, inv.id)
            triggered_investigations.append(inv.id)

    if detected_events:
        ws_manager.broadcast_sync("movement_scan", {"detected": detected_events, "investigations": triggered_investigations})

    return {
        "scanned_stocks": scanned,
        "new_significant_movements": len(detected_events),
        "detected": detected_events,
        "triggered_investigations": triggered_investigations,
    }


def scheduled_monitor_job() -> None:
    db = SessionLocal()
    try:
        summary = scan_market_movements(db, auto_investigate=True, max_investigations=1)
        logger.info("Scheduled movement scan finished: %s", summary)
    except Exception as exc:
        logger.warning("Scheduled monitor job error: %s", exc)
    finally:
        db.close()
