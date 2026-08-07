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


def get_bearer_header(bearer: str = Depends(require_bearer)) -> dict[str, str]:
    return {"Authorization": f"Bearer {bearer}"}


__all__ = ["get_bearer_header", "require_bearer"]
