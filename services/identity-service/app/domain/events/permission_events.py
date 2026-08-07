"""Events concerning permission grants."""

from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.domain.events.domain_event import DomainEvent
from app.domain.value_objects import PermissionId, RoleId


@dataclass(frozen=True)
class PermissionGranted(DomainEvent):
    """A permission has been granted to a role."""

    role_id: RoleId
    permission_id: PermissionId
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True)
class PermissionRevoked(DomainEvent):
    """A permission has been revoked from a role."""

    role_id: RoleId
    permission_id: PermissionId
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))
