"""IdentityProfile entity."""

from app.domain.enums import UserStatus
from app.domain.value_objects import Email, FullName, OrganizationId, PhoneNumber, UserId


class IdentityProfile:
    """Entity describing a user's identity details."""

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

    def change_email(self, new_email: Email) -> None:
        """Update the profile email."""
        self._email = new_email

    def change_phone(self, new_phone: PhoneNumber) -> None:
        """Update the profile phone number."""
        self._phone = new_phone

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, IdentityProfile):
            return NotImplemented
        return self._user_id == other._user_id

    def __hash__(self) -> int:
        return hash(self._user_id)
