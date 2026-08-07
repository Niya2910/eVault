"""SessionSummary DTO."""

from dataclasses import dataclass
from datetime import datetime

from app.domain.enums import SessionStatus
from app.domain.value_objects import SessionId, UserId


@dataclass(frozen=True, slots=True)
class SessionSummary:
    """Summary of a session."""

    session_id: SessionId
    user_id: UserId
    status: SessionStatus
    expires_at: datetime
