"""Tests for the identity domain service."""

import uuid

import pytest

from app.domain.entities import Organization, Permission, Role, User
from app.domain.enums import OrganizationType, PermissionType, RoleType, UserStatus
from app.domain.events import (
    PermissionGranted,
    PermissionRevoked,
    RoleAssigned,
    RoleRevoked,
)
from app.domain.exceptions import (
    DuplicateRoleException,
    IdentityException,
    OrganizationMismatchException,
)
from app.domain.services import IdentityDomainService
from app.domain.value_objects import (
    Email,
    FullName,
    OrganizationId,
    PermissionId,
    RoleId,
    UserId,
)


def uid() -> str:

    return str(uuid.uuid4())


def make_user(org_id: OrganizationId) -> User:
    return User(
        user_id=UserId(uid()),
        organization_id=org_id,
        email=Email("user@example.com"),
        full_name=FullName("Test User"),
    )


def make_role(org_id: OrganizationId) -> Role:
    return Role(
        role_id=RoleId(uid()),
        organization_id=org_id,
        name="advocate",
        role_type=RoleType.ORGANIZATION,
    )


def make_permission(org_id: OrganizationId) -> Permission:
    return Permission(
        permission_id=PermissionId(uid()),
        organization_id=org_id,
        name="records:read",
        permission_type=PermissionType.READ,
    )


class TestIdentityDomainService:
    def setup_method(self) -> None:
        self.service = IdentityDomainService()
        self.org_id = OrganizationId(uid())

    def test_assign_role_emits_event(self) -> None:
        user = make_user(self.org_id)
        role = make_role(self.org_id)
        event = self.service.assign_role(user, role)
        assert isinstance(event, RoleAssigned)
        assert event.user_id == user.user_id
        assert event.role_id == role.role_id
        assert role.role_id in user.role_ids

    def test_assign_role_duplicate_raises(self) -> None:
        user = make_user(self.org_id)
        role = make_role(self.org_id)
        self.service.assign_role(user, role)
        with pytest.raises(DuplicateRoleException):
            self.service.assign_role(user, role)

    def test_assign_role_cross_organization_raises(self) -> None:
        user = make_user(self.org_id)
        role = make_role(OrganizationId(uid()))
        with pytest.raises(OrganizationMismatchException):
            self.service.assign_role(user, role)

    def test_revoke_role_emits_event(self) -> None:
        user = make_user(self.org_id)
        role = make_role(self.org_id)
        self.service.assign_role(user, role)
        event = self.service.revoke_role(user, role)
        assert isinstance(event, RoleRevoked)
        assert role.role_id not in user.role_ids

    def test_revoke_unassigned_role_raises(self) -> None:
        user = make_user(self.org_id)
        role = make_role(self.org_id)
        with pytest.raises(IdentityException):
            self.service.revoke_role(user, role)

    def test_grant_permission_emits_event(self) -> None:
        role = make_role(self.org_id)
        permission = make_permission(self.org_id)
        event = self.service.grant_permission(role, permission)
        assert isinstance(event, PermissionGranted)
        assert permission.permission_id in role.permission_ids

    def test_grant_permission_cross_organization_raises(self) -> None:
        role = make_role(self.org_id)
        permission = make_permission(OrganizationId(uid()))
        with pytest.raises(OrganizationMismatchException):
            self.service.grant_permission(role, permission)

    def test_revoke_permission_emits_event(self) -> None:
        role = make_role(self.org_id)
        permission = make_permission(self.org_id)
        self.service.grant_permission(role, permission)
        event = self.service.revoke_permission(role, permission)
        assert isinstance(event, PermissionRevoked)
        assert permission.permission_id not in role.permission_ids

    def test_revoke_ungranted_permission_raises(self) -> None:
        role = make_role(self.org_id)
        permission = make_permission(self.org_id)
        with pytest.raises(IdentityException):
            self.service.revoke_permission(role, permission)

    def test_belongs_to_organization(self) -> None:
        user = make_user(self.org_id)
        org = Organization(
            organization_id=self.org_id,
            name="Org",
            organization_type=OrganizationType.LAW_FIRM,
        )
        assert self.service.belongs_to_organization(user, org) is True

    def test_belongs_to_other_organization_false(self) -> None:
        user = make_user(self.org_id)
        other = Organization(
            organization_id=OrganizationId(uid()),
            name="Other",
            organization_type=OrganizationType.LAW_FIRM,
        )
        assert self.service.belongs_to_organization(user, other) is False

    def test_assign_role_disabled_user_raises(self) -> None:
        user = User(
            user_id=UserId(uid()),
            organization_id=self.org_id,
            email=Email("u@example.com"),
            full_name=FullName("UX"),
            status=UserStatus.DISABLED,
        )
        role = make_role(self.org_id)
        with pytest.raises(IdentityException):
            self.service.assign_role(user, role)
