"""Role entity."""

from app.domain.enums import RoleType
from app.domain.value_objects import OrganizationId, PermissionId, RoleId


class Role:
    """Entity representing a role within an organization."""

    def __init__(
        self,
        role_id: RoleId,
        organization_id: OrganizationId,
        name: str,
        role_type: RoleType,
    ) -> None:
        self._role_id = role_id
        self._organization_id = organization_id
        self._name = name
        self._role_type = role_type
        self._permissions: dict[PermissionId, None] = {}

    @property
    def role_id(self) -> RoleId:
        return self._role_id

    @property
    def organization_id(self) -> OrganizationId:
        return self._organization_id

    @property
    def name(self) -> str:
        return self._name

    @property
    def role_type(self) -> RoleType:
        return self._role_type

    @property
    def permission_ids(self) -> frozenset[PermissionId]:
        return frozenset(self._permissions)

    def grant_permission(self, permission_id: PermissionId) -> None:
        """Grant a permission to this role."""
        self._permissions[permission_id] = None

    def revoke_permission(self, permission_id: PermissionId) -> None:
        """Revoke a permission from this role."""
        self._permissions.pop(permission_id, None)

    def rename(self, new_name: str) -> None:
        """Change the role's name."""
        self._name = new_name

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Role):
            return NotImplemented
        return self._role_id == other._role_id

    def __hash__(self) -> int:
        return hash(self._role_id)
