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


def get_blockchain_settings() -> BlockchainSettings:
    return BlockchainSettings()


__all__ = ["BlockchainSettings", "get_blockchain_settings"]
