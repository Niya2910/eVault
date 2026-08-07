"""FullName value object."""

from dataclasses import dataclass

from app.domain.validators import FullNameValidator


@dataclass(frozen=True, slots=True)
class FullName:
    """A person's full name. Immutable, self-validating."""

    value: str

    def __init__(self, value: str) -> None:
        object.__setattr__(self, "value", FullNameValidator.normalize(value))
