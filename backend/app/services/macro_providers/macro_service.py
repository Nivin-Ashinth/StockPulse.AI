from datetime import datetime, timezone
import logging
from typing import Any, Dict, List
import httpx
from app.core.cache import cache_client
from app.core.config import get_settings
from app.services.providers.registry import provider_registry

logger = logging.getLogger("stockpulse.macro")
settings = get_settings()

MACRO_TICKERS = [
    ("BZ=F", "Brent Crude Oil", "Commodities", "USD/bbl"),
    ("GC=F", "Gold Futures", "Commodities", "USD/oz"),
    ("INR=X", "USD / INR Exchange Rate", "Currency", "INR"),
    ("^TNX", "US 10Y Treasury Yield", "Interest Rates", "%"),
    ("^GSPC", "S&P 500", "Global Equities", "Index"),
    ("^IXIC", "NASDAQ Composite", "Global Equities", "Index"),
    ("^N225", "Nikkei 225", "Asian Markets", "Index"),
]


def fetch_live_macro_snapshot() -> List[Dict[str, Any]]:
    if settings.DATA_MODE == "demo":
        return []

    cache_key = "macro:snapshot"
    cached = cache_client.get_json(cache_key)
    if cached:
        return cached

    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=len(MACRO_TICKERS)) as pool:
        quotes_map = dict(zip([m[0] for m in MACRO_TICKERS], pool.map(lambda m: provider_registry.get_quote(m[0]), MACRO_TICKERS)))

    results: List[Dict[str, Any]] = []
    for sym, label, category, unit in MACRO_TICKERS:
        q = quotes_map.get(sym)
        if q and q.previous_close:
            chg_pct = round(((q.current_price - q.previous_close) / q.previous_close) * 100.0, 2)
            results.append({
                "symbol": sym,
                "name": label,
                "category": category,
                "value": round(q.current_price, 2),
                "unit": unit,
                "change_pct": chg_pct,
                "source": q.data_source,
                "data_mode": q.data_mode,
                "timestamp": q.timestamp.isoformat(),
            })

    if settings.FRED_API_KEY:
        try:
            with httpx.Client(timeout=6.0) as client:
                r = client.get(
                    "https://api.stlouisfed.org/fred/series/observations",
                    params={"series_id": "CPIAUCSL", "api_key": settings.FRED_API_KEY, "file_type": "json", "sort_order": "desc", "limit": 2},
                )
                obs = r.json().get("observations", [])
                if obs:
                    results.append({
                        "symbol": "CPIAUCSL",
                        "name": "US CPI Inflation Index",
                        "category": "Inflation",
                        "value": obs[0].get("value"),
                        "unit": "Index",
                        "change_pct": 0.0,
                        "source": "FRED",
                        "data_mode": "historical",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    })
        except Exception as exc:
            logger.warning("FRED fetch failed: %s", exc)

    if results:
        cache_client.set_json(cache_key, results, ttl_seconds=600)
    return results
