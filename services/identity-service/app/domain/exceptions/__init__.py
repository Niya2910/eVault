"""Exceptions for the identity-service domain layer."""


class IdentityException(Exception):
    """Base exception for all identity domain errors."""


class InvalidEmailException(IdentityException):
    """Raised when an email is not valid for a domain operation."""


class InvalidPhoneException(IdentityException):
    """Raised when a phone number is not valid for a domain operation."""


class DuplicateRoleException(IdentityException):
    """Raised when attempting to assign an already-assigned role."""


class PermissionDeniedException(IdentityException):
    """Raised when an operation is not permitted."""


class OrganizationMismatchException(IdentityException):
    """Raised when entities belong to different organizations."""


class InvalidUserStatusException(IdentityException):
    """Raised when a status transition is not allowed."""


__all__ = [
    "DuplicateRoleException",
    "IdentityException",
    "InvalidEmailException",
    "InvalidPhoneException",
    "InvalidUserStatusException",
    "OrganizationMismatchException",
    "PermissionDeniedException",
]
