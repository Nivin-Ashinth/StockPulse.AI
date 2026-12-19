from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional


@dataclass
class QuoteData:
    symbol: str
    exchange: str
    company_name: Optional[str]
    current_price: float
    previous_close: float
    day_high: Optional[float]
    day_low: Optional[float]
    week_52_high: Optional[float]
    week_52_low: Optional[float]
    volume: float
    avg_volume: Optional[float]
    market_cap: Optional[float]
    sector: Optional[str]
    industry: Optional[str]
    currency: str
    data_mode: str  # live | delayed | historical | demo
    data_source: str
    timestamp: datetime


@dataclass
class OHLCVBar:
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass
class FundamentalData:
    symbol: str
    period_label: str
    revenue: Optional[float] = None
    net_profit: Optional[float] = None
    ebitda: Optional[float] = None
    eps: Optional[float] = None
    pe_ratio: Optional[float] = None
    pb_ratio: Optional[float] = None
    roe: Optional[float] = None
    roce: Optional[float] = None
    debt_to_equity: Optional[float] = None
    operating_margin: Optional[float] = None
    profit_margin: Optional[float] = None
    dividend_yield: Optional[float] = None
    quarterly_comparison: List[Dict[str, Any]] = field(default_factory=list)
    source: str = "yfinance"
    data_mode: str = "historical"


class MarketDataProvider(ABC):
    """Provider abstraction layer so data vendors can be swapped cleanly."""

    name: str = "base"

    @abstractmethod
    def get_quote(self, symbol: str) -> Optional[QuoteData]:
        ...

    @abstractmethod
    def get_history(self, symbol: str, period: str = "3mo", interval: str = "1d") -> List[OHLCVBar]:
        ...

    @abstractmethod
    def get_fundamentals(self, symbol: str) -> Optional[FundamentalData]:
        ...

    @abstractmethod
    def get_institutional(self, symbol: str) -> Optional[Dict[str, Any]]:
        ...
