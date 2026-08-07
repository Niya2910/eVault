"""FastAPI dependency providers for the auth slice."""

from app.auth.token_service import TokenService
from app.auth.user_store import InMemoryUserStore


def get_token_service() -> TokenService:
    return TokenService()


def get_user_store() -> InMemoryUserStore:
    return InMemoryUserStore()


__all__ = ["get_token_service", "get_user_store"]
