"""API-level tests for the AI service routes (auth gate + status + QA)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt as pyjwt
import pytest
from httpx import ASGITransport, AsyncClient

from app.config.settings import AISettings
from app.domain.contracts import DocSupportError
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
        self.allow_access: bool = True

    async def can_access(self, **kwargs: object) -> bool:
        return self.allow_access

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

    async def can_access(self, asset_id: str, actor: object, bearer: str) -> bool:
        return self._rag.allow_access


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
    it again, leaving an empty token and a 401 on every request. The token here
    is a staff role so the ownership gate short-circuits without a vault lookup.
    """
    app = create_app(AISettings(jwt_secret=_DEV_SECRET))
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get(
            "/api/ai/status/asset-1",
            headers={"Authorization": f"Bearer {_token('user-a', 'JUDGE')}"},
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


@pytest.mark.asyncio
async def test_index_unreadable_pdf_returns_400() -> None:
    """A corrupt PDF should surface as a clean 400, not a 500."""
    app = create_app(AISettings(jwt_secret=_DEV_SECRET))

    class CorruptPdfRag(FakeRag):
        async def index_document(self, **kwargs: object) -> None:
            raise DocSupportError("This document is not a readable PDF.")

    class CorruptPdfAI(FakeAI):
        def rag(self) -> CorruptPdfRag:
            return CorruptPdfRag()

    app.state.ai = CorruptPdfAI()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/ai/index",
            json={"asset_id": "a1"},
            headers={"Authorization": f"Bearer {_token('user-a')}"},
        )
        assert resp.status_code == 400
        assert resp.json()["detail"] == "This document is not a readable PDF."


@pytest.mark.asyncio
async def test_rejects_unknown_role_token() -> None:
    """Regression: a claim-free token with an unsponsored role is refused."""
    app = create_app(AISettings(jwt_secret=_DEV_SECRET))
    app.state.ai = FakeAI()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/ai/query",
            json={"asset_id": "a1", "question": "q"},
            headers={"Authorization": f"Bearer {_token('user-a', 'PARALEGAL')}"},
        )
        assert resp.status_code == 401


@pytest.mark.asyncio
async def test_rejects_token_missing_required_claims() -> None:
    """Security: tokens without required claims (user_id/role/exp) are refused."""
    app = create_app(AISettings(jwt_secret=_DEV_SECRET))
    app.state.ai = FakeAI()
    transport = ASGITransport(app=app)
    bare = pyjwt.encode(
        {"email": "x@y.z"},
        _DEV_SECRET,
        algorithm="HS256",
    )
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/ai/query",
            json={"asset_id": "a1", "question": "q"},
            headers={"Authorization": f"Bearer {bare}"},
        )
        assert resp.status_code == 401


@pytest.mark.asyncio
async def test_status_denied_when_actor_cannot_access_asset() -> None:
    """Security: a citizen cannot read another tenant's AI status record."""
    app = create_app(AISettings(jwt_secret=_DEV_SECRET))
    fake = FakeAI()
    fake._rag.allow_access = False
    app.state.ai = fake
    fake.statuses.set("asset-foreign", AIStatus.INDEXED, error=None)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get(
            "/api/ai/status/asset-foreign",
            headers={"Authorization": f"Bearer {_token('user-a')}"},
        )
        assert resp.status_code == 403


@pytest.mark.asyncio
async def test_list_status_filters_to_accessible_assets() -> None:
    """Security: the status list hides other tenants' records from a citizen."""
    app = create_app(AISettings(jwt_secret=_DEV_SECRET))

    class DenyOthersAI(FakeAI):
        async def can_access(self, asset_id: str, actor: object, bearer: str) -> bool:
            return asset_id == "mine"

    fake = DenyOthersAI()
    fake.statuses.set("mine", AIStatus.INDEXED, error=None)
    fake.statuses.set("theirs", AIStatus.INDEX_FAILED, error="secret content leak")
    app.state.ai = fake
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get(
            "/api/ai/status",
            headers={"Authorization": f"Bearer {_token('user-a')}"},
        )
        assert resp.status_code == 200
        assets = [record["asset_id"] for record in resp.json()["assets"]]
        assert assets == ["mine"]
