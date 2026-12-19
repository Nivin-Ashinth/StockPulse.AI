from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.api.deps import get_active_user
from app.database.session import get_db
from app.models.entities import Company, Stock, User, Watchlist
from app.orchestrator.workflow import _ensure_stock_exists
from app.schemas.api import WatchlistAdd

router = APIRouter(prefix="/watchlist", tags=["Watchlist"])


@router.get("")
def get_watchlist(user: User = Depends(get_active_user), db: Session = Depends(get_db)):
    entries = db.query(Watchlist).filter(Watchlist.user_id == user.id).order_by(Watchlist.added_at.desc()).all()
    items = []
    for entry in entries:
        st = db.query(Stock).filter(Stock.symbol == entry.symbol).first()
        comp = db.query(Company).filter(Company.id == st.company_id).first() if st else None
        cur = st.current_price if st and st.current_price else 0.0
        prev = st.previous_close if st and st.previous_close else cur
        chg = round(cur - prev, 2)
        chg_pct = round((chg / prev) * 100.0, 2) if prev else 0.0
        items.append({
            "id": entry.id,
            "symbol": entry.symbol,
            "company_name": comp.name if comp else entry.symbol,
            "sector": comp.sector_name if comp else "Equities",
            "currency": comp.currency if comp else "INR",
            "current_price": cur,
            "change": chg,
            "pct_change": chg_pct,
            "volume": st.volume if st else 0.0,
            "avg_volume": st.avg_volume if st else 0.0,
            "market_cap": st.market_cap if st else None,
            "data_mode": st.data_mode if st else "demo",
            "last_updated": st.last_updated.isoformat() if st and st.last_updated else None,
            "notes": entry.notes,
        })
    return {"items": items}


@router.post("")
def add_to_watchlist(payload: WatchlistAdd, user: User = Depends(get_active_user), db: Session = Depends(get_db)):
    sym = payload.symbol.upper().strip()
    _ensure_stock_exists(db, sym)
    existing = db.query(Watchlist).filter(Watchlist.user_id == user.id, Watchlist.symbol == sym).first()
    if existing:
        return {"message": f"{sym} is already in watchlist", "symbol": sym}
    row = Watchlist(user_id=user.id, symbol=sym, notes=payload.notes)
    db.add(row)
    db.commit()
    return {"message": f"Added {sym} to watchlist", "symbol": sym}


@router.delete("/{symbol}")
def remove_from_watchlist(symbol: str, user: User = Depends(get_active_user), db: Session = Depends(get_db)):
    sym = symbol.upper().strip()
    row = db.query(Watchlist).filter(Watchlist.user_id == user.id, Watchlist.symbol == sym).first()
    if not row:
        raise HTTPException(status_code=404, detail="Symbol not found in watchlist")
    db.delete(row)
    db.commit()
    return {"message": f"Removed {sym} from watchlist"}
