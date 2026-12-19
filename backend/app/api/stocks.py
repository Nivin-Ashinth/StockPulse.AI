from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.analytics.indicators import compute_technical_indicators
from app.database.session import get_db
from app.models.entities import Company, CompanyFundamental, NewsArticle, NewsSentiment, Stock, StockPrice
from app.orchestrator.workflow import _ensure_stock_exists
from app.services.news_providers.news_service import fetch_company_news
from app.services.providers.registry import provider_registry

router = APIRouter(prefix="/stocks", tags=["Stocks"])


@router.get("/search")
def search_stocks(
    q: str = Query(default=""),
    exchange: str = Query(default=""),
    db: Session = Depends(get_db),
):
    query = db.query(Stock, Company).join(Company, Stock.company_id == Company.id)
    if exchange:
        query = query.filter(Stock.exchange == exchange.upper())
    rows = query.all()

    q_low = q.strip().lower()
    results = []
    for st, comp in rows:
        if q_low and q_low not in st.symbol.lower() and q_low not in comp.name.lower() and q_low not in comp.sector_name.lower():
            continue
        chg_pct = round(((st.current_price - st.previous_close) / st.previous_close) * 100.0, 2) if (st.current_price and st.previous_close) else 0.0
        results.append({
            "symbol": st.symbol,
            "company_name": comp.name,
            "exchange": st.exchange,
            "sector": comp.sector_name,
            "industry": comp.industry,
            "current_price": st.current_price,
            "pct_change": chg_pct,
            "data_mode": st.data_mode,
        })
    return {"results": results[:20]}


@router.get("/{symbol}")
def get_stock_detail(symbol: str, refresh: bool = Query(default=True), db: Session = Depends(get_db)):
    sym = symbol.upper().strip()
    stock = _ensure_stock_exists(db, sym)
    company = db.query(Company).filter(Company.id == stock.company_id).first()

    if refresh:
        quote = provider_registry.get_quote(sym)
        if quote:
            stock.current_price = quote.current_price
            stock.previous_close = quote.previous_close
            stock.day_high = quote.day_high or stock.day_high
            stock.day_low = quote.day_low or stock.day_low
            stock.week_52_high = quote.week_52_high or stock.week_52_high
            stock.week_52_low = quote.week_52_low or stock.week_52_low
            stock.volume = quote.volume
            stock.avg_volume = quote.avg_volume or stock.avg_volume
            stock.market_cap = quote.market_cap or stock.market_cap
            stock.data_mode = quote.data_mode
            stock.data_source = quote.data_source
            stock.last_updated = quote.timestamp
            db.commit()

    cur = stock.current_price or 0.0
    prev = stock.previous_close or cur
    chg = round(cur - prev, 2)
    chg_pct = round((chg / prev) * 100.0, 2) if prev else 0.0

    return {
        "symbol": stock.symbol,
        "exchange": stock.exchange,
        "company_name": company.name if company else stock.symbol,
        "sector": company.sector_name if company else "Unknown",
        "industry": company.industry if company else "Unknown",
        "currency": company.currency if company else "INR",
        "description": company.description if company else "",
        "current_price": cur,
        "previous_close": prev,
        "change": chg,
        "pct_change": chg_pct,
        "day_high": stock.day_high,
        "day_low": stock.day_low,
        "week_52_high": stock.week_52_high,
        "week_52_low": stock.week_52_low,
        "volume": stock.volume,
        "avg_volume": stock.avg_volume,
        "market_cap": stock.market_cap,
        "data_mode": stock.data_mode,
        "data_source": stock.data_source,
        "last_updated": stock.last_updated.isoformat() if stock.last_updated else None,
    }


