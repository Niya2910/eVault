"""In-memory implementation of the AuditRepository contract (newest first)."""

from threading import Lock

from app.domain.entities.asset_audit_event import AssetAuditEvent
from app.domain.repositories.audit_repository import AuditRepository


class InMemoryAuditRepository(AuditRepository):
    """Thread-safe append-only in-memory audit log."""

    def __init__(self) -> None:
        self._events: list[AssetAuditEvent] = []
        self._lock = Lock()

    def append(self, event: AssetAuditEvent) -> None:
        with self._lock:
            self._events.append(event)

    def list_for_asset(self, asset_id: str) -> list[AssetAuditEvent]:
        with self._lock:
            return [event for event in self._events if event.asset_id == asset_id][::-1]

    def list_all(self) -> list[AssetAuditEvent]:
        with self._lock:
            return self._events[::-1]


__all__ = ["InMemoryAuditRepository"]
