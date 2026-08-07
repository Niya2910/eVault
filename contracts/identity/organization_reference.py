"""OrganizationReference canonical contract."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class OrganizationReference:
    """Public reference to an organization for inter-service communication."""

    organization_id: str
    name: str
    organization_type: str
    status: str
