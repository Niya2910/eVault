"""Tests for the Gateway integrity/audit proxy routes (Mission-003).

Uses a fake Vault ASGI app served via ASGITransport to exercise proxying with
real HTTP semantics, mirroring the existing asset proxy tests.
"""

import asyncio
import datetime
import os

import httpx
import jwt as pyjwt
from fastapi import FastAPI, Header
from fastapi.testclient import TestClient

os.environ.setdefault("IDENTITY_SERVICE_URL", "http://identity-service:8000")
os.environ.setdefault("VAULT_SERVICE_URL", "http://vault-service:8000")
os.environ.setdefault("UPLOAD_TIMEOUT_SECONDS", "30.0")

from apps.gateway import assets
from apps.gateway.main import app

JWT_SECRET = "justicechain-dev-jwt-secret-change-me"


def _bearer(role: str = "JUDGE", user_id: str = "u-1") -> str:
    now = datetime.datetime.now(datetime.UTC)
    token = pyjwt.encode(
        {
            "user_id": user_id,
            "email": "a@b.c",
            "role": role,
            "organization_id": None,
            "iat": int(now.timestamp()),
            "exp": int((now + datetime.timedelta(hours=1)).timestamp()),
        },
        JWT_SECRET,
        algorithm="HS256",
    )
    return f"Bearer {token}"


def _bearer_headers(user_id: str = "u-1") -> dict[str, str]:
    return {"Authorization": _bearer(user_id=user_id)}


def _build_fake_vault() -> FastAPI:
    fake = FastAPI(title="fake vault")

    @fake.get("/assets/a-1/integrity")
    async def integrity() -> dict[str, object]:
        return {"asset_id": "a-1", "algorithm": "SHA-256"}

    @fake.post("/assets/a-1/verify")
    async def verify(
        actor_user_id: str = Header(default="anonymous", alias="X-Actor-User-Id"),
    ) -> dict[str, object]:
        return {"status": "VERIFIED", "actor": actor_user_id}

    @fake.get("/assets/a-1/audit")
    async def audit() -> dict[str, object]:
        return {"asset_id": "a-1", "events": []}

    return fake


_fake_vault = _build_fake_vault()


def _vault_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=_fake_vault), base_url="http://vault"
    )


class _BrokenClient:
    async def post(self, url: str, **kwargs) -> None:
        raise httpx.ConnectError("refused", request=httpx.Request("POST", url))

    async def get(self, url: str, **kwargs) -> None:
        raise httpx.ConnectError("refused", request=httpx.Request("GET", url))

    async def aclose(self) -> None:
        return None


def test_proxy_integrity_forwards() -> None:
    client = _vault_client()
    app.dependency_overrides[assets.upload_http_client] = lambda: client
    try:
        c = TestClient(app)
        response = c.get("/api/assets/a-1/integrity", headers=_bearer_headers())
        assert response.status_code == 200
        assert response.json()["algorithm"] == "SHA-256"
    finally:
        asyncio.run(client.aclose())
        app.dependency_overrides.clear()


def test_proxy_integrity_requires_auth() -> None:
    client = _vault_client()
    app.dependency_overrides[assets.upload_http_client] = lambda: client
    try:
        c = TestClient(app)
        response = c.get("/api/assets/a-1/integrity")
        assert response.status_code == 401
    finally:
        asyncio.run(client.aclose())
        app.dependency_overrides.clear()


def test_proxy_verify_forwards() -> None:
    client = _vault_client()
    app.dependency_overrides[assets.upload_http_client] = lambda: client
    try:
        c = TestClient(app)
        response = c.post("/api/assets/a-1/verify", headers=_bearer_headers(user_id="u-42"))
        assert response.status_code == 200
        assert response.json()["status"] == "VERIFIED"
        assert response.json()["actor"] == "u-42"
    finally:
        asyncio.run(client.aclose())
        app.dependency_overrides.clear()


def test_proxy_verify_requires_auth() -> None:
    client = _vault_client()
    app.dependency_overrides[assets.upload_http_client] = lambda: client
    try:
        c = TestClient(app)
        response = c.post("/api/assets/a-1/verify")
        assert response.status_code == 401
    finally:
        asyncio.run(client.aclose())
        app.dependency_overrides.clear()


def test_proxy_audit_forwards() -> None:
    client = _vault_client()
    app.dependency_overrides[assets.upload_http_client] = lambda: client
    try:
        c = TestClient(app)
        response = c.get("/api/assets/a-1/audit", headers=_bearer_headers())
        assert response.status_code == 200
        assert response.json()["events"] == []
    finally:
        asyncio.run(client.aclose())
        app.dependency_overrides.clear()


def test_proxy_audit_requires_auth() -> None:
    client = _vault_client()
    app.dependency_overrides[assets.upload_http_client] = lambda: client
    try:
        c = TestClient(app)
        response = c.get("/api/assets/a-1/audit")
        assert response.status_code == 401
    finally:
        asyncio.run(client.aclose())
        app.dependency_overrides.clear()


def test_proxy_verify_vault_unreachable_502() -> None:
    app.dependency_overrides[assets.upload_http_client] = _BrokenClient
    try:
        c = TestClient(app)
        response = c.post("/api/assets/a-1/verify", headers=_bearer_headers())
        assert response.status_code == 502
    finally:
        app.dependency_overrides.clear()
