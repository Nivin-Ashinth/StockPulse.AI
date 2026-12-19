"""Initial StockPulse AI schema (21 tables + pgvector support)

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-15
"""
from alembic import op
from app.database.base import Base
import app.models.entities  # noqa: F401

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
