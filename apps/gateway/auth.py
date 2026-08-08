"""Bearer-token authentication for the Gateway.

The gateway validates JWT signatures locally (shared JWT_SECRET) and rejects
requests with missing or invalid tokens before they reach downstream services.
"""

import jwt
from fastapi import Depends, Header, HTTPException, status

from apps.gateway.config import get_gateway_settings


def require_bearer(
    authorization: str | None = Header(default=None),
) -> str:
    """Validate the Authorization bearer token and return it for forwarding.

    A missing, malformed, expired, or invalidly-signed token raises 401 so
    protected routes never reach downstream services.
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
        jwt.decode(token, secret, algorithms=["HS256"], options={"verify_exp": True})
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="token expired"
        ) from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid token"
        ) from exc
    return token


def _user_id_of(token: str) -> str | None:
    """Decode role claims locally (signature already validated) for headers."""
    secret = get_gateway_settings().jwt_secret
    try:
        payload = jwt.decode(token, secret, algorithms=["HS256"], options={"verify_exp": True})
        return str(payload.get("user_id")) if payload.get("user_id") else None
    except jwt.PyJWTError:
        return None


def get_bearer_header(bearer: str = Depends(require_bearer)) -> dict[str, str]:
    return {"Authorization": f"Bearer {bearer}"}


def get_actor_id(bearer: str = Depends(require_bearer)) -> str:
    """Return the acting user's id (for audit), defaulting to anonymous."""
    return _user_id_of(bearer) or "anonymous"


def get_actor_header(
    bearer: str = Depends(require_bearer),
) -> dict[str, str]:
    return {"X-Actor-User-Id": _user_id_of(bearer) or "anonymous"}


__all__ = [
    "get_actor_header",
    "get_actor_id",
    "get_bearer_header",
    "require_bearer",
]
