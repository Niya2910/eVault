"""Tests for the Gateway asset proxy routes (Mission-002: JWT-guarded).

Uses a fake Vault ASGI app served via ASGITransport so proxying is exercised with
real HTTP semantics without any live downstream services.
"""

import asyncio
import datetime
import os

import httpx
import jwt as pyjwt
from fastapi import FastAPI, File, UploadFile
from fastapi.testclient import TestClient

os.environ.setdefault("IDENTITY_SERVICE_URL", "http://identity-service:8000")
os.environ.setdefault("VAULT_SERVICE_URL", "http://vault-service:8000")
os.environ.setdefault("UPLOAD_TIMEOUT_SECONDS", "30.0")

from apps.gateway import assets
from apps.gateway.main import app

JWT_SECRET = "justicechain-dev-jwt-secret-change-me"


def _bearer(role: str = "ADMIN", email: str = "a@b.c") -> str:
    now = datetime.datetime.now(datetime.UTC)
    token = pyjwt.encode(
        {
            "user_id": "u-1",
            "email": email,
            "role": role,
            "organization_id": None,
            "iat": int(now.timestamp()),
            "exp": int((now + datetime.timedelta(hours=1)).timestamp()),
        },
        JWT_SECRET,
        algorithm="HS256",
    )
    return f"Bearer {token}"


def _build_fake_vault() -> FastAPI:
    fake = FastAPI(title="fake vault")

    @fake.post("/assets/upload")
    async def upload_asset(
        file: UploadFile = File(...),
    ) -> dict[str, object]:
        content = await file.read()
        return {"asset_id": "created-1", "status": "STORED", "size": len(content)}

    @fake.get("/assets")
    async def list_assets() -> list[dict[str, object]]:
        return [{"asset_id": "a", "asset_name": "x"}]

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


def test_proxy_upload_forwards_to_vault() -> None:
    client = _vault_client()
    app.dependency_overrides[assets.upload_http_client] = lambda: client
    try:
        c = TestClient(app)
        response = c.post(
            "/api/assets/upload",
            files={"file": ("case.pdf", b"data", "application/pdf")},
            data={"owner_id": "u1"},
            headers={"Authorization": _bearer()},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "STORED"
    finally:
        asyncio.run(client.aclose())
        app.dependency_overrides.clear()


def test_proxy_list_forwards_to_vault() -> None:
    client = _vault_client()
    app.dependency_overrides[assets.upload_http_client] = lambda: client
    try:
        c = TestClient(app)
        response = c.get("/api/assets", headers={"Authorization": _bearer()})
        assert response.status_code == 200
        assert response.json() == [{"asset_id": "a", "asset_name": "x"}]
    finally:
        asyncio.run(client.aclose())
        app.dependency_overrides.clear()


def test_proxy_upload_vault_unreachable_returns_502() -> None:
    app.dependency_overrides[assets.upload_http_client] = _BrokenClient
    try:
        c = TestClient(app)
        response = c.post(
            "/api/assets/upload",
            files={"file": ("a.pdf", b"x", "application/pdf")},
            headers={"Authorization": _bearer()},
        )
        assert response.status_code == 502
    finally:
        app.dependency_overrides.clear()


def test_proxy_list_vault_unreachable_returns_502() -> None:
    app.dependency_overrides[assets.upload_http_client] = _BrokenClient
    try:
        c = TestClient(app)
        response = c.get("/api/assets", headers={"Authorization": _bearer()})
        assert response.status_code == 502
    finally:
        app.dependency_overrides.clear()


def test_health_still_works() -> None:
    c = TestClient(app)
    response = c.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "UP"
