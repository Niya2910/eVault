"""Session repository port."""

from abc import ABC, abstractmethod

from app.domain.entities import Session
from app.domain.value_objects import SessionId


class SessionRepository(ABC):
    """Port for persisting and retrieving sessions."""

    @abstractmethod
    def get_by_id(self, session_id: SessionId) -> Session | None:
        """Retrieve a session by identifier, or None if absent."""

    @abstractmethod
    def save(self, session: Session) -> None:
        """Persist a session."""

    @abstractmethod
    def delete(self, session_id: SessionId) -> None:
        """Remove a session by identifier."""
