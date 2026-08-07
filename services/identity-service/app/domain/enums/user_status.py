"""User status enumeration."""

from enum import Enum


class UserStatus(Enum):
    """Lifecycle status of a user."""

    ACTIVE = "active"
    DISABLED = "disabled"
