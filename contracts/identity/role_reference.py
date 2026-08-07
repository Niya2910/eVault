"""RoleReference canonical contract."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RoleReference:
    """Public reference to a role for inter-service communication."""

    role_id: str
    organization_id: str
    name: str
    role_type: str
