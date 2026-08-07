"""Role model for simple RBAC used by the auth slice."""

from enum import StrEnum


class Role(StrEnum):
    """Supported end-user roles for JusticeChain OS."""

    ADMIN = "ADMIN"
    JUDGE = "JUDGE"
    LAWYER = "LAWYER"
    CITIZEN = "CITIZEN"


__all__ = ["Role"]
