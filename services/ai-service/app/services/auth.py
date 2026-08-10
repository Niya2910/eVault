"""Validation of the request-level JWT and the asset authorization rules.

The AI service trusts the same HMAC secret as the gateway. Every request that
flows in through the gateway already carries a verified Bearer token. This
service re-verifies the signature and enforces the ownership rule for the
CITIZEN role when needed.
"""

from __future__ import annotations

from dataclasses import dataclass

import jwt as pyjwt

from app.domain.exceptions import ForbiddenError

__all__ = ["Actor", "AuthService"]

RESERVED_ROLES = {"ADMIN", "LAWYER", "JUDGE"}

# Every role the identity service can mint. Tokens carrying an unknown role are
# rejected outright instead of being silently downgraded to CITIZEN.
KNOWN_ROLES = frozenset(RESERVED_ROLES | {"CITIZEN"})

REQUIRED_CLAIMS = ("user_id", "role", "exp")


@dataclass(frozen=True, slots=True)
class Actor:
    user_id: str
    role: str


class AuthService:
    def __init__(self, jwt_secret: str) -> None:
        self._secret = jwt_secret

    def decode_token(self, bearer: str) -> Actor:
        if not bearer:
            raise pyjwt.InvalidTokenError("missing bearer token")
        payload = pyjwt.decode(
            bearer,
            self._secret,
            algorithms=["HS256"],
            options={"verify_exp": True, "require": list(REQUIRED_CLAIMS)},
        )
        user_id = str(payload.get("user_id", ""))
        role = str(payload.get("role", "")).upper()
        if not user_id:
            raise pyjwt.InvalidTokenError("token missing subject")
        if role not in KNOWN_ROLES:
            raise pyjwt.InvalidTokenError("token carrying an unknown role")
        return Actor(user_id=user_id, role=role)

    @staticmethod
    def _staff(role: str) -> bool:
        return role in RESERVED_ROLES

    @classmethod
    def is_staff(cls, role: str) -> bool:
        """Public alias: whether a role may act on any asset (staff member)."""
        return cls._staff(role)

    async def require_asset_access(self, actor: Actor, owner_id: str | None) -> None:
        """Raise ForbiddenError unless the actor may work on this asset.

        Staff roles (ADMIN, LAWYER, JUDGE) may work on any asset; a CITIZEN may
        only work on assets they themselves own (the vault metadata is the
        source of truth for the owner).
        """
        if self._staff(actor.role):
            return
        if owner_id and actor.user_id == owner_id:
            return
        raise ForbiddenError("You may not access another user's document.")


def bearer_token(header: str | None) -> str:
    if not header or " " not in header:
        return ""
    scheme, _, value = header.partition(" ")
    if scheme.lower() != "bearer":
        return ""
    return value
