import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import httpx
from app.core.config import get_settings
from app.services.providers.base import FundamentalData, MarketDataProvider, OHLCVBar, QuoteData

logger = logging.getLogger("stockpulse.providers.external")
settings = get_settings()


class AlphaVantageProvider(MarketDataProvider):
    name = "Alpha Vantage"

    def get_quote(self, symbol: str) -> Optional[QuoteData]:
        if not settings.ALPHA_VANTAGE_API_KEY:
            return None
        try:
            url = "https://www.alphavantage.co/query"
            params = {"function": "GLOBAL_QUOTE", "symbol": symbol, "apikey": settings.ALPHA_VANTAGE_API_KEY}
            with httpx.Client(timeout=8.0) as client:
                resp = client.get(url, params=params)
                data = resp.json().get("Global Quote", {})
            if not data or not data.get("05. price"):
                return None
            return QuoteData(
                symbol=symbol,
                exchange="NSE" if symbol.endswith(".NS") else "US",
                company_name=None,
                current_price=float(data["05. price"]),
                previous_close=float(data.get("08. previous close") or data["05. price"]),
                day_high=float(data.get("03. high") or data["05. price"]),
                day_low=float(data.get("04. low") or data["05. price"]),
                week_52_high=None,
                week_52_low=None,
                volume=float(data.get("06. volume") or 0),
                avg_volume=None,
                market_cap=None,
                sector=None,
                industry=None,
                currency="INR" if symbol.endswith(".NS") else "USD",
                data_mode="delayed",
                data_source=self.name,
                timestamp=datetime.now(timezone.utc),
            )
        except Exception as exc:
            logger.warning("AlphaVantage quote failed for %s: %s", symbol, exc)
            return None

    def get_history(self, symbol: str, period: str = "3M", interval: str = "1d") -> List[OHLCVBar]:
        return []

    def get_fundamentals(self, symbol: str) -> Optional[FundamentalData]:
        return None

    def get_institutional(self, symbol: str) -> Optional[Dict[str, Any]]:
        return None


class FMPProvider(MarketDataProvider):
    name = "Financial Modeling Prep"

    def get_quote(self, symbol: str) -> Optional[QuoteData]:
        if not settings.FMP_API_KEY:
            return None
        try:
            url = f"https://financialmodelingprep.com/api/v3/quote/{symbol}"
            with httpx.Client(timeout=8.0) as client:
                resp = client.get(url, params={"apikey": settings.FMP_API_KEY})
                arr = resp.json()
            if not isinstance(arr, list) or not arr:
                return None
            q = arr[0]
            return QuoteData(
                symbol=symbol,
                exchange=str(q.get("exchange") or "US"),
                company_name=q.get("name"),
                current_price=float(q["price"]),
                previous_close=float(q.get("previousClose") or q["price"]),
                day_high=q.get("dayHigh"),
                day_low=q.get("dayLow"),
                week_52_high=q.get("yearHigh"),
                week_52_low=q.get("yearLow"),
                volume=float(q.get("volume") or 0),
                avg_volume=q.get("avgVolume"),
                market_cap=q.get("marketCap"),
                sector=None,
                industry=None,
                currency="INR" if symbol.endswith((".NS", ".BO")) else "USD",
                data_mode="delayed",
                data_source=self.name,
                timestamp=datetime.now(timezone.utc),
            )
        except Exception as exc:
            logger.warning("FMP quote failed for %s: %s", symbol, exc)
            return None

    def get_history(self, symbol: str, period: str = "3M", interval: str = "1d") -> List[OHLCVBar]:
        return []

    def get_fundamentals(self, symbol: str) -> Optional[FundamentalData]:
        return None

    def get_institutional(self, symbol: str) -> Optional[Dict[str, Any]]:
        return None
