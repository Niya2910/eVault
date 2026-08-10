"""Gateway auth proxy routes forwarding to the Identity Service.

The gateway relays login/logout and current-user lookups. Asset routes enforce
the bearer token; this module only proxies auth traffic and never stores tokens.
Error detail is sanitized so internal hostnames/exceptions are never echoed.
"""

import httpx
from fastapi import APIRouter, Depends, Header
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from apps.gateway.config import get_gateway_settings

router = APIRouter(prefix="/api/auth", tags=["auth"])


def auth_http_client() -> httpx.AsyncClient:
    timeout = httpx.Timeout(get_gateway_settings().request_timeout_seconds)
    return httpx.AsyncClient(timeout=timeout)


def _identity_base() -> str:
    return get_gateway_settings().identity_service_url


class LoginBody(BaseModel):
    email: str
    password: str


def _to_json_response(response: httpx.Response) -> Response:
    try:
        body = response.json()
    except ValueError:
        body = None
    return JSONResponse(status_code=response.status_code, content=body)


def _sanitize_unreachable(service: str) -> Response:
    return JSONResponse(
        status_code=502,
        content={"detail": f"{service} unreachable"},
    )


@router.post("/login")
async def proxy_login(
    body: LoginBody,
    client: httpx.AsyncClient = Depends(auth_http_client),
) -> Response:
    """Proxy a login request to the Identity Service."""
    try:
        response = await client.post(f"{_identity_base()}/auth/login", json=body.model_dump())
    except httpx.HTTPError:
        return _sanitize_unreachable("identity service")
    finally:
        await client.aclose()
    return _to_json_response(response)


@router.post("/logout")
async def proxy_logout(
    client: httpx.AsyncClient = Depends(auth_http_client),
) -> Response:
    """Proxy a logout to the Identity Service."""
    try:
        response = await client.post(f"{_identity_base()}/auth/logout")
    except httpx.HTTPError:
        return _sanitize_unreachable("identity service")
    finally:
        await client.aclose()
    return _to_json_response(response)


@router.get("/me")
async def proxy_me(
    authorization: str | None = Header(default=None),
    client: httpx.AsyncClient = Depends(auth_http_client),
) -> Response:
    """Proxy the current-user profile to the Identity Service."""
    headers = {"Authorization": authorization} if authorization else {}
    try:
        response = await client.get(f"{_identity_base()}/auth/me", headers=headers)
    except httpx.HTTPError:
        return _sanitize_unreachable("identity service")
    finally:
        await client.aclose()
    return _to_json_response(response)
