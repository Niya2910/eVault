"""Tests for domain events, exceptions, DTOs, and configuration."""

import uuid
from datetime import UTC, datetime, timedelta

from app.domain.config import IdentityConfig
from app.domain.dto import (
    OrganizationSummary,
    PermissionSummary,
    RoleSummary,
    SessionSummary,
    UserSummary,
)
from app.domain.enums import (
    OrganizationStatus,
    OrganizationType,
    PermissionType,
    RoleType,
    SessionStatus,
    UserStatus,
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
from app.domain.value_objects import (
    Email,
    FullName,
    OrganizationId,
    PermissionId,
    RoleId,
    SessionId,
    UserId,
)


def uid() -> str:
    return str(uuid.uuid4())


class TestEvents:
    def test_user_events_carry_ids(self) -> None:
        user_id = UserId(uid())
        org_id = OrganizationId(uid())
        created = UserCreated(user_id=user_id, organization_id=org_id)
        updated = UserUpdated(user_id=user_id)
        disabled = UserDisabled(user_id=user_id)
        assert created.user_id == user_id
        assert created.organization_id == org_id
        assert updated.user_id == user_id
        assert disabled.user_id == user_id

    def test_role_events(self) -> None:
        user_id = UserId(uid())
        role_id = RoleId(uid())
        assert RoleAssigned(user_id=user_id, role_id=role_id).user_id == user_id
        assert RoleRevoked(user_id=user_id, role_id=role_id).role_id == role_id

    def test_permission_events(self) -> None:
        role_id = RoleId(uid())
        permission_id = PermissionId(uid())
        assert PermissionGranted(role_id=role_id, permission_id=permission_id).role_id == role_id
        revoked = PermissionRevoked(role_id=role_id, permission_id=permission_id)
        assert revoked.permission_id == permission_id

    def test_organization_events(self) -> None:
        org_id = OrganizationId(uid())
        assert OrganizationCreated(organization_id=org_id).organization_id == org_id
        assert OrganizationUpdated(organization_id=org_id).organization_id == org_id

    def test_session_events(self) -> None:
        session_id = SessionId(uid())
        user_id = UserId(uid())
        assert SessionCreated(session_id=session_id, user_id=user_id).session_id == session_id
        assert SessionExpired(session_id=session_id, user_id=user_id).user_id == user_id


class TestExceptions:
    def test_exception_hierarchy(self) -> None:
        assert issubclass(InvalidEmailException, IdentityException)
        assert issubclass(InvalidPhoneException, IdentityException)
        assert issubclass(DuplicateRoleException, IdentityException)
        assert issubclass(PermissionDeniedException, IdentityException)
        assert issubclass(OrganizationMismatchException, IdentityException)
        assert issubclass(InvalidUserStatusException, IdentityException)


class TestDTOs:
    def test_user_summary(self) -> None:
        user_id = UserId(uid())
        org_id = OrganizationId(uid())
        summary = UserSummary(
            user_id=user_id,
            organization_id=org_id,
            email=Email("a@b.com"),
            full_name=FullName("A B"),
            status=UserStatus.ACTIVE,
        )
        assert summary.user_id == user_id
        assert summary.status is UserStatus.ACTIVE

    def test_organization_summary(self) -> None:
        org_id = OrganizationId(uid())
        summary = OrganizationSummary(
            organization_id=org_id,
            name="Org",
            organization_type=OrganizationType.LAW_FIRM,
            status=OrganizationStatus.ACTIVE,
        )
        assert summary.name == "Org"

    def test_role_summary(self) -> None:
        summary = RoleSummary(
            role_id=RoleId(uid()),
            organization_id=OrganizationId(uid()),
            name="advocate",
            role_type=RoleType.ORGANIZATION,
            permission_ids=frozenset(),
        )
        assert summary.role_type is RoleType.ORGANIZATION

    def test_permission_summary(self) -> None:
        summary = PermissionSummary(
            permission_id=PermissionId(uid()),
            organization_id=OrganizationId(uid()),
            name="records:read",
            permission_type=PermissionType.READ,
        )
        assert summary.permission_type is PermissionType.READ

    def test_session_summary(self) -> None:
        summary = SessionSummary(
            session_id=SessionId(uid()),
            user_id=UserId(uid()),
            status=SessionStatus.ACTIVE,
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        )
        assert summary.status is SessionStatus.ACTIVE


class TestIdentityConfig:
    def test_defaults(self) -> None:
        config = IdentityConfig()
        assert config.session_ttl == timedelta(hours=24)
        assert config.max_role_assignments_per_user == 100
