"""Bearer-token helpers for the Vault service.

The vault shares the same JWT secret as the gateway and the AI service. It
decodes the token locally to learn who is asking and what role they hold; the
actual ownership enforcement happens in AssetContentService.
"""

from __future__ import annotations

import jwt

__all__ = ["bearer_claims", "bearer_token"]

# Roles minted by the identity service. Any role outside this set is rejected
# rather than being silently downgraded to a weaker default.
KNOWN_ROLES = frozenset({"ADMIN", "JUDGE", "LAWYER", "CITIZEN"})

REQUIRED_CLAIMS = ("user_id", "role", "exp")


def bearer_token(header: str | None) -> str:
    if not header or " " not in header:
        return ""
    scheme, _, value = header.partition(" ")
    return value if scheme.lower() == "bearer" else ""


def bearer_claims(header: str | None, secret: str) -> tuple[str, str] | None:
    token = bearer_token(header)
    if not token:
        return None
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            options={"verify_exp": True, "require": list(REQUIRED_CLAIMS)},
        )
    except jwt.PyJWTError:
        return None
    user_id = str(payload.get("user_id", ""))
    role = str(payload.get("role", "")).upper()
    if not user_id or role not in KNOWN_ROLES:
        return None
    return user_id, role
