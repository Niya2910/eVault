"""Blockchain integrity record abstraction for the Vault service."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class LedgerStatus(StrEnum):
    COMMITTED = "COMMITTED"


@dataclass(frozen=True)
class IntegrityRecord:
    """The ledger's commit for a single asset version."""

    transaction_id: str
    asset_id: str
    content_hash: str
    owner_id: str
    asset_version: int
    timestamp: datetime
    status: LedgerStatus = LedgerStatus.COMMITTED

    def to_dict(self) -> dict[str, str | int]:
        return {
            "transaction_id": self.transaction_id,
            "asset_id": self.asset_id,
            "content_hash": self.content_hash,
            "owner_id": self.owner_id,
            "asset_version": self.asset_version,
            "timestamp": self.timestamp.isoformat(),
            "status": self.status.value,
        }


@dataclass(frozen=True)
class AccessKeyAnchor:
    """The ledger's commit for a blinded judge-issued access key."""

    transaction_id: str
    asset_id: str
    key_digest: str
    actor_user_id: str
    timestamp: datetime
    status: LedgerStatus = LedgerStatus.COMMITTED

    def to_dict(self) -> dict[str, str]:
        return {
            "transaction_id": self.transaction_id,
            "asset_id": self.asset_id,
            "key_digest": self.key_digest,
            "actor_user_id": self.actor_user_id,
            "timestamp": self.timestamp.isoformat(),
            "status": self.status.value,
        }


class BlockchainAdapter(ABC):
    """Contract for registering and reading integrity records.

    The primary implementation is an HTTP client to the Blockchain Service's
    demo ledger; an in-memory client is provided as a dev/test fallback.
    """

    @abstractmethod
    def register_integrity_record(
        self,
        *,
        asset_id: str,
        content_hash: str,
        owner_id: str,
        asset_version: int,
    ) -> IntegrityRecord: ...

    @abstractmethod
    def get_integrity_record(self, asset_id: str) -> IntegrityRecord | None: ...

    @abstractmethod
    def register_access_key(
        self,
        *,
        asset_id: str,
        key_digest: str,
        actor_user_id: str,
    ) -> AccessKeyAnchor: ...


__all__ = [
    "AccessKeyAnchor",
    "BlockchainAdapter",
    "IntegrityRecord",
    "LedgerStatus",
]
