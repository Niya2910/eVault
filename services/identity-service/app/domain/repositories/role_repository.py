"""Role repository port."""

from abc import ABC, abstractmethod

from app.domain.entities import Role
from app.domain.value_objects import RoleId


class RoleRepository(ABC):
    """Port for persisting and retrieving roles."""

    @abstractmethod
    def get_by_id(self, role_id: RoleId) -> Role | None:
        """Retrieve a role by identifier, or None if absent."""

    @abstractmethod
    def save(self, role: Role) -> None:
        """Persist a role."""

    @abstractmethod
    def delete(self, role_id: RoleId) -> None:
        """Remove a role by identifier."""
