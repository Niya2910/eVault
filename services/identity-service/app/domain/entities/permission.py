"""Permission entity."""

from app.domain.enums import PermissionType
from app.domain.value_objects import OrganizationId, PermissionId


class Permission:
    """Entity representing a granular capability."""

    def __init__(
        self,
        permission_id: PermissionId,
        organization_id: OrganizationId,
        name: str,
        permission_type: PermissionType,
    ) -> None:
        self._permission_id = permission_id
        self._organization_id = organization_id
        self._name = name
        self._permission_type = permission_type

    @property
    def permission_id(self) -> PermissionId:
        return self._permission_id

    @property
    def organization_id(self) -> OrganizationId:
        return self._organization_id

    @property
    def name(self) -> str:
        return self._name

    @property
    def permission_type(self) -> PermissionType:
        return self._permission_type

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Permission):
            return NotImplemented
        return self._permission_id == other._permission_id

    def __hash__(self) -> int:
        return hash(self._permission_id)
