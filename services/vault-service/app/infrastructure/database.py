"""Database wiring for the Vault service.

A single shared Database instance is used when the ``postgres`` persistence
backend is selected; production/Docker always sets DATABASE_URL so there is no
silent fallback to the in-memory repositories.
"""

from __future__ import annotations

from functools import lru_cache

from shared.database import Database

from app.config.settings import VaultSettings, get_vault_settings


@lru_cache(maxsize=1)
def _database() -> Database | None:
    settings: VaultSettings = get_vault_settings()
    if settings.persistence_backend != "postgres":
        return None
    if not settings.database_url:
        raise RuntimeError("persistence_backend=postgres requires DATABASE_URL to be set")
    return Database(settings.database_url)


def get_database() -> Database | None:
    return _database()


__all__ = ["get_database"]
