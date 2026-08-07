"""Tests for domain entities."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.domain.entities import (
    IdentityProfile,
    Organization,
    Permission,
    Role,
    Session,
    User,
)
from app.domain.enums import (
    OrganizationStatus,
    OrganizationType,
    PermissionType,
    RoleType,
    SessionStatus,
    UserStatus,
)
from app.domain.exceptions import IdentityException, InvalidUserStatusException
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


def uid() -> str:
    return str(uuid.uuid4())


def make_user(status: UserStatus = UserStatus.ACTIVE) -> User:
    return User(
        user_id=UserId(uid()),
        organization_id=OrganizationId(uid()),
        email=Email("user@example.com"),
        full_name=FullName("Test User"),
        phone=PhoneNumber("+919876543210"),
        status=status,
    )


def make_org() -> Organization:
    return Organization(
        organization_id=OrganizationId(uid()),
        name="Test Org",
        organization_type=OrganizationType.LAW_FIRM,
    )


def make_role() -> Role:
    return Role(
        role_id=RoleId(uid()),
        organization_id=OrganizationId(uid()),
        name="advocate",
        role_type=RoleType.ORGANIZATION,
    )


def make_permission() -> Permission:
    return Permission(
        permission_id=PermissionId(uid()),
        organization_id=OrganizationId(uid()),
        name="records:read",
        permission_type=PermissionType.READ,
    )


class TestUser:
    def test_reads_attributes(self) -> None:
        user = make_user()
        assert isinstance(user.user_id, UserId)
        assert isinstance(user.email, Email)
        assert user.status is UserStatus.ACTIVE
        assert user.role_ids == frozenset()

    def test_assign_and_revoke_role(self) -> None:
        user = make_user()
        role = make_role()
        role_id = role.role_id
        user.assign_role(role_id)
        assert role_id in user.role_ids
        user.revoke_role(role_id)
        assert role_id not in user.role_ids

    def test_assign_role_to_disabled_user_raises(self) -> None:
        user = make_user(status=UserStatus.DISABLED)
        with pytest.raises(InvalidUserStatusException):
            user.assign_role(make_role().role_id)

    def test_disable_transitions_status(self) -> None:
        user = make_user()
        user.disable()
        assert user.status is UserStatus.DISABLED

    def test_disable_twice_raises(self) -> None:
        user = make_user()
        user.disable()
        with pytest.raises(InvalidUserStatusException):
            user.disable()

    def test_update_profile(self) -> None:
        user = make_user()
        user.update_profile(FullName("New Name"), PhoneNumber("+911234567890"))
        assert user.full_name.value == "New Name"
        assert user.phone == PhoneNumber("+911234567890")

    def test_equality_by_identity(self) -> None:
        user_id = UserId(uid())
        assert User(user_id, OrganizationId(uid()), Email("a@b.com"), FullName("AB")) == User(
            user_id, OrganizationId(uid()), Email("c@d.com"), FullName("CD")
        )

    def test_hashable(self) -> None:
        user_id = UserId(uid())
        first = User(user_id, OrganizationId(uid()), Email("a@b.com"), FullName("AB"))
        second = User(user_id, OrganizationId(uid()), Email("c@d.com"), FullName("CD"))
        assert hash(first) == hash(second)


class TestOrganization:
    def test_rename(self) -> None:
        org = make_org()
        org.rename("Renamed Org")
        assert org.name == "Renamed Org"

    def test_status_transitions(self) -> None:
        org = make_org()
        org.deactivate()
        assert org.status is OrganizationStatus.INACTIVE
        org.activate()
        assert org.status is OrganizationStatus.ACTIVE


class TestRole:
    def test_grant_and_revoke_permission(self) -> None:
        role = make_role()
        permission_id = make_permission().permission_id
        role.grant_permission(permission_id)
        assert permission_id in role.permission_ids
        role.revoke_permission(permission_id)
        assert permission_id not in role.permission_ids

    def test_rename(self) -> None:
        role = make_role()
        role.rename("senior advocate")
        assert role.name == "senior advocate"


class TestPermission:
    def test_reads_attributes(self) -> None:
        perm = make_permission()
        assert isinstance(perm.permission_id, PermissionId)
        assert perm.permission_type is PermissionType.READ


class TestSession:
    def test_expire(self) -> None:
        session = Session(
            session_id=SessionId(uid()),
            user_id=UserId(uid()),
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        )
        session.expire()
        assert session.status is SessionStatus.EXPIRED

    def test_expire_twice_raises(self) -> None:
        session = Session(
            session_id=SessionId(uid()),
            user_id=UserId(uid()),
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        )
        session.expire()
        with pytest.raises(IdentityException):
            session.expire()

    def test_revoke(self) -> None:
        session = Session(
            session_id=SessionId(uid()),
            user_id=UserId(uid()),
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        )
        session.revoke()
        assert session.status is SessionStatus.REVOKED


class TestIdentityProfile:
    def test_reads_attributes(self) -> None:
        user = make_user()
        profile = IdentityProfile(
            user_id=user.user_id,
            organization_id=user.organization_id,
            email=user.email,
            full_name=user.full_name,
            phone=user.phone,
            status=user.status,
        )
        assert profile.email == user.email

    def test_change_email_and_phone(self) -> None:
        user = make_user()
        profile = IdentityProfile(
            user_id=user.user_id,
            organization_id=user.organization_id,
            email=user.email,
            full_name=user.full_name,
            phone=user.phone,
        )
        profile.change_email(Email("new@example.com"))
        profile.change_phone(PhoneNumber("+911234567890"))
        assert profile.email == Email("new@example.com")
        assert profile.phone == PhoneNumber("+911234567890")
