"""BlockchainAdapter wrapper that mirrors registrations into durable storage.

The underlying adapter (HTTP to the blockchain service or the in-memory demo)
remains untouched per Mission-005 constraints. This decorator adds a
write-through mirror so that integrity records survive service restarts.
"""

from __future__ import annotations

from app.domain.blockchain import AccessKeyAnchor, BlockchainAdapter, IntegrityRecord
from app.domain.repositories.integrity_repository import IntegrityRepository


class PersistentIntegrityAdapter(BlockchainAdapter):
    """Write-through integrity mirror over an underlying BlockchainAdapter."""

    def __init__(self, inner: BlockchainAdapter, integrity: IntegrityRepository) -> None:
        self._inner = inner
        self._integrity = integrity

    def register_integrity_record(
        self,
        *,
        asset_id: str,
        content_hash: str,
        owner_id: str,
        asset_version: int,
    ) -> IntegrityRecord:
        record = self._inner.register_integrity_record(
            asset_id=asset_id,
            content_hash=content_hash,
            owner_id=owner_id,
            asset_version=asset_version,
        )
        self._integrity.save(record)
        return record

    def get_integrity_record(self, asset_id: str) -> IntegrityRecord | None:
        durable = self._integrity.find_by_asset_id(asset_id)
        if durable is not None:
            return durable
        record = self._inner.get_integrity_record(asset_id)
        if record is not None:
            self._integrity.save(record)
        return record

    def register_access_key(
        self,
        *,
        asset_id: str,
        key_digest: str,
        actor_user_id: str,
    ) -> AccessKeyAnchor:
        # Access keys are already durable in the vault's own ``access_keys``
        # table; the ledger anchor is recorded through the inner adapter only.
        return self._inner.register_access_key(
            asset_id=asset_id,
            key_digest=key_digest,
            actor_user_id=actor_user_id,
        )


__all__ = ["PersistentIntegrityAdapter"]
