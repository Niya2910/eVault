"""Database connection and session management for JusticeChain OS.

Provides an async SQLAlchemy 2.0 engine (asyncpg driver) exposed through a
thread-safe bridge so that repository adapters keep synchronous ABC signatures
while the underlying storage remains fully asynchronous.

A single dedicated event loop runs on a daemon thread; ``run()`` schedules a
coroutine on that loop and blocks for its result. This is safe to call from
FastAPI's event loop thread without deadlocking and keeps transactions scoped
explicitly (each repository method opens and commits its own session).
"""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Coroutine
from typing import Any, TypeVar

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

T = TypeVar("T")


def normalize_database_url(url: str) -> str:
    """Return a URL that SQLAlchemy can hand to the asyncpg driver.

    Accepts ``postgres://`` / ``postgresql://`` (sync) URLs and upgrades them to
    ``postgresql+asyncpg://`` so an async engine can be created without forcing
    every service to duplicate the driver segment.
    """
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+asyncpg://", 1)
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    return url


class Database:
    """Async engine, session factory, and a sync-over-async execution bridge."""

    def __init__(self, url: str, *, echo: bool = False) -> None:
        self._url = normalize_database_url(url)
        self._engine: AsyncEngine = create_async_engine(self._url, echo=echo, pool_pre_ping=True)
        self._session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
            self._engine,
            expire_on_commit=False,
        )
        self._loop: asyncio.AbstractEventLoop | None = None
        self._start_bridge()

    def _start_bridge(self) -> None:
        loop = asyncio.new_event_loop()
        self._loop = loop

        def run_loop() -> None:
            asyncio.set_event_loop(loop)
            loop.run_forever()

        thread = threading.Thread(target=run_loop, name="justicechain-db-loop", daemon=True)
        thread.start()

    @property
    def url(self) -> str:
        return self._url

    @property
    def engine(self) -> AsyncEngine:
        return self._engine

    @property
    def session_factory(self) -> async_sessionmaker[AsyncSession]:
        return self._session_factory

    def run(self, coro: Coroutine[Any, Any, T]) -> T:
        """Execute ``coro`` on the dedicated loop thread and block for the result."""
        loop = self._loop
        if loop is None:
            raise RuntimeError("database bridge is not running")
        future = asyncio.run_coroutine_threadsafe(coro, loop)
        return future.result()

    async def aclose(self) -> None:
        await self._engine.dispose()


__all__ = ["Database", "normalize_database_url"]
