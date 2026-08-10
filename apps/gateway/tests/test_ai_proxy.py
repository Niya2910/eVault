"""Tests for the Gateway AI proxy routes (Mission-004).

A fake AI ASGI app served via ASGITransport is used so proxying is exercised
with real HTTP semantics: bearer forwarding, method/path preservation, and
failure mapping, without any live downstream service.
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
os.environ.setdefault("AI_SERVICE_URL", "http://ai-service:8000")

from apps.gateway import ai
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


class FakeAIService:
    def __init__(self) -> None:
        self.seen_auth: str | None = None
        self.seen_spoofed_header: str | None = None

    def build(self) -> FastAPI:
        fake = FastAPI(title="fake ai")

        @fake.post("/api/ai/query")
        async def query(
            payload: dict[str, object],
            authorization: str | None = Header(default=None),
            x_actor_user_id: str | None = Header(default=None, alias="X-Actor-User-Id"),
            x_user_id: str | None = Header(default=None, alias="X-User-Id"),
        ) -> dict[str, object]:
            self.seen_auth = authorization
            self.seen_spoofed_header = (
                f"{x_actor_user_id}|{x_user_id}" if x_actor_user_id or x_user_id else None
            )
            return {
                "answer": "the witness affirmed attendance",
                "confidence": "SUPPORTED",
                "citations": [{"asset_id": "a1", "page_or_section": "page 1"}],
                "question": payload.get("question"),
            }

        @fake.get("/api/ai/status/{asset_id}")
        async def status(asset_id: str) -> dict[str, object]:
            return {"asset_id": asset_id, "status": "INDEXED"}

        return fake


_fake_ai = FakeAIService()


def _ai_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=_fake_ai.build()), base_url="http://ai"
    )


class _BrokenClient:
    async def request(self, method: str, url: str, **kwargs) -> None:
        raise httpx.ConnectError("refused", request=httpx.Request(method, url))

    async def post(self, url: str, **kwargs) -> None:
        raise httpx.ConnectError("refused", request=httpx.Request("POST", url))

    async def get(self, url: str, **kwargs) -> None:
        raise httpx.ConnectError("refused", request=httpx.Request("GET", url))

    async def aclose(self) -> None:
        return None


def test_proxy_query_forwards_bearer_and_body() -> None:
    client = _ai_client()
    app.dependency_overrides[ai.ai_http_client] = lambda: client
    try:
        c = TestClient(app)
        response = c.post(
            "/api/ai/query",
            json={"question": "who attended"},
            headers={"Authorization": _bearer()},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["confidence"] == "SUPPORTED"
        assert body["question"] == "who attended"
        assert _fake_ai.seen_auth == _bearer()
    finally:
        asyncio.run(client.aclose())
        app.dependency_overrides.clear()


def test_proxy_status_get_forwards_path() -> None:
    client = _ai_client()
    app.dependency_overrides[ai.ai_http_client] = lambda: client
    try:
        c = TestClient(app)
        response = c.get("/api/ai/status/asset-9", headers={"Authorization": _bearer()})
        assert response.status_code == 200
        assert response.json() == {"asset_id": "asset-9", "status": "INDEXED"}
    finally:
        asyncio.run(client.aclose())
        app.dependency_overrides.clear()


def test_proxy_requires_valid_bearer() -> None:
    c = TestClient(app)
    response = c.post("/api/ai/query", json={"question": "q"})
    assert response.status_code == 401


def test_proxy_strips_spoofable_identity_headers() -> None:
    _fake_ai.seen_spoofed_header = None
    client = _ai_client()
    app.dependency_overrides[ai.ai_http_client] = lambda: client
    try:
        c = TestClient(app)
        response = c.post(
            "/api/ai/query",
            json={"question": "who attended"},
            headers={
                "Authorization": _bearer(),
                "X-Actor-User-Id": "attacker-9",
                "X-User-Id": "admin",
            },
        )
        assert response.status_code == 200
        assert _fake_ai.seen_spoofed_header is None
    finally:
        asyncio.run(client.aclose())
        app.dependency_overrides.clear()


def test_proxy_rejects_unknown_role_token() -> None:
    c = TestClient(app)
    response = c.post(
        "/api/ai/query",
        json={"question": "q"},
        headers={"Authorization": _bearer(role="PARALEGAL")},
    )
    assert response.status_code == 401


def test_proxy_ai_unreachable_returns_502() -> None:
    app.dependency_overrides[ai.ai_http_client] = _BrokenClient
    try:
        c = TestClient(app)
        response = c.post(
            "/api/ai/query",
            json={"question": "q"},
            headers={"Authorization": _bearer()},
        )
        assert response.status_code == 502
    finally:
        app.dependency_overrides.clear()
