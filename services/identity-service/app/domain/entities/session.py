"""Session entity."""

from datetime import datetime

from app.domain.enums import SessionStatus
from app.domain.exceptions import IdentityException
from app.domain.value_objects import SessionId, UserId


class Session:
    """Entity representing an authentication session."""

    def __init__(
        self,
        session_id: SessionId,
        user_id: UserId,
        expires_at: datetime,
        status: SessionStatus = SessionStatus.ACTIVE,
    ) -> None:
        self._session_id = session_id
        self._user_id = user_id
        self._expires_at = expires_at
        self._status = status

    @property
    def session_id(self) -> SessionId:
        return self._session_id

    @property
    def user_id(self) -> UserId:
        return self._user_id

    @property
    def expires_at(self) -> datetime:
        return self._expires_at

    @property
    def status(self) -> SessionStatus:
        return self._status

    def expire(self) -> None:
        """Mark the session as expired."""
        if self._status is not SessionStatus.ACTIVE:
            raise IdentityException(f"session {self._session_id.value} is not active")
        self._status = SessionStatus.EXPIRED

    def revoke(self) -> None:
        """Revoke the session."""
        if self._status is not SessionStatus.ACTIVE:
            raise IdentityException(f"session {self._session_id.value} is not active")
        self._status = SessionStatus.REVOKED

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Session):
            return NotImplemented
        return self._session_id == other._session_id

    def __hash__(self) -> int:
        return hash(self._session_id)