@router.get("/{symbol}/history")
def get_stock_history(
    symbol: str,
    period: str = Query(default="3M"),
    benchmark: str = Query(default="^NSEI"),
    db: Session = Depends(get_db),
):
    sym = symbol.upper().strip()
    stock = db.query(Stock).filter(Stock.symbol == sym).first()
    bars = provider_registry.get_history(sym, period=period)
    data_mode = "historical"

    series = []
    if bars:
        series = [
            {
                "timestamp": b.timestamp.isoformat(),
                "date": b.timestamp.strftime("%Y-%m-%d %H:%M") if period in ("intraday", "1D", "5D") else b.timestamp.strftime("%Y-%m-%d"),
                "open": b.open,
                "high": b.high,
                "low": b.low,
                "close": b.close,
                "volume": b.volume,
            }
            for b in bars
        ]
    elif stock:
        data_mode = "demo"
        db_bars = db.query(StockPrice).filter(StockPrice.stock_id == stock.id).order_by(StockPrice.timestamp.asc()).all()
        series = [
            {
                "timestamp": b.timestamp.isoformat(),
                "date": b.timestamp.strftime("%Y-%m-%d"),
                "open": b.open,
                "high": b.high,
                "low": b.low,
                "close": b.close,
                "volume": b.volume,
            }
            for b in db_bars
        ]

    # Benchmark comparison series (normalized % return)
    bench_bars = provider_registry.get_history(benchmark, period=period)
    bench_map = {}
    if bench_bars:
        base_b = bench_bars[0].close or 1.0
        for bb in bench_bars:
            key = bb.timestamp.strftime("%Y-%m-%d %H:%M") if period in ("intraday", "1D", "5D") else bb.timestamp.strftime("%Y-%m-%d")
            bench_map[key] = round(((bb.close - base_b) / base_b) * 100.0, 2)

    if series:
        base_s = series[0]["close"] or 1.0
        for pt in series:
            pt["stock_return_pct"] = round(((pt["close"] - base_s) / base_s) * 100.0, 2)
            pt["benchmark_return_pct"] = bench_map.get(pt["date"])

    return {"symbol": sym, "period": period, "benchmark": benchmark, "data_mode": data_mode, "bars": series}


@router.get("/{symbol}/fundamentals")
def get_stock_fundamentals(symbol: str, db: Session = Depends(get_db)):
    sym = symbol.upper().strip()
    stock = db.query(Stock).filter(Stock.symbol == sym).first()
    live_fund = provider_registry.get_fundamentals(sym)
    if live_fund:
        return live_fund.__dict__
    if stock:
        latest = db.query(CompanyFundamental).filter(CompanyFundamental.company_id == stock.company_id).order_by(CompanyFundamental.id.desc()).first()
        if latest:
            return {
                "symbol": sym,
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
                "quarterly_comparison": (latest.raw_metrics or {}).get("quarterly_comparison", []),
                "source": latest.source,
                "data_mode": "demo",
            }
    raise HTTPException(status_code=404, detail="Fundamentals not found")


@router.get("/{symbol}/news")
def get_stock_news(symbol: str, db: Session = Depends(get_db)):
    sym = symbol.upper().strip()
    stock = db.query(Stock).filter(Stock.symbol == sym).first()
    company_name = stock.company.name if stock and stock.company else sym
    live = fetch_company_news(sym, company_name, limit=10)
    if live:
        return {
            "symbol": sym,
            "data_mode": "live",
            "articles": [
                {
                    "headline": a.headline,
                    "summary": a.summary,
                    "publisher": a.publisher,
                    "published_at": a.published_at.isoformat(),
                    "url": a.url,
                    "category": a.category,
                    "relevance_score": a.relevance_score,
                    "is_demo_data": False,
                }
                for a in live
            ],
        }
    rows = db.query(NewsArticle).filter(NewsArticle.related_symbol == sym).order_by(NewsArticle.published_at.desc()).limit(10).all()
    return {
        "symbol": sym,
        "data_mode": "demo" if any(r.is_demo_data for r in rows) else "historical",
        "articles": [
            {
                "id": r.id,
                "headline": r.headline,
                "summary": r.summary,
                "publisher": r.publisher,
                "published_at": r.published_at.isoformat(),
                "url": r.url,
                "category": r.category,
                "relevance_score": r.relevance_score,
                "is_demo_data": r.is_demo_data,
                "sentiment": {
                    "classification": r.sentiment.classification,
                    "score": r.sentiment.sentiment_score,
                    "explanation": r.sentiment.explanation,
                } if r.sentiment else None,
            }
            for r in rows
        ],
    }


@router.get("/{symbol}/technical")
def get_stock_technical(symbol: str, period: str = Query(default="6M"), db: Session = Depends(get_db)):
    hist = get_stock_history(symbol=symbol, period=period, db=db)
    tech = compute_technical_indicators(hist["bars"])
    return {"symbol": symbol.upper(), "data_mode": hist["data_mode"], **tech}
