"""UserSummary DTO."""

from dataclasses import dataclass

from app.domain.enums import UserStatus
from app.domain.value_objects import Email, FullName, OrganizationId, UserId


@dataclass(frozen=True, slots=True)
class UserSummary:
    """Summary of a user for read interfaces."""

    user_id: UserId
    organization_id: OrganizationId
    email: Email
    full_name: FullName
    status: UserStatus
