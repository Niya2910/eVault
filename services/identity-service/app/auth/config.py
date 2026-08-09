"""Authentication configuration for the Identity Service."""

from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_JWT_SECRET = "justicechain-dev-jwt-secret-change-me"


class AuthSettings(BaseSettings):
    """JWT and auth-related settings sourced from the environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    jwt_secret: str = DEV_JWT_SECRET
    access_token_ttl_hours: int = 8
    auth_cookie_name: str = "justicechain_session"

    persistence_backend: str = "memory"
    database_url: str = ""


def get_auth_settings() -> AuthSettings:
    return AuthSettings()
