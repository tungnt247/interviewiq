import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core.config import get_settings

# JSON on SQLite (dev/tests), JSONB on Postgres (indexable, smaller).
JSONType = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(UTC)


def new_id() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )


class IdMixin:
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)


def _make_engine(url: str) -> AsyncEngine:
    s = get_settings()
    kwargs: dict = {"future": True}
    if not url.startswith("sqlite"):
        kwargs |= {
            "pool_size": s.db_pool_size,
            "max_overflow": s.db_max_overflow,
            "pool_pre_ping": True,
        }
    return create_async_engine(url, **kwargs)


engine: AsyncEngine = _make_engine(get_settings().database_url)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


def configure_engine(url: str) -> None:
    """Re-point the global engine (used by tests for an isolated in-memory DB)."""
    global engine
    engine = _make_engine(url)
    SessionLocal.configure(bind=engine)


async def create_schema() -> None:
    """Dev/test only — production schema is owned by Alembic."""
    from app.db import models  # noqa: F401  (register all tables)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Request-scoped unit of work: commit on success, rollback on error.

    Repositories only `flush()`; the transaction boundary lives here (and in workers),
    so one request = one transaction regardless of how many repositories it touches.
    """
    async with SessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
