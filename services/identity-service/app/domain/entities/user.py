"""User aggregate root entity."""

from app.domain.enums import UserStatus
from app.domain.exceptions import InvalidUserStatusException
from app.domain.value_objects import Email, FullName, OrganizationId, PhoneNumber, RoleId, UserId


class User:
    """Aggregate root representing an identity of the eVault system."""

    def __init__(
        self,
        user_id: UserId,
        organization_id: OrganizationId,
        email: Email,
        full_name: FullName,
        phone: PhoneNumber | None = None,
        status: UserStatus = UserStatus.ACTIVE,
    ) -> None:
        self._user_id = user_id
        self._organization_id = organization_id
        self._email = email
        self._full_name = full_name
        self._phone = phone
        self._status = status
        self._roles: dict[RoleId, None] = {}

    @property
    def user_id(self) -> UserId:
        return self._user_id

    @property
    def organization_id(self) -> OrganizationId:
        return self._organization_id

    @property
    def email(self) -> Email:
        return self._email

    @property
    def full_name(self) -> FullName:
        return self._full_name

    @property
    def phone(self) -> PhoneNumber | None:
        return self._phone

    @property
    def status(self) -> UserStatus:
        return self._status

    @property
    def role_ids(self) -> frozenset[RoleId]:
        return frozenset(self._roles)

    def assign_role(self, role_id: RoleId) -> None:
        """Assign a role to this user."""
        if self._status is not UserStatus.ACTIVE:
            raise InvalidUserStatusException("only active users can be assigned roles")
        self._roles[role_id] = None

    def revoke_role(self, role_id: RoleId) -> None:
        """Revoke a role from this user."""
        self._roles.pop(role_id, None)

    def update_profile(self, full_name: FullName, phone: PhoneNumber | None) -> None:
        """Update the user's profile details."""
        self._full_name = full_name
        self._phone = phone

    def disable(self) -> None:
        """Disable the user account."""
        if self._status is UserStatus.DISABLED:
            raise InvalidUserStatusException(f"user {self._user_id.value} is already disabled")
        self._status = UserStatus.DISABLED

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, User):
            return NotImplemented
        return self._user_id == other._user_id

    def __hash__(self) -> int:
        return hash(self._user_id)
