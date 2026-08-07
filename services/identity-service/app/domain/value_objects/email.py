"""Email value object."""

from dataclasses import dataclass

from app.domain.validators import EmailValidator


@dataclass(frozen=True, slots=True)
class Email:
    """An email address. Immutable, self-validating."""

    value: str

    def __init__(self, value: str) -> None:
        object.__setattr__(self, "value", EmailValidator.normalize(value))
