import json
from datetime import datetime, timezone
from typing import Any, List, Optional
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator, TEXT
from app.database.base import Base

try:
    from pgvector.sqlalchemy import Vector as PgVector
except Exception:
    PgVector = None


class EmbeddingVector(TypeDecorator):
    """Stores 384-dim embeddings using pgvector on PostgreSQL and JSON text on SQLite."""

    impl = TEXT
    cache_ok = True

    def __init__(self, dimensions: int = 384) -> None:
        super().__init__()
        self.dimensions = dimensions

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql" and PgVector is not None:
            return dialect.type_descriptor(PgVector(self.dimensions))
        return dialect.type_descriptor(TEXT())

    def process_bind_param(self, value: Optional[List[float]], dialect):
        if value is None:
            return None
        if dialect.name == "postgresql" and PgVector is not None:
            return value
        return json.dumps(value)

    def process_result_value(self, value: Any, dialect):
        if value is None:
            return None
        if isinstance(value, list):
            return value
        if isinstance(value, str):
            try:
                return json.loads(value)
            except Exception:
                return None
        return list(value)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="analyst", nullable=False)
    theme_preference: Mapped[str] = mapped_column(String(16), default="dark", nullable=False)
    default_exchange: Mapped[str] = mapped_column(String(16), default="NSE", nullable=False)
    movement_threshold_pct: Mapped[float] = mapped_column(Float, default=3.0, nullable=False)
    volume_multiplier_threshold: Mapped[float] = mapped_column(Float, default=2.0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    watchlists: Mapped[List["Watchlist"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    alerts: Mapped[List["UserAlert"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    notifications: Mapped[List["Notification"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Sector(Base):
    __tablename__ = "sectors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    benchmark_index: Mapped[Optional[str]] = mapped_column(String(64))
    description: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    companies: Mapped[List["Company"]] = relationship(back_populates="sector_rel")
    performances: Mapped[List["SectorPerformance"]] = relationship(back_populates="sector_rel", cascade="all, delete-orphan")


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    ticker_root: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    sector_id: Mapped[Optional[int]] = mapped_column(ForeignKey("sectors.id"), nullable=True)
    sector_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    industry: Mapped[str] = mapped_column(String(120), nullable=False)
    country: Mapped[str] = mapped_column(String(64), default="India")
    currency: Mapped[str] = mapped_column(String(12), default="INR")
    description: Mapped[Optional[str]] = mapped_column(Text)
    website: Mapped[Optional[str]] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    sector_rel: Mapped[Optional["Sector"]] = relationship(back_populates="companies")
    stocks: Mapped[List["Stock"]] = relationship(back_populates="company", cascade="all, delete-orphan")
    fundamentals: Mapped[List["CompanyFundamental"]] = relationship(back_populates="company", cascade="all, delete-orphan")


class Stock(Base):
    __tablename__ = "stocks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    exchange: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    current_price: Mapped[Optional[float]] = mapped_column(Float)
    previous_close: Mapped[Optional[float]] = mapped_column(Float)
    day_high: Mapped[Optional[float]] = mapped_column(Float)
    day_low: Mapped[Optional[float]] = mapped_column(Float)
    week_52_high: Mapped[Optional[float]] = mapped_column(Float)
    week_52_low: Mapped[Optional[float]] = mapped_column(Float)
    volume: Mapped[Optional[float]] = mapped_column(Float)
    avg_volume: Mapped[Optional[float]] = mapped_column(Float)
    market_cap: Mapped[Optional[float]] = mapped_column(Float)
    data_mode: Mapped[str] = mapped_column(String(24), default="delayed", nullable=False)
    data_source: Mapped[str] = mapped_column(String(64), default="yfinance", nullable=False)
    last_updated: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    company: Mapped["Company"] = relationship(back_populates="stocks")
    prices: Mapped[List["StockPrice"]] = relationship(back_populates="stock", cascade="all, delete-orphan")
    technicals: Mapped[List["TechnicalIndicator"]] = relationship(back_populates="stock", cascade="all, delete-orphan")
    institutional_records: Mapped[List["InstitutionalActivity"]] = relationship(back_populates="stock", cascade="all, delete-orphan")
    movements: Mapped[List["DetectedMovement"]] = relationship(back_populates="stock", cascade="all, delete-orphan")
    investigations: Mapped[List["Investigation"]] = relationship(back_populates="stock", cascade="all, delete-orphan")


class StockPrice(Base):
    __tablename__ = "stock_prices"
    __table_args__ = (
        Index("ix_stock_prices_stock_ts", "stock_id", "timestamp"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    stock_id: Mapped[int] = mapped_column(ForeignKey("stocks.id"), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    interval: Mapped[str] = mapped_column(String(16), default="1d", nullable=False)
    open: Mapped[float] = mapped_column(Float, nullable=False)
    high: Mapped[float] = mapped_column(Float, nullable=False)
    low: Mapped[float] = mapped_column(Float, nullable=False)
    close: Mapped[float] = mapped_column(Float, nullable=False)
    volume: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    source: Mapped[str] = mapped_column(String(64), default="yfinance", nullable=False)

    stock: Mapped["Stock"] = relationship(back_populates="prices")


class MarketIndex(Base):
    __tablename__ = "market_indices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    region: Mapped[str] = mapped_column(String(32), default="India", nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    previous_close: Mapped[float] = mapped_column(Float, nullable=False)
    change: Mapped[float] = mapped_column(Float, nullable=False)
    change_pct: Mapped[float] = mapped_column(Float, nullable=False)
    data_mode: Mapped[str] = mapped_column(String(24), default="delayed", nullable=False)
    source: Mapped[str] = mapped_column(String(64), default="yfinance", nullable=False)
    last_updated: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class CompanyFundamental(Base):
    __tablename__ = "company_fundamentals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False, index=True)
    period_label: Mapped[str] = mapped_column(String(32), nullable=False)
    fiscal_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    revenue: Mapped[Optional[float]] = mapped_column(Float)
    net_profit: Mapped[Optional[float]] = mapped_column(Float)
    ebitda: Mapped[Optional[float]] = mapped_column(Float)
    eps: Mapped[Optional[float]] = mapped_column(Float)
    pe_ratio: Mapped[Optional[float]] = mapped_column(Float)
    pb_ratio: Mapped[Optional[float]] = mapped_column(Float)
    roe: Mapped[Optional[float]] = mapped_column(Float)
    roce: Mapped[Optional[float]] = mapped_column(Float)
    debt_to_equity: Mapped[Optional[float]] = mapped_column(Float)
    operating_margin: Mapped[Optional[float]] = mapped_column(Float)
    profit_margin: Mapped[Optional[float]] = mapped_column(Float)
    dividend_yield: Mapped[Optional[float]] = mapped_column(Float)
    raw_metrics: Mapped[Optional[dict]] = mapped_column(JSON)
    source: Mapped[str] = mapped_column(String(64), default="yfinance")
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    company: Mapped["Company"] = relationship(back_populates="fundamentals")


class NewsArticle(Base):
    __tablename__ = "news_articles"
    __table_args__ = (
        Index("ix_news_published_at", "published_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    url: Mapped[str] = mapped_column(String(1000), unique=True, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    headline: Mapped[str] = mapped_column(String(500), nullable=False)
    summary: Mapped[Optional[str]] = mapped_column(Text)
    publisher: Mapped[str] = mapped_column(String(150), nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    related_symbol: Mapped[Optional[str]] = mapped_column(String(32), index=True)
    sector_name: Mapped[Optional[str]] = mapped_column(String(120), index=True)
    category: Mapped[str] = mapped_column(String(64), default="market_news")
    relevance_score: Mapped[float] = mapped_column(Float, default=0.5)
    is_full_text_available: Mapped[bool] = mapped_column(Boolean, default=False)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, default=False)
    embedding: Mapped[Optional[List[float]]] = mapped_column(EmbeddingVector(384), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    sentiment: Mapped[Optional["NewsSentiment"]] = relationship(back_populates="article", uselist=False, cascade="all, delete-orphan")


class NewsSentiment(Base):
    __tablename__ = "news_sentiments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("news_articles.id"), unique=True, nullable=False)
    classification: Mapped[str] = mapped_column(String(32), nullable=False)  # Very Positive .. Very Negative
    sentiment_score: Mapped[float] = mapped_column(Float, nullable=False)  # -1 to +1
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    scope: Mapped[str] = mapped_column(String(32), default="company_specific")
    short_term_impact: Mapped[str] = mapped_column(String(32), default="Neutral")
    long_term_impact: Mapped[str] = mapped_column(String(32), default="Neutral")
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    analyzer_method: Mapped[str] = mapped_column(String(64), default="vader+financial_lexicon")
    analyzed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    article: Mapped["NewsArticle"] = relationship(back_populates="sentiment")


class SectorPerformance(Base):
    __tablename__ = "sector_performance"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sector_id: Mapped[int] = mapped_column(ForeignKey("sectors.id"), nullable=False, index=True)
    benchmark_symbol: Mapped[Optional[str]] = mapped_column(String(32))
    day_change_pct: Mapped[float] = mapped_column(Float, default=0.0)
    week_change_pct: Mapped[float] = mapped_column(Float, default=0.0)
    month_change_pct: Mapped[float] = mapped_column(Float, default=0.0)
    advancers: Mapped[int] = mapped_column(Integer, default=0)
    decliners: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    sector_rel: Mapped["Sector"] = relationship(back_populates="performances")


class TechnicalIndicator(Base):
    __tablename__ = "technical_indicators"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    stock_id: Mapped[int] = mapped_column(ForeignKey("stocks.id"), nullable=False, index=True)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    rsi_14: Mapped[Optional[float]] = mapped_column(Float)
    macd: Mapped[Optional[float]] = mapped_column(Float)
    macd_signal: Mapped[Optional[float]] = mapped_column(Float)
    macd_hist: Mapped[Optional[float]] = mapped_column(Float)
    sma_20: Mapped[Optional[float]] = mapped_column(Float)
    sma_50: Mapped[Optional[float]] = mapped_column(Float)
    sma_200: Mapped[Optional[float]] = mapped_column(Float)
    ema_20: Mapped[Optional[float]] = mapped_column(Float)
    bb_upper: Mapped[Optional[float]] = mapped_column(Float)
    bb_lower: Mapped[Optional[float]] = mapped_column(Float)
    vwap: Mapped[Optional[float]] = mapped_column(Float)
    atr_14: Mapped[Optional[float]] = mapped_column(Float)
    relative_volume: Mapped[Optional[float]] = mapped_column(Float)
    historical_volatility: Mapped[Optional[float]] = mapped_column(Float)
    support_level: Mapped[Optional[float]] = mapped_column(Float)
    resistance_level: Mapped[Optional[float]] = mapped_column(Float)
    signals: Mapped[Optional[dict]] = mapped_column(JSON)

    stock: Mapped["Stock"] = relationship(back_populates="technicals")


class InstitutionalActivity(Base):
    __tablename__ = "institutional_activity"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    stock_id: Mapped[int] = mapped_column(ForeignKey("stocks.id"), nullable=False, index=True)
    reporting_date: Mapped[str] = mapped_column(String(32), nullable=False)
    data_frequency: Mapped[str] = mapped_column(String(32), default="Quarterly", nullable=False)
    fii_holding_pct: Mapped[Optional[float]] = mapped_column(Float)
    dii_holding_pct: Mapped[Optional[float]] = mapped_column(Float)
    mutual_fund_pct: Mapped[Optional[float]] = mapped_column(Float)
    promoter_holding_pct: Mapped[Optional[float]] = mapped_column(Float)
    promoter_pledge_pct: Mapped[Optional[float]] = mapped_column(Float)
    institutional_ownership_pct: Mapped[Optional[float]] = mapped_column(Float)
    recent_bulk_block_deals: Mapped[Optional[list]] = mapped_column(JSON)
    insider_transactions: Mapped[Optional[list]] = mapped_column(JSON)
    source: Mapped[str] = mapped_column(String(120), default="Exchange Disclosures / yfinance")
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    stock: Mapped["Stock"] = relationship(back_populates="institutional_records")


class MacroeconomicEvent(Base):
    __tablename__ = "macroeconomic_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    region: Mapped[str] = mapped_column(String(64), default="India / Global")
    indicator_value: Mapped[Optional[str]] = mapped_column(String(120))
    impact_direction: Mapped[str] = mapped_column(String(24), default="Neutral")
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(120), nullable=False)
    source_url: Mapped[Optional[str]] = mapped_column(String(500))
    event_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, default=False)


class DetectedMovement(Base):
    __tablename__ = "detected_movements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    stock_id: Mapped[int] = mapped_column(ForeignKey("stocks.id"), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    movement_type: Mapped[str] = mapped_column(String(64), nullable=False)
    current_price: Mapped[float] = mapped_column(Float, nullable=False)
    previous_close: Mapped[float] = mapped_column(Float, nullable=False)
    price_change: Mapped[float] = mapped_column(Float, nullable=False)
    pct_change: Mapped[float] = mapped_column(Float, nullable=False)
    volume: Mapped[float] = mapped_column(Float, default=0.0)
    volume_ratio: Mapped[float] = mapped_column(Float, default=1.0)
    threshold_triggered: Mapped[str] = mapped_column(String(120), nullable=False)
    event_fingerprint: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    stock: Mapped["Stock"] = relationship(back_populates="movements")
    investigations: Mapped[List["Investigation"]] = relationship(back_populates="movement")


class Investigation(Base):
    __tablename__ = "investigations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    stock_id: Mapped[int] = mapped_column(ForeignKey("stocks.id"), nullable=False, index=True)
    movement_id: Mapped[Optional[int]] = mapped_column(ForeignKey("detected_movements.id"), nullable=True)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    period: Mapped[str] = mapped_column(String(32), default="1D", nullable=False)
    trigger_type: Mapped[str] = mapped_column(String(32), default="manual", nullable=False)  # manual | automated
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)  # pending | running | completed | failed
    data_mode: Mapped[str] = mapped_column(String(24), default="hybrid", nullable=False)
    price_at_investigation: Mapped[Optional[float]] = mapped_column(Float)
    previous_close: Mapped[Optional[float]] = mapped_column(Float)
    pct_change: Mapped[Optional[float]] = mapped_column(Float)
    volume_change_pct: Mapped[Optional[float]] = mapped_column(Float)
    benchmark_pct_change: Mapped[Optional[float]] = mapped_column(Float)
    movement_scope: Mapped[Optional[str]] = mapped_column(String(64))  # company-specific | sector-wide | market-wide | mixed
    confidence_level: Mapped[Optional[str]] = mapped_column(String(32))  # High | Moderate | Low
    confidence_score: Mapped[Optional[float]] = mapped_column(Float)
    main_reason: Mapped[Optional[str]] = mapped_column(Text)
    executive_summary: Mapped[Optional[str]] = mapped_column(Text)
    report_payload: Mapped[Optional[dict]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    stock: Mapped["Stock"] = relationship(back_populates="investigations")
    movement: Mapped[Optional["DetectedMovement"]] = relationship(back_populates="investigations")
    agent_executions: Mapped[List["AgentExecution"]] = relationship(back_populates="investigation", cascade="all, delete-orphan")
    agent_reports: Mapped[List["AgentReport"]] = relationship(back_populates="investigation", cascade="all, delete-orphan")
    evidence_items: Mapped[List["InvestigationEvidence"]] = relationship(back_populates="investigation", cascade="all, delete-orphan")


class AgentExecution(Base):
    __tablename__ = "agent_executions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    investigation_id: Mapped[int] = mapped_column(ForeignKey("investigations.id"), nullable=False, index=True)
    agent_name: Mapped[str] = mapped_column(String(100), nullable=False)
    agent_key: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="Pending", nullable=False)  # Pending | Running | Completed | Failed
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    execution_time_ms: Mapped[Optional[float]] = mapped_column(Float)
    summary: Mapped[Optional[str]] = mapped_column(Text)
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    investigation: Mapped["Investigation"] = relationship(back_populates="agent_executions")


class AgentReport(Base):
    __tablename__ = "agent_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    investigation_id: Mapped[int] = mapped_column(ForeignKey("investigations.id"), nullable=False, index=True)
    agent_key: Mapped[str] = mapped_column(String(64), nullable=False)
    agent_name: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0)
    data_freshness: Mapped[str] = mapped_column(String(32), default="delayed")
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    investigation: Mapped["Investigation"] = relationship(back_populates="agent_reports")


class InvestigationEvidence(Base):
    __tablename__ = "investigation_evidence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    investigation_id: Mapped[int] = mapped_column(ForeignKey("investigations.id"), nullable=False, index=True)
    rank: Mapped[int] = mapped_column(Integer, default=1)
    factor_title: Mapped[str] = mapped_column(String(255), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    impact_direction: Mapped[str] = mapped_column(String(24), nullable=False)  # Positive | Negative | Neutral
    evidence_strength: Mapped[str] = mapped_column(String(24), nullable=False)  # Strong | Moderate | Weak
    fact_classification: Mapped[str] = mapped_column(String(32), default="Confirmed Fact")  # Confirmed Fact | Market Observation | AI Hypothesis
    source: Mapped[str] = mapped_column(String(150), nullable=False)
    source_url: Mapped[Optional[str]] = mapped_column(String(500))
    published_at: Mapped[Optional[str]] = mapped_column(String(64))
    confidence_score: Mapped[float] = mapped_column(Float, default=0.5)

    investigation: Mapped["Investigation"] = relationship(back_populates="evidence_items")


class Watchlist(Base):
    __tablename__ = "watchlists"
    __table_args__ = (
        UniqueConstraint("user_id", "symbol", name="uq_watchlist_user_symbol"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(255))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped["User"] = relationship(back_populates="watchlists")


class UserAlert(Base):
    __tablename__ = "user_alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    alert_type: Mapped[str] = mapped_column(String(32), nullable=False)  # pct_move | volume_spike | significant_news
    threshold_value: Mapped[float] = mapped_column(Float, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_triggered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped["User"] = relationship(back_populates="alerts")


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    symbol: Mapped[Optional[str]] = mapped_column(String(32))
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(24), default="info")  # info | bullish | bearish | warning
    investigation_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    user: Mapped[Optional["User"]] = relationship(back_populates="notifications")
