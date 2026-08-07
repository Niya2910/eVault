"""Permission type enumeration."""

from enum import Enum


class PermissionType(Enum):
    """Classification of permissions."""

    READ = "read"
    WRITE = "write"
    UPDATE = "update"
    DELETE = "delete"
    ADMIN = "admin"
