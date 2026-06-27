"""Async database engine/session. Shared by the API and (via asyncio.run) the worker.

The CTE-based thread retrieval and tree writes use SQLAlchemy 2.0 async sessions.
asyncpg's prepared-statement cache is disabled for pgbouncer/Supabase-pooler compatibility.
"""

from __future__ import annotations

import contextlib
from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings


def _normalize_async_url(url: str) -> str:
    """Ensure the URL uses the asyncpg driver."""
    if url.startswith("postgresql+asyncpg://"):
        return url
    if url.startswith("postgresql://"):
        return "postgresql+asyncpg://" + url[len("postgresql://") :]
    if url.startswith("postgres://"):
        return "postgresql+asyncpg://" + url[len("postgres://") :]
    return url


engine = create_async_engine(
    _normalize_async_url(settings.database_url),
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    # Supabase's transaction pooler (pgbouncer) does not support prepared statements.
    connect_args={"statement_cache_size": 0},
)

SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: yields a session and ensures it is closed."""
    async with SessionLocal() as session:
        yield session


@contextlib.asynccontextmanager
async def worker_session() -> AsyncIterator[AsyncSession]:
    """Loop-safe session for Celery tasks.

    Each task runs in a fresh event loop (asyncio.run), so a pooled engine would hand back
    connections bound to a dead loop. We use a throwaway NullPool engine created and disposed
    entirely within the current loop.
    """
    eng = create_async_engine(
        _normalize_async_url(settings.database_url),
        poolclass=NullPool,
        connect_args={"statement_cache_size": 0},
    )
    maker = async_sessionmaker(eng, class_=AsyncSession, expire_on_commit=False)
    try:
        async with maker() as session:
            yield session
    finally:
        await eng.dispose()
