"""User repository port."""

from abc import ABC, abstractmethod

from app.domain.entities import User
from app.domain.value_objects import UserId


class UserRepository(ABC):
    """Port for persisting and retrieving users."""

    @abstractmethod
    def get_by_id(self, user_id: UserId) -> User | None:
        """Retrieve a user by identifier, or None if absent."""

    @abstractmethod
    def save(self, user: User) -> None:
        """Persist a user."""

    @abstractmethod
    def delete(self, user_id: UserId) -> None:
        """Remove a user by identifier."""
