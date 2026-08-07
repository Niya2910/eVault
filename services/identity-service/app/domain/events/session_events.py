"""Events concerning sessions."""

from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.domain.events.domain_event import DomainEvent
from app.domain.value_objects import SessionId, UserId


@dataclass(frozen=True)
class SessionCreated(DomainEvent):
    """A session has been created for a user."""

    session_id: SessionId
    user_id: UserId
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True)
class SessionExpired(DomainEvent):
    """A session has expired."""

    session_id: SessionId
    user_id: UserId
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))
