"""Database wiring for the Identity service.

Provides a shared :class:`Database` when the ``postgres`` persistence backend is
selected. A missing ``DATABASE_URL`` under that backend raises immediately so
the container fails fast instead of falling back to in-memory storage.
"""

from __future__ import annotations

from functools import lru_cache

from shared.database import Database

from app.auth.config import get_auth_settings


@lru_cache(maxsize=1)
def _database() -> Database | None:
    settings = get_auth_settings()
    if settings.persistence_backend != "postgres":
        return None
    if not settings.database_url:
        raise RuntimeError("persistence_backend='postgres' requires DATABASE_URL to be set")
    return Database(settings.database_url)


def get_database() -> Database | None:
    return _database()


__all__ = ["get_database"]
