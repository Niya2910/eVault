"""Vault service configuration loaded from environment (no hardcoded URLs)."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class VaultSettings(BaseSettings):
    """Vault service settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    persistence_backend: str = Field(default="memory", alias="PERSISTENCE_BACKEND")
    database_url: str = Field(default="", alias="DATABASE_URL")

    minio_endpoint: str = Field(default="localhost:9000", alias="MINIO_ENDPOINT")
    minio_access_key: str = Field(default="minioadmin", alias="MINIO_ACCESS_KEY")
    minio_secret_key: str = Field(default="minioadmin", alias="MINIO_SECRET_KEY")
    minio_bucket: str = Field(default="justicechain-assets", alias="MINIO_BUCKET")

    encryption_key: str = Field(
        default="justicechain-dev-encryption-key-change-me",
        alias="ENCRYPTION_KEY",
    )
    max_upload_bytes: int = Field(default=25 * 1024 * 1024, alias="MAX_UPLOAD_BYTES")

    blockchain_service_url: str = Field(default="", alias="BLOCKCHAIN_SERVICE_URL")
    blockchain_timeout_seconds: float = Field(default=5.0, alias="BLOCKCHAIN_TIMEOUT_SECONDS")
    ledger_name: str = Field(default="demo-ledger-v1", alias="LEDGER_NAME")

    jwt_secret: str = Field(
        default="justicechain-dev-jwt-secret-change-me",
        alias="JWT_SECRET",
    )


def get_vault_settings() -> VaultSettings:
    return VaultSettings()
