"""Gateway configuration loaded from environment (no hardcoded URLs)."""

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class GatewaySettings(BaseSettings):
    """Gateway settings. Downstream URLs come from the environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    identity_service_url: str = Field(default="", alias="IDENTITY_SERVICE_URL")
    vault_service_url: str = Field(default="", alias="VAULT_SERVICE_URL")
    ai_service_url: str = Field(default="", alias="AI_SERVICE_URL")
    request_timeout_seconds: float = Field(default=2.0, alias="REQUEST_TIMEOUT_SECONDS")
    upload_timeout_seconds: float = Field(default=60.0, alias="UPLOAD_TIMEOUT_SECONDS")
    ai_timeout_seconds: float = Field(default=180.0, alias="AI_TIMEOUT_SECONDS")
    jwt_secret: str = Field(
        default="justicechain-dev-jwt-secret-change-me",
        alias="JWT_SECRET",
    )
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    @model_validator(mode="after")
    def require_downstream_urls(self) -> "GatewaySettings":
        if not self.identity_service_url or not self.vault_service_url:
            raise ValueError("IDENTITY_SERVICE_URL and VAULT_SERVICE_URL are required")
        return self


def get_gateway_settings() -> GatewaySettings:
    return GatewaySettings()
