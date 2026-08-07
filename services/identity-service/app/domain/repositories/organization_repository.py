"""Organization repository port."""

from abc import ABC, abstractmethod

from app.domain.entities import Organization
from app.domain.value_objects import OrganizationId


class OrganizationRepository(ABC):
    """Port for persisting and retrieving organizations."""

    @abstractmethod
    def get_by_id(self, organization_id: OrganizationId) -> Organization | None:
        """Retrieve an organization by identifier, or None if absent."""

    @abstractmethod
    def save(self, organization: Organization) -> None:
        """Persist an organization."""

    @abstractmethod
    def delete(self, organization_id: OrganizationId) -> None:
        """Remove an organization by identifier."""
