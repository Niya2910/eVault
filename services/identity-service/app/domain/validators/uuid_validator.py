"""UUID validator for the identity domain."""

import re
from uuid import UUID

_UUID_PATTERN = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


class UUIDValidator:
    """Validate and normalize UUID identifiers."""

    @staticmethod
    def is_valid(value: str) -> bool:
        if not _UUID_PATTERN.fullmatch(value):
            return False
        try:
            UUID(value)
        except ValueError:
            return False
        return True

    @staticmethod
    def normalize(value: str | UUID) -> UUID:
        if isinstance(value, UUID):
            return value
        if not UUIDValidator.is_valid(value):
            raise ValueError(f"invalid UUID: {value!r}")
        return UUID(value)
