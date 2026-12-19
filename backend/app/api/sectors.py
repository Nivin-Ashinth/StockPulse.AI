from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.entities import Company, Sector, SectorPerformance, Stock

router = APIRouter(prefix="/sectors", tags=["Sectors"])


@router.get("")
def list_sectors(db: Session = Depends(get_db)):
    sectors = db.query(Sector).all()
    out = []
    for sec in sectors:
        perf = (
            db.query(SectorPerformance)
            .filter(SectorPerformance.sector_id == sec.id)
            .order_by(SectorPerformance.id.desc())
            .first()
        )
        stocks = (
            db.query(Stock, Company)
            .join(Company, Stock.company_id == Company.id)
            .filter(Company.sector_name == sec.name)
            .all()
        )
        avg_day = 0.0
        if stocks:
            pcts = [
                ((s.current_price - s.previous_close) / s.previous_close) * 100.0
                for s, _ in stocks
                if s.current_price and s.previous_close
            ]
            if pcts:
                avg_day = round(sum(pcts) / len(pcts), 2)

        out.append({
            "id": sec.id,
            "name": sec.name,
            "benchmark_index": sec.benchmark_index,
            "description": sec.description,
            "day_change_pct": avg_day if stocks else (perf.day_change_pct if perf else 0.0),
            "week_change_pct": perf.week_change_pct if perf else 0.0,
            "month_change_pct": perf.month_change_pct if perf else 0.0,
            "stock_count": len(stocks),
        })
    return {"sectors": out}


@router.get("/{sector_name}/performance")
def get_sector_performance(sector_name: str, db: Session = Depends(get_db)):
    sec = db.query(Sector).filter(Sector.name.ilike(sector_name)).first()
    if not sec:
        raise HTTPException(status_code=404, detail="Sector not found")

    rows = (
        db.query(Stock, Company)
        .join(Company, Stock.company_id == Company.id)
        .filter(Company.sector_name == sec.name)
        .all()
    )
    peers = []
    for st, comp in rows:
        chg_pct = round(((st.current_price - st.previous_close) / st.previous_close) * 100.0, 2) if (st.current_price and st.previous_close) else 0.0
        peers.append({
            "symbol": st.symbol,
            "company_name": comp.name,
            "industry": comp.industry,
            "current_price": st.current_price,
            "pct_change": chg_pct,
            "volume": st.volume,
            "market_cap": st.market_cap,
            "data_mode": st.data_mode,
        })

    perf = db.query(SectorPerformance).filter(SectorPerformance.sector_id == sec.id).order_by(SectorPerformance.id.desc()).first()
    return {
        "sector": sec.name,
        "benchmark_index": sec.benchmark_index,
        "description": sec.description,
        "day_change_pct": perf.day_change_pct if perf else 0.0,
        "week_change_pct": perf.week_change_pct if perf else 0.0,
        "month_change_pct": perf.month_change_pct if perf else 0.0,
        "peers": sorted(peers, key=lambda x: x["pct_change"], reverse=True),
    }
