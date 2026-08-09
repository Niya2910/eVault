"""FastAPI dependency providers for the auth slice.

Selects the durable ``PostgresUserRepository`` when the ``postgres``
persistence backend is configured (Docker), otherwise the in-memory store used
by the local test suite.
"""

from typing import Protocol

from app.auth.config import get_auth_settings
from app.auth.token_service import TokenService
from app.auth.user_store import AuthUser, InMemoryUserStore
from app.infrastructure.database import get_database
from app.infrastructure.postgres_user_repository import PostgresUserRepository


class UserStore(Protocol):
    """Minimal interface shared by both user repositories."""

    def find_by_email(self, email: str) -> AuthUser | None: ...

    def find_by_user_id(self, user_id: str) -> AuthUser | None: ...

    def verify_password(self, plaintext: str, password_hash: str) -> bool: ...

    def authenticate(self, email: str, password: str) -> AuthUser | None: ...


def get_token_service() -> TokenService:
    return TokenService()


def get_user_store() -> InMemoryUserStore | PostgresUserRepository:
    settings = get_auth_settings()
    if settings.persistence_backend == "postgres":
        database = get_database()
        if database is None:
            raise RuntimeError("postgres persistence backend requires DATABASE_URL")
        store = PostgresUserRepository(database)
        store.seed_default_users()
        return store
    return InMemoryUserStore()


def seed_configured_users() -> None:
    """Idempotent startup seed for the Postgres backend (no-op in memory mode)."""
    settings = get_auth_settings()
    if settings.persistence_backend != "postgres":
        return
    database = get_database()
    if database is None:
        raise RuntimeError("postgres persistence backend requires DATABASE_URL")
    PostgresUserRepository(database).seed_default_users()


__all__ = ["UserStore", "get_token_service", "get_user_store", "seed_configured_users"]
