"""Identity domain layer.

Pure Domain-Driven Design foundation for the identity-service. This package MUST
NOT import any framework, infrastructure, or persistence library.

Public surface:
- Aggregates: User, Organization
- Entities: Role, Permission, Session, IdentityProfile
- Domain service: IdentityDomainService
"""

from app.domain.config import IdentityConfig
from app.domain.entities import (
    IdentityProfile,
    Organization,
    Permission,
    Role,
    Session,
    User,
)
from app.domain.events import (
    OrganizationCreated,
    OrganizationUpdated,
    PermissionGranted,
    PermissionRevoked,
    RoleAssigned,
    RoleRevoked,
    SessionCreated,
    SessionExpired,
    UserCreated,
    UserDisabled,
    UserUpdated,
)
from app.domain.exceptions import (
    DuplicateRoleException,
    IdentityException,
    InvalidEmailException,
    InvalidPhoneException,
    InvalidUserStatusException,
    OrganizationMismatchException,
    PermissionDeniedException,
)
from app.domain.services import IdentityDomainService
from app.domain.value_objects import (
    Email,
    FullName,
    OrganizationId,
    PermissionId,
    PhoneNumber,
    RoleId,
    SessionId,
    UserId,
)

__all__ = [
    "DuplicateRoleException",
    "Email",
    "FullName",
    "IdentityConfig",
    "IdentityDomainService",
    "IdentityException",
    "IdentityProfile",
    "InvalidEmailException",
    "InvalidPhoneException",
    "InvalidUserStatusException",
    "Organization",
    "OrganizationCreated",
    "OrganizationId",
    "OrganizationMismatchException",
    "OrganizationUpdated",
    "Permission",
    "PermissionDeniedException",
    "PermissionGranted",
    "PermissionId",
    "PermissionRevoked",
    "PhoneNumber",
    "Role",
    "RoleAssigned",
    "RoleId",
    "RoleRevoked",
    "Session",
    "SessionCreated",
    "SessionExpired",
    "SessionId",
    "User",
    "UserCreated",
    "UserDisabled",
    "UserId",
    "UserUpdated",
]
