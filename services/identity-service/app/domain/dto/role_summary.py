"""RoleSummary DTO."""

from dataclasses import dataclass

from app.domain.enums import RoleType
from app.domain.value_objects import OrganizationId, PermissionId, RoleId


@dataclass(frozen=True, slots=True)
class RoleSummary:
    """Summary of a role."""

    role_id: RoleId
    organization_id: OrganizationId
    name: str
    role_type: RoleType
    permission_ids: frozenset[PermissionId]
