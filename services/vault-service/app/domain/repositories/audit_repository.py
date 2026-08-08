"""Audit repository contracts for the Vault service."""

from abc import ABC, abstractmethod

from app.domain.entities.asset_audit_event import AssetAuditEvent


class AuditRepository(ABC):
    """Append-only contract for asset audit events."""

    @abstractmethod
    def append(self, event: AssetAuditEvent) -> None: ...

    @abstractmethod
    def list_for_asset(self, asset_id: str) -> list[AssetAuditEvent]: ...


__all__ = ["AuditRepository"]
