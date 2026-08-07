"""Organization aggregate root entity."""

from app.domain.enums import OrganizationStatus, OrganizationType
from app.domain.value_objects import OrganizationId


class Organization:
    """Aggregate root representing an organization."""

    def __init__(
        self,
        organization_id: OrganizationId,
        name: str,
        organization_type: OrganizationType,
        status: OrganizationStatus = OrganizationStatus.ACTIVE,
    ) -> None:
        self._organization_id = organization_id
        self._name = name
        self._organization_type = organization_type
        self._status = status

    @property
    def organization_id(self) -> OrganizationId:
        return self._organization_id

    @property
    def name(self) -> str:
        return self._name

    @property
    def organization_type(self) -> OrganizationType:
        return self._organization_type

    @property
    def status(self) -> OrganizationStatus:
        return self._status

    def rename(self, new_name: str) -> None:
        """Change the organization's display name."""
        self._name = new_name

    def activate(self) -> None:
        """Activate the organization."""
        self._status = OrganizationStatus.ACTIVE

    def deactivate(self) -> None:
        """Deactivate the organization."""
        self._status = OrganizationStatus.INACTIVE

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Organization):
            return NotImplemented
        return self._organization_id == other._organization_id

    def __hash__(self) -> int:
        return hash(self._organization_id)
