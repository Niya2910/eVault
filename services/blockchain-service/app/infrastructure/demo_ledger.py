"""In-memory append-only (demo) ledger adapter.

The DemoLedgerAdapter is the reference BlockchainAdapter. It keeps an
append-only log of committed integrity records keyed by asset ID so records
can never be mutated or reordered once committed.
"""

from collections.abc import Iterator
from threading import Lock

from app.domain.ledger import (
    AccessKeyRecord,
    BlockchainAdapter,
    IntegrityRecord,
    deterministic_access_key_id,
    deterministic_transaction_id,
    utc_now,
)


class DemoLedgerAdapter(BlockchainAdapter):
    """Immutable in-memory ledger. No real Hyperledger Fabric is involved."""

    def __init__(self) -> None:
        self._ledger: dict[str, IntegrityRecord] = {}
        self._access_keys: dict[str, AccessKeyRecord] = {}
        self._lock = Lock()

    def __iter__(self) -> Iterator[IntegrityRecord]:
        with self._lock:
            return iter(list(self._ledger.values()))

    def register_integrity_record(
        self,
        *,
        asset_id: str,
        content_hash: str,
        owner_id: str,
        asset_version: int,
    ) -> IntegrityRecord:
        record = IntegrityRecord(
            transaction_id=deterministic_transaction_id(asset_id, content_hash, asset_version),
            asset_id=asset_id,
            content_hash=content_hash,
            owner_id=owner_id,
            asset_version=asset_version,
            timestamp=utc_now(),
        )
        with self._lock:
            self._ledger[asset_id] = record
        return record

    def get_integrity_record(self, asset_id: str) -> IntegrityRecord | None:
        with self._lock:
            return self._ledger.get(asset_id)

    def verify_integrity(self, asset_id: str, content_hash: str) -> bool:
        record = self.get_integrity_record(asset_id)
        if record is None:
            return False
        return record.content_hash == content_hash

    def record_access_key(
        self,
        *,
        asset_id: str,
        key_digest: str,
        actor_user_id: str,
    ) -> AccessKeyRecord:
        record = AccessKeyRecord(
            transaction_id=deterministic_access_key_id(asset_id, key_digest),
            asset_id=asset_id,
            key_digest=key_digest,
            actor_user_id=actor_user_id,
            timestamp=utc_now(),
        )
        with self._lock:
            self._access_keys[asset_id] = record
        return record

    def get_access_key_record(self, asset_id: str) -> AccessKeyRecord | None:
        with self._lock:
            return self._access_keys.get(asset_id)

    def count(self) -> int:
        with self._lock:
            return len(self._ledger)


__all__ = ["DemoLedgerAdapter"]
