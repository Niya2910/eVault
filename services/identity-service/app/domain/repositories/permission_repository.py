"""Permission repository port."""

from abc import ABC, abstractmethod

from app.domain.entities import Permission
from app.domain.value_objects import PermissionId


class PermissionRepository(ABC):
    """Port for persisting and retrieving permissions."""

    @abstractmethod
    def get_by_id(self, permission_id: PermissionId) -> Permission | None:
        """Retrieve a permission by identifier, or None if absent."""

    @abstractmethod
    def save(self, permission: Permission) -> None:
        """Persist a permission."""

    @abstractmethod
    def delete(self, permission_id: PermissionId) -> None:
        """Remove a permission by identifier."""
