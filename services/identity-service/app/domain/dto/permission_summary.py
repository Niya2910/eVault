"""PermissionSummary DTO."""

from dataclasses import dataclass

from app.domain.enums import PermissionType
from app.domain.value_objects import OrganizationId, PermissionId


@dataclass(frozen=True, slots=True)
class PermissionSummary:
    """Summary of a permission."""

    permission_id: PermissionId
    organization_id: OrganizationId
    name: str
    permission_type: PermissionType
