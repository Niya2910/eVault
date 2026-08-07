"""SessionReference canonical contract."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SessionReference:
    """Public reference to a session for inter-service communication."""

    session_id: str
    user_id: str
    status: str
    expires_at: str
