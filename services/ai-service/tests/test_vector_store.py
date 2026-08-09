"""Tests for the in-memory and Qdrant vector stores + similarity metrics."""

from __future__ import annotations

import os

import pytest

from app.domain.contracts import VectorPoint
from app.infrastructure.embeddings import DeterministicHashProvider
from app.infrastructure.vector_store import InMemoryVectorStore, QdrantVectorStore

QDRANT_URL = os.getenv("QDRANT_URL", "")


async def make_point(text: str, *, asset_id: str = "a1") -> VectorPoint:
    embedding = await DeterministicHashProvider().embed(text)
    return VectorPoint.new(
        asset_id=asset_id, page_or_section="page 1", text=text, embedding=embedding
    )


@pytest.mark.asyncio
async def test_in_memory_upsert_and_search_ranking() -> None:
    store = InMemoryVectorStore()
    await store.upsert(await make_point("the petitioner claims custody"))
    await store.upsert(await make_point("unrelated cooking steps"))
    query = await DeterministicHashProvider().embed("custody claims petition")
    hits = await store.search(embedding=query, asset_id="a1", top_k=5)
    assert len(hits) == 2
    assert hits[0].point.text == "the petitioner claims custody"
    assert hits[0].score > hits[1].score


@pytest.mark.asyncio
async def test_in_memory_honors_min_score() -> None:
    store = InMemoryVectorStore()
    await store.upsert(await make_point("blueprints for a bridge"))
    await store.upsert(await make_point("spaceship orange juice"))
    query = await DeterministicHashProvider().embed("blueprints for a bridge")
    hits = await store.search(embedding=query, asset_id="a1", top_k=5, min_score=0.999)
    assert len(hits) == 1
    assert hits[0].point.text == "blueprints for a bridge"


@pytest.mark.asyncio
async def test_in_memory_delete_asset_removes_points() -> None:
    store = InMemoryVectorStore()
    await store.upsert(await make_point("alpha text"))
    await store.upsert(await make_point("beta text"))
    await store.delete_asset("a1")
    hits = await store.search(
        embedding=await DeterministicHashProvider().embed("alpha"), asset_id="a1", top_k=5
    )
    assert hits == []


@pytest.mark.asyncio
async def test_qdrant_store_when_reachable() -> None:
    if not QDRANT_URL:
        pytest.skip("QDRANT_URL not set; skipping live Qdrant test")
    store = QdrantVectorStore(
        url=QDRANT_URL, collection="test_legal_docs", dimensions=64, timeout_seconds=10
    )
    point = await make_point("service of process confirmed", asset_id="zoom-test")
    await store.upsert(point)
    query: list[float] = await DeterministicHashProvider().embed("service of process confirmed")
    hits = await store.search(embedding=query, asset_id="zoom-test", top_k=3)
    assert hits and hits[0].point.text == "service of process confirmed"
    await store.delete_asset("zoom-test")
