"""OrganizationSummary DTO."""

from dataclasses import dataclass

from app.domain.enums import OrganizationStatus, OrganizationType
from app.domain.value_objects import OrganizationId


@dataclass(frozen=True, slots=True)
class OrganizationSummary:
    """Summary of an organization."""

    organization_id: OrganizationId
    name: str
    organization_type: OrganizationType
    status: OrganizationStatus
