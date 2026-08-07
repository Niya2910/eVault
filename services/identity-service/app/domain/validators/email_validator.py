"""Email validator for the identity domain."""

import re

_EMAIL_PATTERN = re.compile(r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$")


class EmailValidator:
    """Validate and normalize email addresses."""

    _MAX_LENGTH = 254

    @classmethod
    def is_valid(cls, value: str) -> bool:
        candidate = cls.normalize_if_possible(value)
        if candidate is None:
            return False
        return len(candidate) <= cls._MAX_LENGTH

    @classmethod
    def normalize(cls, value: str) -> str:
        normalized = cls.normalize_if_possible(value)
        if normalized is None:
            raise ValueError(f"invalid email: {value!r}")
        return normalized

    @staticmethod
    def normalize_if_possible(value: str) -> str | None:
        candidate = value.strip().lower()
        if not candidate or len(candidate) > EmailValidator._MAX_LENGTH:
            return None
        if not _EMAIL_PATTERN.fullmatch(candidate):
            return None
        return candidate
