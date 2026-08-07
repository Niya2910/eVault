"""Session status enumeration."""

from enum import Enum


class SessionStatus(Enum):
    """Lifecycle status of a session."""

    ACTIVE = "active"
    EXPIRED = "expired"
    REVOKED = "revoked"
