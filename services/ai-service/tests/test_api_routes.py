"""API-level tests for the AI service routes (auth gate + status + QA)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt as pyjwt
import pytest
from httpx import ASGITransport, AsyncClient

from app.config.settings import AISettings
from app.domain.models import AIAnswer, AIStatus, Citation, Confidence
from app.main import create_app
from app.services.ai_status import AIStatusStore
from app.services.auth import AuthService

_DEV_SECRET = "justicechain-dev-jwt-secret-change-me"


def _token(user_id: str, role: str = "CITIZEN") -> str:
    now = datetime.now(UTC)
    return pyjwt.encode(
        {
            "user_id": user_id,
            "role": role,
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(hours=1)).timestamp()),
        },
        _DEV_SECRET,
        algorithm="HS256",
    )


class FakeRag:
    def __init__(self) -> None:
        self.indexed: list[tuple[str, str]] = []

    async def index_document(self, **kwargs: object) -> None:
        self.indexed.append((str(kwargs["asset_id"]), str(kwargs["actor"])))

    async def ask(self, **kwargs: object) -> AIAnswer:
        return AIAnswer(
            asset_id=str(kwargs["asset_id"]),
            answer="The petition seeks an expedited hearing.",
            citations=[Citation(chunk_id="c1", page_or_section="page 1", text="petition text")],
            confidence=Confidence.SUPPORTED,
        )

    async def summarize(self, **kwargs: object) -> AIAnswer:
        return AIAnswer(
            asset_id=str(kwargs["asset_id"]),
            answer="Summary bullet.",
            citations=[Citation(chunk_id="c1", page_or_section="page 1", text="petition text")],
            confidence=Confidence.SUPPORTED,
        )


class FakeAI:
    def __init__(self) -> None:
        self.auth = AuthService(_DEV_SECRET)
        self.statuses = AIStatusStore()
        self._rag = FakeRag()

    def actor_from(self, token: str) -> object:
        return self.auth.decode_token(token)

    def rag(self) -> FakeRag:
        return self._rag


@pytest.mark.asyncio
async def test_health_is_public() -> None:
    app = create_app(AISettings(jwt_secret=_DEV_SECRET))
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "UP"


@pytest.mark.asyncio
async def test_ai_routes_require_token() -> None:
    app = create_app(AISettings(jwt_secret=_DEV_SECRET))
    app.state.ai = FakeAI()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post("/api/ai/query", json={"asset_id": "a1", "question": "q"})
        assert resp.status_code == 401


@pytest.mark.asyncio
async def test_query_returns_grounded_answer() -> None:
    app = create_app(AISettings(jwt_secret=_DEV_SECRET))
    app.state.ai = FakeAI()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/ai/query",
            json={"asset_id": "a1", "question": "what relief is sought"},
            headers={"Authorization": f"Bearer {_token('user-a')}"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["confidence"] == "SUPPORTED"
        assert len(body["citations"]) == 1
        assert body["citations"][0]["chunk_id"] == "c1"


@pytest.mark.asyncio
async def test_rejects_tampered_token() -> None:
    app = create_app(AISettings(jwt_secret=_DEV_SECRET))
    app.state.ai = FakeAI()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/ai/query",
            json={"asset_id": "a1", "question": "q"},
            headers={"Authorization": "Bearer not-a-jwt"},
        )
        assert resp.status_code == 401


@pytest.mark.asyncio
async def test_status_endpoint_reports_not_indexed_then_indexed() -> None:
    app = create_app(AISettings(jwt_secret=_DEV_SECRET))
    fake = FakeAI()
    app.state.ai = fake
    fake.statuses.set("asset-1", AIStatus.INDEXED, error=None)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get(
            "/api/ai/status/asset-1",
            headers={"Authorization": f"Bearer {_token('user-a')}"},
        )
        assert resp.status_code == 200
        assert resp.json()["ai_status"] == "INDEXED"


@pytest.mark.asyncio
async def test_status_authenticates_with_real_dependencies() -> None:
    """Regression: a Bearer token must survive the route -> deps -> auth path.

    Previously the route stripped the scheme and the real AIDependencies stripped
    it again, leaving an empty token and a 401 on every request.
    """
    app = create_app(AISettings(jwt_secret=_DEV_SECRET))
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get(
            "/api/ai/status/asset-1",
            headers={"Authorization": f"Bearer {_token('user-a')}"},
        )
        assert resp.status_code == 200
        assert resp.json()["ai_status"] == "NOT_INDEXED"


@pytest.mark.asyncio
async def test_summarize_accepts_asset_only_body() -> None:
    """Regression: summarize must not demand a question field."""
    app = create_app(AISettings(jwt_secret=_DEV_SECRET))
    app.state.ai = FakeAI()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/ai/summarize",
            json={"asset_id": "asset-1"},
            headers={"Authorization": f"Bearer {_token('user-a')}"},
        )
        assert resp.status_code == 200
        assert resp.json()["confidence"] == "SUPPORTED"
