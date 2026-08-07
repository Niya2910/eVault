"""UserReference canonical contract."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class UserReference:
    """Public reference to a user for inter-service communication."""

    user_id: str
    organization_id: str
    email: str
    full_name: str
    status: str
