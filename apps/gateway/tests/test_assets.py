"""Tests for the Gateway asset proxy routes (Mission-002: JWT-guarded).

Uses a fake Vault ASGI app served via ASGITransport so proxying is exercised with
real HTTP semantics without any live downstream services.
"""

import asyncio
import datetime
import os

import httpx
import jwt as pyjwt
from fastapi import FastAPI, File, Form, UploadFile
from fastapi.testclient import TestClient

os.environ.setdefault("IDENTITY_SERVICE_URL", "http://identity-service:8000")
os.environ.setdefault("VAULT_SERVICE_URL", "http://vault-service:8000")
os.environ.setdefault("UPLOAD_TIMEOUT_SECONDS", "30.0")

from fastapi import Header, Response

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
    captured: dict[str, object] = {}
    content_captured: dict[str, object] = {}

    @fake.post("/assets/upload")
    async def upload_asset(
        file: UploadFile = File(...),
        owner_id: str | None = Form(None),
    ) -> dict[str, object]:
        content = await file.read()
        captured["owner_id"] = owner_id
        return {
            "asset_id": "created-1",
            "status": "STORED",
            "size": len(content),
            "owner_id": owner_id or "anonymous",
        }

    @fake.get("/assets")
    async def list_assets() -> list[dict[str, object]]:
        return [{"asset_id": "a", "asset_name": "x"}]

    @fake.get("/assets/{asset_id}")
    async def get_asset(asset_id: str) -> dict[str, object]:
        return {"asset_id": asset_id, "asset_name": "meta"}

    @fake.get("/assets/{asset_id}/content")
    async def get_content(
        asset_id: str,
        x_access_key: str | None = Header(default=None, alias="X-Access-Key"),
    ):
        content_captured["asset_id"] = asset_id
        content_captured["access_key"] = x_access_key
        return Response("bytes", media_type="application/pdf")

    @fake.post("/assets/{asset_id}/unlock")
    async def unlock_asset(asset_id: str, body: dict[str, object]) -> dict[str, object]:
        return {"asset_id": asset_id, "key_id": str(body.get("access_key"))}

    captured_and_build: tuple[dict[str, object], dict[str, object], FastAPI] = (
        captured,
        content_captured,
        fake,
    )
    return captured_and_build


_captured_upload, _captured_content, _fake_vault = _build_fake_vault()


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


def test_upload_citizen_owner_bound_to_token() -> None:
    _captured_upload.clear()
    client = _vault_client()
    app.dependency_overrides[assets.upload_http_client] = lambda: client
    try:
        c = TestClient(app)
        response = c.post(
            "/api/assets/upload",
            files={"file": ("c.pdf", b"data", "application/pdf")},
            data={"owner_id": "evil-owner-id"},
            headers={"Authorization": _bearer(role="CITIZEN", email="c@x.y")},
        )
        assert response.status_code == 200
        assert _captured_upload["owner_id"] == "u-1"
    finally:
        asyncio.run(client.aclose())
        app.dependency_overrides.clear()


def test_upload_staff_may_set_explicit_owner() -> None:
    _captured_upload.clear()
    client = _vault_client()
    app.dependency_overrides[assets.upload_http_client] = lambda: client
    try:
        c = TestClient(app)
        response = c.post(
            "/api/assets/upload",
            files={"file": ("c.pdf", b"data", "application/pdf")},
            data={"owner_id": "client-listed-owner"},
            headers={"Authorization": _bearer(role="ADMIN")},
        )
        assert response.status_code == 200
        assert _captured_upload["owner_id"] == "client-listed-owner"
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


def test_proxy_get_asset_metadata_forwards_to_vault() -> None:
    client = _vault_client()
    app.dependency_overrides[assets.upload_http_client] = lambda: client
    try:
        c = TestClient(app)
        response = c.get("/api/assets/asset-9", headers={"Authorization": _bearer()})
        assert response.status_code == 200
        assert response.json() == {"asset_id": "asset-9", "asset_name": "meta"}
    finally:
        asyncio.run(client.aclose())
        app.dependency_overrides.clear()


def test_proxy_get_asset_integrity_still_forwarded() -> None:
    client = _vault_client()
    app.dependency_overrides[assets.upload_http_client] = lambda: client
    try:
        c = TestClient(app)
        response = c.get("/api/assets/asset-9/integrity", headers={"Authorization": _bearer()})
        assert response.status_code == 404
    finally:
        asyncio.run(client.aclose())
        app.dependency_overrides.clear()


def test_proxy_content_forwards_access_key_header() -> None:
    client = _vault_client()
    app.dependency_overrides[assets.upload_http_client] = lambda: client
    try:
        c = TestClient(app)
        response = c.get(
            "/api/assets/asset-9/content",
            headers={"Authorization": _bearer(), "X-Access-Key": "secret-key-123"},
        )
        assert response.status_code == 200
        assert response.content == b"bytes"
        assert _captured_content["asset_id"] == "asset-9"
        assert _captured_content["access_key"] == "secret-key-123"
    finally:
        asyncio.run(client.aclose())
        app.dependency_overrides.clear()


def test_proxy_unlock_forwards_body_to_vault() -> None:
    client = _vault_client()
    app.dependency_overrides[assets.upload_http_client] = lambda: client
    try:
        c = TestClient(app)
        response = c.post(
            "/api/assets/asset-9/unlock",
            json={"access_key": "pasted-key"},
            headers={"Authorization": _bearer()},
        )
        assert response.status_code == 200
        assert response.json() == {"asset_id": "asset-9", "key_id": "pasted-key"}
    finally:
        asyncio.run(client.aclose())
        app.dependency_overrides.clear()


def test_proxy_unlock_without_bearer_is_401() -> None:
    client = _vault_client()
    app.dependency_overrides[assets.upload_http_client] = lambda: client
    try:
        c = TestClient(app)
        response = c.post("/api/assets/asset-9/unlock", json={"access_key": "x"})
        assert response.status_code == 401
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
