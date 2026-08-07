"""Events concerning the User aggregate."""

from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.domain.events.domain_event import DomainEvent
from app.domain.value_objects import OrganizationId, UserId


@dataclass(frozen=True)
class UserCreated(DomainEvent):
    """A user has been created."""

    user_id: UserId
    organization_id: OrganizationId
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True)
class UserUpdated(DomainEvent):
    """A user's profile has been updated."""

    user_id: UserId
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True)
class UserDisabled(DomainEvent):
    """A user has been disabled."""

    user_id: UserId
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))
