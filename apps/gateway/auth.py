"""Bearer-token authentication for the Gateway.

The gateway validates JWT signatures locally (shared JWT_SECRET) and rejects
requests with missing, malformed, expired, or claim-incomplete tokens before
they reach downstream services.
"""

import jwt
from fastapi import Depends, Header, HTTPException, status

from apps.gateway.config import get_gateway_settings

# Roles minted by the identity service. A token carrying an unknown role is
# rejected here, before it can reach downstream services.
KNOWN_ROLES = frozenset({"ADMIN", "JUDGE", "LAWYER", "CITIZEN"})

ANONYMOUS = "anonymous"


def require_bearer(
    authorization: str | None = Header(default=None),
) -> str:
    """Validate the Authorization bearer token and return it for forwarding.

    A missing, malformed, expired, or invalidly-signed token raises 401 so
    protected routes never reach downstream services. The token must also carry
    the required claims (``user_id``, ``role``, ``exp``) so a claim-free or
    role-less token cannot enter the platform.
    """
    if not authorization:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="missing bearer token")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="malformed authorization header"
        )
    secret = get_gateway_settings().jwt_secret
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            options={"verify_exp": True, "require": ["user_id", "role", "exp"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="token expired"
        ) from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid token"
        ) from exc
    role = str(payload.get("role", "")).upper()
    if role not in KNOWN_ROLES:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid token")
    return token


def _user_id_of(token: str) -> str | None:
    """Decode identity claims locally (signature already validated) for headers."""
    secret = get_gateway_settings().jwt_secret
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            options={"verify_exp": True, "require": ["user_id", "role", "exp"]},
        )
        return str(payload.get("user_id")) if payload.get("user_id") else None
    except jwt.PyJWTError:
        return None


def get_bearer_header(bearer: str = Depends(require_bearer)) -> dict[str, str]:
    return {"Authorization": f"Bearer {bearer}"}


def get_actor_id(bearer: str = Depends(require_bearer)) -> str:
    """Return the acting user's id (for audit), defaulting to anonymous."""
    return _user_id_of(bearer) or ANONYMOUS


def get_actor_header(
    bearer: str = Depends(require_bearer),
) -> dict[str, str]:
    return {"X-Actor-User-Id": _user_id_of(bearer) or ANONYMOUS}


__all__ = [
    "get_actor_header",
    "get_actor_id",
    "get_bearer_header",
    "require_bearer",
]
