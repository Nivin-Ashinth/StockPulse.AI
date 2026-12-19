from typing import Any, Dict, List, Optional
from app.core.config import get_settings
from app.services.providers.base import FundamentalData, MarketDataProvider, OHLCVBar, QuoteData
from app.services.providers.external_providers import AlphaVantageProvider, FMPProvider
from app.services.providers.yfinance_provider import YFinanceProvider

settings = get_settings()


class ProviderRegistry:
    """Routes market data queries across configured providers cleanly."""

    def __init__(self) -> None:
        self.yfinance = YFinanceProvider()
        self.alpha_vantage = AlphaVantageProvider()
        self.fmp = FMPProvider()

    def _ordered_providers(self) -> List[MarketDataProvider]:
        if settings.DATA_MODE == "demo":
            return []
        pref = settings.MARKET_DATA_PROVIDER.lower()
        providers: List[MarketDataProvider] = []
        if pref == "fmp" and settings.FMP_API_KEY:
            providers.append(self.fmp)
        elif pref == "alpha_vantage" and settings.ALPHA_VANTAGE_API_KEY:
            providers.append(self.alpha_vantage)
        providers.append(self.yfinance)
        return providers

    def get_quote(self, symbol: str) -> Optional[QuoteData]:
        for provider in self._ordered_providers():
            quote = provider.get_quote(symbol)
            if quote is not None:
                return quote
        return None

    def get_history(self, symbol: str, period: str = "3M", interval: str = "1d") -> List[OHLCVBar]:
        for provider in self._ordered_providers():
            bars = provider.get_history(symbol, period=period, interval=interval)
            if bars:
                return bars
        return []

    def get_fundamentals(self, symbol: str) -> Optional[FundamentalData]:
        for provider in self._ordered_providers():
            fund = provider.get_fundamentals(symbol)
            if fund is not None:
                return fund
        return None

    def get_institutional(self, symbol: str) -> Optional[Dict[str, Any]]:
        for provider in self._ordered_providers():
            inst = provider.get_institutional(symbol)
            if inst is not None:
                return inst
        return None


provider_registry = ProviderRegistry()
