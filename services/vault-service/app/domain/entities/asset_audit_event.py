"""Audit event domain entity for the Vault service."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from uuid import uuid4


class AuditEventType(StrEnum):
    ASSET_UPLOADED = "ASSET_UPLOADED"
    INTEGRITY_REGISTERED = "INTEGRITY_REGISTERED"
    INTEGRITY_VERIFIED = "INTEGRITY_VERIFIED"
    INTEGRITY_FAILED = "INTEGRITY_FAILED"
    ACCESS_KEY_GENERATED = "ACCESS_KEY_GENERATED"
    ACCESS_KEY_UNLOCKED = "ACCESS_KEY_UNLOCKED"
    ACCESS_KEY_REVOKED = "ACCESS_KEY_REVOKED"


@dataclass
class AssetAuditEvent:
    """An immutable, append-only audit record for an asset."""

    event_id: str = field(default_factory=lambda: str(uuid4()))
    event_type: AuditEventType = AuditEventType.ASSET_UPLOADED
    actor_user_id: str = "unknown"
    asset_id: str = ""
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))
    metadata: dict[str, object] = field(default_factory=dict)

    def to_dict(self) -> dict[str, object]:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type.value,
            "actor_user_id": self.actor_user_id,
            "asset_id": self.asset_id,
            "timestamp": self.timestamp.isoformat(),
            "metadata": self.metadata,
        }


__all__ = ["AssetAuditEvent", "AuditEventType"]
