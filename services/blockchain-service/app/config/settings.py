"""Configuration for the Blockchain Service."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class BlockchainSettings(BaseSettings):
    """Blockchain service settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    ledger_name: str = "demo-ledger-v1"
    ledger_backend: str = "memory"
    database_url: str = "postgresql://postgres:postgres@localhost:5432/justicechain"
    ledger_signature_key: str = "justicechain-dev-ledger-signature-key-change-me"


def get_blockchain_settings() -> BlockchainSettings:
    return BlockchainSettings()


__all__ = ["BlockchainSettings", "get_blockchain_settings"]
