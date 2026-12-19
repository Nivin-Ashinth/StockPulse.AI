import logging
from typing import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker
from app.core.config import get_settings
from app.database.base import Base
import app.models.entities  # noqa: F401

logger = logging.getLogger("stockpulse.db")
settings = get_settings()


def _create_engine():
    db_url = settings.effective_database_url
    connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
    return create_engine(db_url, connect_args=connect_args, pool_pre_ping=True, future=True)


engine = _create_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


def init_db() -> None:
    """Ensure pgvector extension (when PostgreSQL) and all ORM tables exist."""
    if not settings.effective_database_url.startswith("sqlite"):
        try:
            with engine.begin() as conn:
                conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        except Exception as exc:
            logger.warning("Could not enable pgvector extension automatically: %s", exc)
    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
