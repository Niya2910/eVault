"""Role type enumeration."""

from enum import Enum


class RoleType(Enum):
    """Classification of roles."""

    SYSTEM = "system"
    ORGANIZATION = "organization"
    CUSTOM = "custom"
