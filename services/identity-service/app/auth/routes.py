"""Auth API routes: login, logout, and current-user lookups."""

import os
from threading import Lock
from time import time

import jwt
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.auth.config import get_auth_settings
from app.auth.dependencies import UserStore, get_token_service, get_user_store
from app.auth.token_service import TokenService
from app.auth.user_store import AuthUser

router = APIRouter(prefix="/auth", tags=["auth"])

_revoked_tokens: set[str] = set()

MAX_LOGIN_ATTEMPTS = 5
LOGIN_LOCKOUT_SECONDS = 30.0
_lock = Lock()
_login_failures: dict[tuple[str, str], list[float]] = {}


def _login_key(email: str, client_ip: str | None) -> tuple[str, str]:
    return email.strip().lower(), client_ip or "unknown"


def _enforce_login_lockout(email: str, client_ip: str | None) -> None:
    key = _login_key(email, client_ip)
    now = time()
    with _lock:
        recent = [t for t in _login_failures.get(key, []) if now - t < LOGIN_LOCKOUT_SECONDS]
        _login_failures[key] = recent
        attempts = len(recent)
    if attempts >= MAX_LOGIN_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                "too many failed login attempts; "
                f"try again in {int(LOGIN_LOCKOUT_SECONDS)} seconds"
            ),
        )


def _note_login_failure(email: str, client_ip: str | None) -> None:
    with _lock:
        _login_failures.setdefault(_login_key(email, client_ip), []).append(time())


def _clear_login_failures(email: str, client_ip: str | None) -> None:
    with _lock:
        _login_failures.pop(_login_key(email, client_ip), None)


class LoginRequest(BaseModel):
    email: str
    password: str


class UserPayload(BaseModel):
    user_id: str
    email: str
    role: str
    organization_id: str | None


def _user_payload(user: AuthUser) -> UserPayload:
    return UserPayload(
        user_id=user.user_id,
        email=user.email,
        role=user.role.value,
        organization_id=user.organization_id,
    )


def _extract_bearer(authorization: str | None) -> str:
    if not authorization:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="missing bearer token")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="malformed authorization header"
        )
    return token.strip()


@router.post("/login")
def login(
    body: LoginRequest,
    request: Request,
    service: TokenService = Depends(get_token_service),
    store: UserStore = Depends(get_user_store),
) -> JSONResponse:
    client_ip = request.client.host if request.client is not None else None
    _enforce_login_lockout(body.email, client_ip)
    user = store.authenticate(body.email, body.password)
    if user is None:
        _note_login_failure(body.email, client_ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid email or password"
        )
    _clear_login_failures(body.email, client_ip)
    token, expires_in = service.issue_token(user)
    response = JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "access_token": token,
            "token_type": "bearer",
            "expires_in": expires_in,
            "user": _user_payload(user).model_dump(),
        },
    )
    response.set_cookie(
        key=get_auth_settings().auth_cookie_name,
        value=token,
        httponly=True,
        secure=os.getenv("COOKIE_SECURE", "false").lower() == "true",
        samesite="lax",
        max_age=expires_in,
    )
    return response


@router.post("/logout")
def logout() -> JSONResponse:
    cookie_name = get_auth_settings().auth_cookie_name
    response = JSONResponse(status_code=status.HTTP_200_OK, content={"status": "logged_out"})
    response.delete_cookie(key=cookie_name)
    return response


@router.get("/me")
def me(
    authorization: str | None = Header(default=None),
    service: TokenService = Depends(get_token_service),
    store: UserStore = Depends(get_user_store),
) -> dict[str, object]:
    token = _extract_bearer(authorization)
    if token in _revoked_tokens:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="session logged out")
    try:
        claims = service.decode_token(token)
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="token expired"
        ) from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid token"
        ) from exc
    user_id = claims.get("user_id")
    if not isinstance(user_id, str):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid token claims")
    user = store.find_by_user_id(user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="user not found")
    return _user_payload(user).model_dump()


__all__ = ["LoginRequest", "UserPayload", "router"]
