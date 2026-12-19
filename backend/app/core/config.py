from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "StockPulse AI"
    APP_ENV: str = "development"
    DEBUG: bool = True
    SECRET_KEY: str = "dev-insecure-secret-key-change-in-production-stockpulse-ai-2026"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Database
    DATABASE_URL: str = "postgresql+psycopg2://stockpulse:stockpulse_password@localhost:5432/stockpulse_db"
    USE_SQLITE_FALLBACK: bool = True
    SQLITE_PATH: str = "./stockpulse_local.db"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    USE_FAKEREDIS_FALLBACK: bool = True

    # Data & Monitoring
    DATA_MODE: str = "hybrid"  # live | demo | hybrid
    MARKET_DATA_PROVIDER: str = "yfinance"
    DEFAULT_MOVEMENT_THRESHOLD_PCT: float = 3.0
    DEFAULT_VOLUME_MULTIPLIER: float = 2.0
    MONITOR_INTERVAL_SECONDS: int = 300
    AGENT_TIMEOUT_SECONDS: int = 35
    AGENT_MAX_RETRIES: int = 2

    # LLM Provider
    LLM_PROVIDER: str = "none"  # openai | gemini | anthropic | none
    LLM_MODEL: str = "gpt-4o-mini"
    OPENAI_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    ANTHROPIC_API_KEY: str = ""

    # External Data Providers
    ALPHA_VANTAGE_API_KEY: str = ""
    FMP_API_KEY: str = ""
    TWELVE_DATA_API_KEY: str = ""
    NEWSAPI_KEY: str = ""
    GNEWS_API_KEY: str = ""
    FRED_API_KEY: str = ""

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def effective_database_url(self) -> str:
        if self.USE_SQLITE_FALLBACK:
            return f"sqlite:///{self.SQLITE_PATH}"
        return self.DATABASE_URL


@lru_cache
def get_settings() -> Settings:
    return Settings()
