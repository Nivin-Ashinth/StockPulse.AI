from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.database.session import get_db
from app.models.entities import (
    Company,
    DetectedMovement,
    Investigation,
    MarketIndex,
    NewsArticle,
    NewsSentiment,
    Stock,
)
from app.services.providers.registry import provider_registry
from app.workers.monitor_worker import scan_market_movements

router = APIRouter(prefix="/market", tags=["Market"])
settings = get_settings()


def _stock_row_to_dict(st: Stock, comp: Company) -> dict:
    cur = st.current_price or 0.0
    prev = st.previous_close or cur
    chg = round(cur - prev, 2)
    chg_pct = round((chg / prev) * 100.0, 2) if prev else 0.0
    vol_ratio = round((st.volume or 0.0) / st.avg_volume, 2) if (st.avg_volume and st.avg_volume > 0) else 1.0
    return {
        "symbol": st.symbol,
        "company_name": comp.name,
        "exchange": st.exchange,
        "sector": comp.sector_name,
        "industry": comp.industry,
        "currency": comp.currency,
        "current_price": cur,
        "previous_close": prev,
        "change": chg,
        "pct_change": chg_pct,
        "volume": st.volume or 0.0,
        "avg_volume": st.avg_volume or 0.0,
        "volume_ratio": vol_ratio,
        "market_cap": st.market_cap,
        "data_mode": st.data_mode,
        "data_source": st.data_source,
        "last_updated": st.last_updated.isoformat() if st.last_updated else None,
    }


@router.get("/indices")
def get_indices(refresh: bool = Query(default=False), db: Session = Depends(get_db)):
    rows = db.query(MarketIndex).all()
    if refresh:
        for row in rows:
            q = provider_registry.get_quote(row.symbol)
            if q and q.previous_close:
                row.value = round(q.current_price, 2)
                row.previous_close = round(q.previous_close, 2)
                row.change = round(q.current_price - q.previous_close, 2)
                row.change_pct = round((row.change / q.previous_close) * 100.0, 2)
                row.data_mode = q.data_mode
                row.source = q.data_source
                row.last_updated = q.timestamp
        db.commit()

    return {
        "data_mode": settings.DATA_MODE,
        "indices": [
            {
                "symbol": r.symbol,
                "name": r.name,
                "region": r.region,
                "value": r.value,
                "previous_close": r.previous_close,
                "change": r.change,
                "change_pct": r.change_pct,
                "data_mode": r.data_mode,
                "source": r.source,
                "last_updated": r.last_updated.isoformat() if r.last_updated else None,
            }
            for r in rows
        ],
    }


@router.get("/movers")
def get_movers(db: Session = Depends(get_db)):
    rows = db.query(Stock, Company).join(Company, Stock.company_id == Company.id).all()
    items = [_stock_row_to_dict(st, comp) for st, comp in rows]

    gainers = sorted(items, key=lambda x: x["pct_change"], reverse=True)[:5]
    losers = sorted(items, key=lambda x: x["pct_change"])[:5]
    most_active = sorted(items, key=lambda x: x["volume"], reverse=True)[:5]
    unusual_volume = sorted(items, key=lambda x: x["volume_ratio"], reverse=True)[:5]
    significant = [x for x in items if abs(x["pct_change"]) >= settings.DEFAULT_MOVEMENT_THRESHOLD_PCT or x["volume_ratio"] >= settings.DEFAULT_VOLUME_MULTIPLIER]

    return {
        "gainers": gainers,
        "losers": losers,
        "most_active": most_active,
        "unusual_volume": unusual_volume,
        "significant_movements": significant,
    }


@router.get("/overview")
def get_market_overview(refresh: bool = Query(default=False), db: Session = Depends(get_db)):
    idx_resp = get_indices(refresh=refresh, db=db)
    movers = get_movers(db=db)

    total_stocks = db.query(Stock).count()
    sig_today = db.query(DetectedMovement).count() + len(movers["significant_movements"])
    invs_completed = db.query(Investigation).filter(Investigation.status == "completed").count()

    pos_news = (
        db.query(NewsSentiment)
        .filter(NewsSentiment.classification.in_(["Positive", "Very Positive"]))
        .count()
    )
    neg_news = (
        db.query(NewsSentiment)
        .filter(NewsSentiment.classification.in_(["Negative", "Very Negative"]))
        .count()
    )

    recent_invs = db.query(Investigation).order_by(Investigation.id.desc()).limit(6).all()
    return {
        "indices": idx_resp["indices"],
        "movers": movers,
        "stats": {
            "total_stocks_monitored": total_stocks,
            "significant_movements_today": sig_today,
            "investigations_completed": invs_completed,
            "positive_news_events": pos_news,
            "negative_news_events": neg_news,
        },
        "recent_investigations": [
            {
                "id": inv.id,
                "symbol": inv.symbol,
                "company_name": inv.company_name,
                "pct_change": inv.pct_change,
                "movement_scope": inv.movement_scope,
                "main_reason": inv.main_reason,
                "confidence_level": inv.confidence_level,
                "confidence_score": inv.confidence_score,
                "status": inv.status,
                "data_mode": inv.data_mode,
                "created_at": inv.created_at.isoformat(),
            }
            for inv in recent_invs
        ],
    }


@router.post("/scan")
def trigger_movement_scan(
    auto_investigate: bool = Query(default=True),
    db: Session = Depends(get_db),
):
    return scan_market_movements(db, auto_investigate=auto_investigate, max_investigations=1)
