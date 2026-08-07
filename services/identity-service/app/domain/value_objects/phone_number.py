"""PhoneNumber value object."""

from dataclasses import dataclass

from app.domain.validators import PhoneValidator


@dataclass(frozen=True, slots=True)
class PhoneNumber:
    """A phone number. Immutable, self-validating."""

    value: str

    def __init__(self, value: str) -> None:
        object.__setattr__(self, "value", PhoneValidator.normalize(value))
