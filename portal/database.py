"""SQLAlchemy async engine and session factory."""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from .config import settings

engine = create_async_engine(settings.database_url, echo=False)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        yield session


async def init_db() -> None:
    """Create all tables on first startup, then apply additive column migrations.

    create_all() creates missing TABLES but never adds a column to an existing
    table. For lightweight additive columns (no migration framework here) we guard
    on PRAGMA table_info and ALTER TABLE if absent — idempotent and safe on SQLite.
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await _ensure_column(conn, "llm_configs", "tavily_encrypted_key", "TEXT")


async def _ensure_column(conn, table: str, column: str, sql_type: str) -> None:
    """Add `column` to `table` if it does not already exist (additive migration)."""
    rows = await conn.exec_driver_sql(f"PRAGMA table_info({table})")
    existing = {r[1] for r in rows}
    if column not in existing:
        await conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {column} {sql_type}")
