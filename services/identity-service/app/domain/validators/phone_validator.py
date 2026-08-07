"""Phone validator for the identity domain."""

import re

_PHONE_PATTERN = re.compile(r"^\+?[1-9][0-9]{6,14}$")


class PhoneValidator:
    """Validate and normalize phone numbers."""

    _MIN_LENGTH = 7
    _MAX_LENGTH = 15

    @classmethod
    def is_valid(cls, value: str) -> bool:
        return cls.normalize_if_possible(value) is not None

    @classmethod
    def normalize(cls, value: str) -> str:
        normalized = cls.normalize_if_possible(value)
        if normalized is None:
            raise ValueError(f"invalid phone number: {value!r}")
        return normalized

    @classmethod
    def normalize_if_possible(cls, value: str) -> str | None:
        candidate = value.strip()
        if not cls._length_is_valid(candidate):
            return None
        if not _PHONE_PATTERN.fullmatch(candidate):
            return None
        return candidate

    @classmethod
    def _length_is_valid(cls, candidate: str) -> bool:
        return cls._MIN_LENGTH <= len(candidate) <= cls._MAX_LENGTH
