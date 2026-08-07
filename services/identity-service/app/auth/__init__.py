"""Authentication & simple RBAC slice for the Identity Service."""

from app.auth.config import AuthSettings, get_auth_settings
from app.auth.role import Role
from app.auth.routes import router as auth_router
from app.auth.token_service import TokenService
from app.auth.user_store import AuthUser, InMemoryUserStore

__all__ = [
    "AuthSettings",
    "AuthUser",
    "InMemoryUserStore",
    "Role",
    "TokenService",
    "auth_router",
    "get_auth_settings",
]
