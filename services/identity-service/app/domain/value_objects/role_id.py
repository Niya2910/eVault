"""RoleId value object."""

from dataclasses import dataclass
from uuid import UUID

from app.domain.validators import UUIDValidator


@dataclass(frozen=True, slots=True)
class RoleId:
    """Identifies a role. Immutable, self-validating."""

    value: UUID

    def __init__(self, value: str | UUID) -> None:
        object.__setattr__(self, "value", UUIDValidator.normalize(value))
