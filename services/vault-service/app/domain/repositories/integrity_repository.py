"""Integrity repository port for the Vault service.

Persists the durable snapshot of a ledger registration so that integrity state
survives restarts even though the blockchain service's demo ledger is in-memory
and (by mission constraint) must not be replaced.
"""

from abc import ABC, abstractmethod

from app.domain.blockchain import IntegrityRecord


class IntegrityRepository(ABC):
    """Durable store of ledger registrations mirrored by the Vault service."""

    @abstractmethod
    def save(self, record: IntegrityRecord) -> None: ...

    @abstractmethod
    def find_by_asset_id(self, asset_id: str) -> IntegrityRecord | None: ...


__all__ = ["IntegrityRepository"]
