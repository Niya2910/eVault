"""Audit services for the Vault service."""

from app.domain.entities.asset_audit_event import (
    AssetAuditEvent,
    AuditEventType,
)
from app.domain.repositories.audit_repository import AuditRepository


class AuditService:
    """Facade over the audit repository for recording asset events."""

    def __init__(self, repository: AuditRepository) -> None:
        self._repository = repository

    def record(
        self,
        *,
        event_type: AuditEventType,
        actor_user_id: str,
        asset_id: str,
        metadata: dict[str, object] | None = None,
    ) -> AssetAuditEvent:
        event = AssetAuditEvent(
            event_type=event_type,
            actor_user_id=actor_user_id,
            asset_id=asset_id,
            metadata=metadata or {},
        )
        self._repository.append(event)
        return event

    def history(self, asset_id: str) -> list[dict[str, object]]:
        return [event.to_dict() for event in self._repository.list_for_asset(asset_id)]


__all__ = ["AuditService"]
