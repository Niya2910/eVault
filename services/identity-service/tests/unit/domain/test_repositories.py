"""Tests for domain repository ports."""

import uuid
from datetime import UTC, datetime, timedelta

from app.domain.entities import Organization, Permission, Role, Session, User
from app.domain.enums import OrganizationType, PermissionType, RoleType, UserStatus
from app.domain.repositories import (
    OrganizationRepository,
    PermissionRepository,
    RoleRepository,
    SessionRepository,
    UserRepository,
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


class InMemoryUserRepository(UserRepository):
    def __init__(self) -> None:
        self._store: dict[UserId, User] = {}

    def get_by_id(self, user_id: UserId) -> User | None:
        return self._store.get(user_id)

    def save(self, user: User) -> None:
        self._store[user.user_id] = user

    def delete(self, user_id: UserId) -> None:
        self._store.pop(user_id, None)


class TestInMemoryUserRepository:
    def setup_method(self) -> None:
        self.repo: UserRepository = InMemoryUserRepository()
        self.user = User(
            user_id=UserId(uid()),
            organization_id=OrganizationId(uid()),
            email=Email("u@example.com"),
            full_name=FullName("U U"),
            status=UserStatus.ACTIVE,
        )

    def test_save_and_get(self) -> None:
        self.repo.save(self.user)
        assert self.repo.get_by_id(self.user.user_id) == self.user

    def test_get_missing_returns_none(self) -> None:
        assert self.repo.get_by_id(UserId(uid())) is None

    def test_delete(self) -> None:
        self.repo.save(self.user)
        self.repo.delete(self.user.user_id)
        assert self.repo.get_by_id(self.user.user_id) is None


class InMemoryOrganizationRepository(OrganizationRepository):
    def __init__(self) -> None:
        self._store: dict[OrganizationId, Organization] = {}

    def get_by_id(self, organization_id: OrganizationId) -> Organization | None:
        return self._store.get(organization_id)

    def save(self, organization: Organization) -> None:
        self._store[organization.organization_id] = organization

    def delete(self, organization_id: OrganizationId) -> None:
        self._store.pop(organization_id, None)


class TestInMemoryOrganizationRepository:
    def setup_method(self) -> None:
        self._repo: OrganizationRepository = InMemoryOrganizationRepository()
        self.org = Organization(
            organization_id=OrganizationId(uid()),
            name="Org",
            organization_type=OrganizationType.LAW_FIRM,
        )

    def test_save_and_get(self) -> None:
        self._repo.save(self.org)
        assert self._repo.get_by_id(self.org.organization_id) == self.org


class InMemoryRoleRepository(RoleRepository):
    def __init__(self) -> None:
        self._store: dict[RoleId, Role] = {}

    def get_by_id(self, role_id: RoleId) -> Role | None:
        return self._store.get(role_id)

    def save(self, role: Role) -> None:
        self._store[role.role_id] = role

    def delete(self, role_id: RoleId) -> None:
        self._store.pop(role_id, None)


class TestInMemoryRoleRepository:
    def setup_method(self) -> None:
        self._repo: RoleRepository = InMemoryRoleRepository()
        self.role = Role(
            role_id=RoleId(uid()),
            organization_id=OrganizationId(uid()),
            name="advocate",
            role_type=RoleType.ORGANIZATION,
        )

    def test_save_and_get(self) -> None:
        self._repo.save(self.role)
        assert self._repo.get_by_id(self.role.role_id) == self.role


class InMemoryPermissionRepository(PermissionRepository):
    def __init__(self) -> None:
        self._store: dict[PermissionId, Permission] = {}

    def get_by_id(self, permission_id: PermissionId) -> Permission | None:
        return self._store.get(permission_id)

    def save(self, permission: Permission) -> None:
        self._store[permission.permission_id] = permission

    def delete(self, permission_id: PermissionId) -> None:
        self._store.pop(permission_id, None)


class TestInMemoryPermissionRepository:
    def setup_method(self) -> None:
        self._repo: PermissionRepository = InMemoryPermissionRepository()
        self.permission = Permission(
            permission_id=PermissionId(uid()),
            organization_id=OrganizationId(uid()),
            name="records:read",
            permission_type=PermissionType.READ,
        )

    def test_save_and_get(self) -> None:
        self._repo.save(self.permission)
        assert self._repo.get_by_id(self.permission.permission_id) == self.permission


class InMemorySessionRepository(SessionRepository):
    def __init__(self) -> None:
        self._store: dict[SessionId, Session] = {}

    def get_by_id(self, session_id: SessionId) -> Session | None:
        return self._store.get(session_id)

    def save(self, session: Session) -> None:
        self._store[session.session_id] = session

    def delete(self, session_id: SessionId) -> None:
        self._store.pop(session_id, None)


class TestInMemorySessionRepository:
    def setup_method(self) -> None:
        self._repo: SessionRepository = InMemorySessionRepository()
        self.session = Session(
            session_id=SessionId(uid()),
            user_id=UserId(uid()),
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        )

    def test_save_and_get(self) -> None:
        self._repo.save(self.session)
        assert self._repo.get_by_id(self.session.session_id) == self.session
