"""Events concerning role assignment."""

from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.domain.events.domain_event import DomainEvent
from app.domain.value_objects import RoleId, UserId


@dataclass(frozen=True)
class RoleAssigned(DomainEvent):
    """A role has been assigned to a user."""

    user_id: UserId
    role_id: RoleId
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True)
class RoleRevoked(DomainEvent):
    """A role has been revoked from a user."""

    user_id: UserId
    role_id: RoleId
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))
