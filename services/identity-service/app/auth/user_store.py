"""In-memory seeded users with bcrypt password hashes and simple RBAC roles.

Password hashes are derived at application start from plaintext demo secrets.
This is a dev/demo store; a database-backed repository is out of scope.
"""

import uuid
from dataclasses import dataclass

import bcrypt

from app.auth.role import Role


@dataclass(frozen=True, slots=True)
class AuthUser:
    """An authenticated principal used to issue JWTs."""

    user_id: str
    email: str
    role: Role
    organization_id: str | None
    password_hash: str


_role_password_plain: dict[tuple[Role, str], str] = {
    (Role.ADMIN, "admin@justicechain.local"): "Admin@123",
    (Role.JUDGE, "judge@justicechain.local"): "Judge@123",
    (Role.LAWYER, "lawyer@justicechain.local"): "Lawyer@123",
    (Role.CITIZEN, "citizen@justicechain.local"): "Citizen@123",
}


def _hash(password: str) -> bytes:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())


def build_seeded_users() -> list[AuthUser]:
    """Create the four demo users with freshly bcrypt-hashed passwords.

    User IDs are deterministic UUID v5 names from the email so tokens issued in
    one request verify against a store built in a later request.
    """
    users: list[AuthUser] = []
    for (role, email), password in _role_password_plain.items():
        users.append(
            AuthUser(
                user_id=str(uuid.uuid5(uuid.NAMESPACE_URL, email)),
                email=email,
                role=role,
                organization_id=None,
                password_hash=_hash(password).decode("ascii"),
            )
        )
    return users


class InMemoryUserStore:
    """A minimal in-memory user repository seeded with demo identities."""

    def __init__(self, users: list[AuthUser] | None = None) -> None:
        self._users = {u.email: u for u in (users if users is not None else build_seeded_users())}

    def find_by_email(self, email: str) -> AuthUser | None:
        return self._users.get(email)

    def find_by_user_id(self, user_id: str) -> AuthUser | None:
        for user in self._users.values():
            if user.user_id == user_id:
                return user
        return None

    def verify_password(self, plaintext: str, password_hash: str) -> bool:
        return bcrypt.checkpw(plaintext.encode("utf-8"), password_hash.encode("ascii"))

    def authenticate(self, email: str, password: str) -> AuthUser | None:
        user = self.find_by_email(email)
        if user is None:
            return None
        if not self.verify_password(password, user.password_hash):
            return None
        return user


__all__ = ["AuthUser", "InMemoryUserStore", "build_seeded_users"]
