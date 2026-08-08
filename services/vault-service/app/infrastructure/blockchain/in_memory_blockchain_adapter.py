"""In-memory BlockchainAdapter used for development and tests.

Mirrors the Blockchain Service's demo ledger semantics: immutable records keyed
by asset ID. Uses app domain order no network calls.
"""

from datetime import UTC, datetime
from hashlib import sha256
from threading import Lock

from app.domain.blockchain import BlockchainAdapter, IntegrityRecord, LedgerStatus


class InMemoryBlockchainAdapter(BlockchainAdapter):
    """Deterministic in-memory ledger for dev/test without the HTTP service."""

    def __init__(self) -> None:
        self._ledger: dict[str, IntegrityRecord] = {}
        self._lock = Lock()

    def register_integrity_record(
        self,
        *,
        asset_id: str,
        content_hash: str,
        owner_id: str,
        asset_version: int,
    ) -> IntegrityRecord:
        digest = sha256(f"{asset_id}:{content_hash}:{asset_version}".encode()).hexdigest()
        record = IntegrityRecord(
            transaction_id=f"txn-{digest[:32]}",
            asset_id=asset_id,
            content_hash=content_hash,
            owner_id=owner_id,
            asset_version=asset_version,
            timestamp=datetime.now(UTC),
            status=LedgerStatus.COMMITTED,
        )
        with self._lock:
            self._ledger[asset_id] = record
        return record

    def get_integrity_record(self, asset_id: str) -> IntegrityRecord | None:
        with self._lock:
            return self._ledger.get(asset_id)


__all__ = ["InMemoryBlockchainAdapter"]
