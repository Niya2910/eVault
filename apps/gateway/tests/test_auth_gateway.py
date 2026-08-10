"""Tests for the gateway JWT guard on /api/assets/* and the auth proxy routes."""

import asyncio
import datetime
import os

import httpx
import jwt as pyjwt
from fastapi import FastAPI
from fastapi.testclient import TestClient

os.environ.setdefault("IDENTITY_SERVICE_URL", "http://identity-service:8000")
os.environ.setdefault("VAULT_SERVICE_URL", "http://vault-service:8000")
os.environ.setdefault("UPLOAD_TIMEOUT_SECONDS", "30.0")

from apps.gateway import assets, auth_proxy
from apps.gateway.main import app

JWT_SECRET = "justicechain-dev-jwt-secret-change-me"


def _bearer(role: str = "ADMIN", *, expired: bool = False) -> str:
    now = datetime.datetime.now(datetime.UTC)
    exp = (
        int((now - datetime.timedelta(hours=1)).timestamp())
        if expired
        else int((now + datetime.timedelta(hours=1)).timestamp())
    )
    token = pyjwt.encode(
        {
            "user_id": "u-1",
            "email": "admin@justicechain.local",
            "role": role,
            "organization_id": None,
            "iat": int(now.timestamp()),
            "exp": exp,
        },
        JWT_SECRET,
        algorithm="HS256",
    )
    return f"Bearer {token}"


def _build_fake_identity() -> FastAPI:
    fake = FastAPI(title="fake identity")

    @fake.post("/auth/login")
    async def login(body: dict[str, str]) -> dict[str, object]:
        if body.get("email") == "admin@justicechain.local" and body.get("password") == "Admin@123":
            return {"access_token": "fake-token", "token_type": "bearer", "user": {"role": "ADMIN"}}
        return {"detail": "invalid email or password"}

    @fake.get("/auth/me")
    async def me() -> dict[str, object]:
        return {"user_id": "u-1", "email": "admin@justicechain.local", "role": "ADMIN"}

    @fake.post("/auth/logout")
    async def logout() -> dict[str, object]:
        return {"status": "logged_out"}

    return fake


_fake_identity = _build_fake_identity()


def _build_fake_vault() -> FastAPI:
    fake = FastAPI(title="fake vault")

    @fake.get("/assets")
    async def list_assets() -> list[dict[str, object]]:
        return [{"asset_id": "a", "asset_name": "x"}]

    return fake


def _identity_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=_fake_identity), base_url="http://identity"
    )


def _vault_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=_build_fake_vault()), base_url="http://vault"
    )


class _BrokenIdentityClient:
    async def post(self, url: str, **kwargs) -> None:
        raise httpx.ConnectError("refused", request=httpx.Request("POST", url))

    async def get(self, url: str, **kwargs) -> None:
        raise httpx.ConnectError("refused", request=httpx.Request("GET", url))

    async def aclose(self) -> None:
        return None


def test_assets_protected_routes_without_token_reject() -> None:
    c = TestClient(app)
    assert c.get("/api/assets").status_code == 401
    assert (
        c.post("/api/assets/upload", files={"file": ("a.pdf", b"x", "application/pdf")}).status_code
        == 401
    )


def test_assets_reject_invalid_signature() -> None:
    c = TestClient(app)
    bad = "Bearer " + pyjwt.encode(
        {"user_id": "u", "role": "ADMIN", "exp": 9999999999},
        "wrong-secret",
        algorithm="HS256",
    )
    assert c.get("/api/assets", headers={"Authorization": bad}).status_code == 401


def test_assets_reject_expired_token() -> None:
    c = TestClient(app)
    assert c.get("/api/assets", headers={"Authorization": _bearer(expired=True)}).status_code == 401


def test_assets_reject_token_missing_required_claims() -> None:
    c = TestClient(app)
    now = datetime.datetime.now(datetime.UTC)
    missing_claims = "Bearer " + pyjwt.encode(
        {
            "email": "x@y.z",
            "exp": int((now + datetime.timedelta(hours=1)).timestamp()),
        },
        JWT_SECRET,
        algorithm="HS256",
    )
    assert c.get("/api/assets", headers={"Authorization": missing_claims}).status_code == 401


def test_assets_reject_unknown_role_token() -> None:
    c = TestClient(app)
    assert (
        c.get("/api/assets", headers={"Authorization": _bearer(role="PARALEGAL")}).status_code
        == 401
    )


def test_assets_reject_malformed_header() -> None:
    c = TestClient(app)
    assert c.get("/api/assets", headers={"Authorization": "JustAToken"}).status_code == 401
    assert c.get("/api/assets", headers={"Authorization": "Bearer"}).status_code == 401


def test_assets_allow_valid_token() -> None:
    client = _vault_client()
    app.dependency_overrides[assets.upload_http_client] = lambda: client
    try:
        c = TestClient(app)
        response = c.get("/api/assets", headers={"Authorization": _bearer()})
        assert response.status_code == 200
    finally:
        asyncio.run(client.aclose())
        app.dependency_overrides.clear()


def test_auth_login_proxy_forwards_credentials() -> None:
    client = _identity_client()
    app.dependency_overrides[auth_proxy.auth_http_client] = lambda: client
    try:
        c = TestClient(app)
        response = c.post(
            "/api/auth/login",
            json={"email": "admin@justicechain.local", "password": "Admin@123"},
        )
        assert response.status_code == 200
        assert response.json()["user"]["role"] == "ADMIN"
    finally:
        asyncio.run(client.aclose())
        app.dependency_overrides.clear()


def test_auth_login_proxy_bad_credentials() -> None:
    client = _identity_client()
    app.dependency_overrides[auth_proxy.auth_http_client] = lambda: client
    try:
        c = TestClient(app)
        response = c.post(
            "/api/auth/login",
            json={"email": "admin@justicechain.local", "password": "Wrong123"},
        )
        assert response.status_code == 200
        assert response.json()["detail"] == "invalid email or password"
    finally:
        asyncio.run(client.aclose())
        app.dependency_overrides.clear()


def test_auth_me_proxy_forwards_authorization() -> None:
    client = _identity_client()
    app.dependency_overrides[auth_proxy.auth_http_client] = lambda: client
    try:
        c = TestClient(app)
        response = c.get("/api/auth/me", headers={"Authorization": _bearer()})
        assert response.status_code == 200
        assert response.json()["role"] == "ADMIN"
    finally:
        asyncio.run(client.aclose())
        app.dependency_overrides.clear()


def test_auth_proxy_identity_unreachable_502() -> None:
    app.dependency_overrides[auth_proxy.auth_http_client] = _BrokenIdentityClient
    try:
        c = TestClient(app)
        response = c.post("/api/auth/login", json={"email": "a@b.c", "password": "x"})
        assert response.status_code == 502
    finally:
        app.dependency_overrides.clear()
