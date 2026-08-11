"""Tests for the Blockchain Service ledger API routes."""

from httpx import ASGITransport, AsyncClient

from app.dependencies import ledger as deps
from app.infrastructure.demo_ledger import DemoLedgerAdapter
from app.main import app


async def _client() -> AsyncClient:
    transport = ASGITransport(app=app)
    return AsyncClient(transport=transport, base_url="http://test")


async def test_register_record_201() -> None:
    async with await _client() as client:
        response = await client.post(
            "/ledger/records",
            json={
                "asset_id": "asset-1",
                "content_hash": "abc123",
                "owner_id": "judge-1",
                "asset_version": 1,
            },
        )
    assert response.status_code == 201
    body = response.json()
    assert body["asset_id"] == "asset-1"
    assert body["content_hash"] == "abc123"
    assert body["status"] == "COMMITTED"
    assert body["transaction_id"].startswith("txn-")


async def test_get_record_200() -> None:
    async with await _client() as client:
        await client.post(
            "/ledger/records",
            json={"asset_id": "a1", "content_hash": "h1", "owner_id": "o", "asset_version": 1},
        )
        response = await client.get("/ledger/records/a1")
        assert response.status_code == 200
        assert response.json()["content_hash"] == "h1"
        response = await client.get("/ledger/records/missing")
        assert response.status_code == 404


async def test_verify_record_200() -> None:
    async with await _client() as client:
        await client.post(
            "/ledger/records",
            json={"asset_id": "a1", "content_hash": "right", "owner_id": "o", "asset_version": 1},
        )
        ok = await client.post("/ledger/records/a1/verify", json={"content_hash": "right"})
        assert ok.status_code == 200
        assert ok.json()["verified"] is True
        bad = await client.post("/ledger/records/a1/verify", json={"content_hash": "wrong"})
        assert bad.status_code == 200
        assert bad.json()["verified"] is False
        missing = await client.post("/ledger/records/nope/verify", json={"content_hash": "x"})
        assert missing.status_code == 404


async def test_ledger_adapter_shared_through_di() -> None:
    adapter = deps.get_demo_ledger()
    assert adapter.count() >= 0
    assert isinstance(adapter, DemoLedgerAdapter)


async def test_register_access_key_anchor_201() -> None:
    async with await _client() as client:
        response = await client.post(
            "/ledger/access-keys",
            json={
                "asset_id": "asset-9",
                "key_digest": "d3adbeef",
                "actor_user_id": "judge-1",
            },
        )
    assert response.status_code == 201
    body = response.json()
    assert body["asset_id"] == "asset-9"
    assert body["key_digest"] == "d3adbeef"
    assert body["actor_user_id"] == "judge-1"
    assert body["status"] == "COMMITTED"
    assert body["transaction_id"].startswith("ak-")


async def test_get_access_key_anchor_200_and_404() -> None:
    async with await _client() as client:
        await client.post(
            "/ledger/access-keys",
            json={
                "asset_id": "asset-10",
                "key_digest": "feedface",
                "actor_user_id": "judge-2",
            },
        )
        ok = await client.get("/ledger/access-keys/asset-10")
        assert ok.status_code == 200
        assert ok.json()["key_digest"] == "feedface"
        missing = await client.get("/ledger/access-keys/missing")
        assert missing.status_code == 404
