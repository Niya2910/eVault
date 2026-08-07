"""PermissionReference canonical contract."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PermissionReference:
    """Public reference to a permission for inter-service communication."""

    permission_id: str
    organization_id: str
    name: str
    permission_type: str
