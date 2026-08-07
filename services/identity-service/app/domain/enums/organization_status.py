"""Organization status enumeration."""

from enum import Enum


class OrganizationStatus(Enum):
    """Lifecycle status of an organization."""

    ACTIVE = "active"
    INACTIVE = "inactive"
