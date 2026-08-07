"""IdentityConfig plain configuration value object."""

from dataclasses import dataclass
from datetime import timedelta


@dataclass(frozen=True, slots=True)
class IdentityConfig:
    """Plain domain configuration for the identity engine.

    Deliberately free of environment reads and secrets. The adapter layer is
    responsible for sourcing these values from settings.
    """

    session_ttl: timedelta = timedelta(hours=24)
    max_role_assignments_per_user: int = 100
