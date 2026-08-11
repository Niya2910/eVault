"""Domain model and adapter contract for the Blockchain Service ledger."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from hashlib import sha256


class LedgerStatus(StrEnum):
    COMMITTED = "COMMITTED"


@dataclass(frozen=True)
class IntegrityRecord:
    """A committed integrity record anchored on the (demo) blockchain ledger."""

    transaction_id: str
    asset_id: str
    content_hash: str
    owner_id: str
    asset_version: int
    timestamp: datetime
    status: LedgerStatus = LedgerStatus.COMMITTED
    records: list["IntegrityRecord"] = field(default_factory=list, repr=False)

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
class AccessKeyRecord:
    """A committed, blinded access-key anchor on the (demo) blockchain ledger."""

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
    """Contract for anchoring content hashes on an immutable ledger.

    The reference implementation is an in-memory append-only demo ledger
    (no real Hyperledger Fabric); a future production adapter may swap in a
    real distributed ledger without changing service-level code.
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
    def verify_integrity(self, asset_id: str, content_hash: str) -> bool: ...

    @abstractmethod
    def record_access_key(
        self,
        *,
        asset_id: str,
        key_digest: str,
        actor_user_id: str,
    ) -> AccessKeyRecord: ...

    @abstractmethod
    def get_access_key_record(self, asset_id: str) -> AccessKeyRecord | None: ...


def deterministic_transaction_id(asset_id: str, content_hash: str, asset_version: int) -> str:
    """Derive a repeatable transaction ID from content, version, and asset."""
    digest = sha256(f"{asset_id}:{content_hash}:{asset_version}".encode()).hexdigest()
    return f"txn-{digest[:32]}"


def deterministic_access_key_id(asset_id: str, key_digest: str) -> str:
    """Derive a repeatable transaction ID for a blinded access key."""
    digest = sha256(f"access:{asset_id}:{key_digest}".encode()).hexdigest()
    return f"ak-{digest[:32]}"


def utc_now() -> datetime:
    return datetime.now(UTC)
