"""Full name validator for the identity domain."""

import re

_WHITESPACE = re.compile(r"\s+")


class FullNameValidator:
    """Validate and normalize person full names."""

    _MIN_LENGTH = 2
    _MAX_LENGTH = 200

    @classmethod
    def is_valid(cls, value: str) -> bool:
        return cls.normalize_if_possible(value) is not None

    @classmethod
    def normalize(cls, value: str) -> str:
        normalized = cls.normalize_if_possible(value)
        if normalized is None:
            raise ValueError(f"invalid full name: {value!r}")
        return normalized

    @classmethod
    def normalize_if_possible(cls, value: str) -> str | None:
        collapsed = _WHITESPACE.sub(" ", value.strip())
        if not cls._MIN_LENGTH <= len(collapsed) <= cls._MAX_LENGTH:
            return None
        if not collapsed.isprintable():
            return None
        if not any(char.isalpha() for char in collapsed):
            return None
        return collapsed
