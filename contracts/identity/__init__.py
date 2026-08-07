"""Canonical public contracts for the identity domain.

These minimal, framework-free schemas are the only interface exposed to other
services. They deliberately avoid importing the domain package to prevent
dependency leakage outside the identity-service boundary.
"""

from contracts.identity.organization_reference import OrganizationReference
from contracts.identity.permission_reference import PermissionReference
from contracts.identity.role_reference import RoleReference
from contracts.identity.session_reference import SessionReference
from contracts.identity.user_reference import UserReference

__all__ = [
    "OrganizationReference",
    "PermissionReference",
    "RoleReference",
    "SessionReference",
    "UserReference",
]
