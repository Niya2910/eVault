"""Events concerning the Organization aggregate."""

from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.domain.events.domain_event import DomainEvent
from app.domain.value_objects import OrganizationId


@dataclass(frozen=True)
class OrganizationCreated(DomainEvent):
    """An organization has been created."""

    organization_id: OrganizationId
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True)
class OrganizationUpdated(DomainEvent):
    """An organization's details have been updated."""

    organization_id: OrganizationId
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))
