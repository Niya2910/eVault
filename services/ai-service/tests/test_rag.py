"""End-to-end tests for the retrieval, grounded QA, and summary pipeline."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt as pyjwt
import pytest

from app.domain.contracts import DocSupportError
from app.domain.exceptions import ForbiddenError
from app.domain.models import AIStatus, Confidence
from app.services.auth import Actor
from app.services.rag_service import ProviderNotReadyError
from tests.fakes import DEV_JWT_SECRET, FakeExtractor, FakeLLM, FakeVault, make_rag


def make_token(user_id: str, role: str = "CITIZEN") -> str:
    now = datetime.now(UTC)
    return pyjwt.encode(
        {
            "user_id": user_id,
            "role": role,
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(hours=1)).timestamp()),
        },
        DEV_JWT_SECRET,
        algorithm="HS256",
    )


def actor(user_id: str, role: str = "CITIZEN") -> Actor:
    return Actor(user_id=user_id, role=role)


@pytest.mark.asyncio
async def test_index_document_updates_status_to_indexed() -> None:
    vault = FakeVault()
    vault.add("asset-1", "text", b"the witness confirmed attendance at the hearing", "user-a")
    rag = make_rag(vault=vault, min_score=0.5)

    await rag.index_document(asset_id="asset-1", actor=actor("user-a"), bearer=make_token("user-a"))

    record = rag.status_store().get("asset-1")
    assert record.status == AIStatus.INDEXED
    assert record.error is None


@pytest.mark.asyncio
async def test_index_unsupported_mime_fails_open() -> None:
    vault = FakeVault()
    vault.add("asset-9", "image/png", b"not text", "user-a")

    def strict_extractor_factory(mime: str):
        if mime == "image/png":
            raise DocSupportError("This file type is not supported for AI intelligence.")
        return FakeExtractor()

    rag = make_rag(
        vault=vault,
        min_score=0.5,
        extractor_factory=strict_extractor_factory,
    )

    with pytest.raises(DocSupportError):
        await rag.index_document(
            asset_id="asset-9", actor=actor("user-a"), bearer=make_token("user-a")
        )
    assert rag.status_store().get("asset-9").status == AIStatus.INDEX_FAILED


@pytest.mark.asyncio
async def test_ask_on_unindexed_document_raises_ready_error() -> None:
    vault = FakeVault()
    vault.add("asset-1", "text", b"some content", "user-a")
    rag = make_rag(vault=vault, min_score=0.5)

    with pytest.raises(ProviderNotReadyError):
        await rag.ask(
            asset_id="asset-1",
            question="anything",
            actor=actor("user-a"),
            bearer=make_token("user-a"),
        )


@pytest.mark.asyncio
async def test_ask_returns_grounded_answer_with_citation() -> None:
    chunk_text = "the petitioner requests an expedited hearing due to irreparable harm"
    vault = FakeVault()
    vault.add("asset-1", "text", chunk_text.encode(), "user-a")
    rag = make_rag(vault=vault, min_score=0.5)
    await rag.index_document(asset_id="asset-1", actor=actor("user-a"), bearer=make_token("user-a"))

    answer = await rag.ask(
        asset_id="asset-1",
        question="what is the petitioner requesting",
        actor=actor("user-a"),
        bearer=make_token("user-a"),
    )
    assert answer.confidence == Confidence.SUPPORTED
    assert len(answer.citations) == 1
    assert answer.citations[0].page_or_section == "page 1"
    assert answer.citations[0].text == chunk_text
    assert "SUPPORTED_ANSWER" in answer.answer


@pytest.mark.asyncio
async def test_answer_is_limited_to_the_own_asset() -> None:
    shared_text = "this phrase appears in both documents"
    vault = FakeVault()
    vault.add("own-1", "text", shared_text.encode(), "user-a")
    vault.add("foreign", "text", shared_text.encode(), "user-b")
    rag = make_rag(vault=vault, min_score=0.5)
    await rag.index_document(asset_id="own-1", actor=actor("user-a"), bearer=make_token("user-a"))

    answer = await rag.ask(
        asset_id="own-1",
        question=shared_text,
        actor=actor("user-a"),
        bearer=make_token("user-a"),
    )
    assert answer.confidence == Confidence.SUPPORTED
    assert len(answer.citations) == 1


@pytest.mark.asyncio
async def test_ask_without_matching_evidence_is_refused() -> None:
    vault = FakeVault()
    vault.add("asset-1", "text", b"lease termination clauses", "user-a")
    rag = make_rag(vault=vault, llm=FakeLLM(reply="INSUFFICIENT_EVIDENCE"), min_score=0.5)
    await rag.index_document(asset_id="asset-1", actor=actor("user-a"), bearer=make_token("user-a"))

    answer = await rag.ask(
        asset_id="asset-1",
        question="what is the indemnification ceiling",
        actor=actor("user-a"),
        bearer=make_token("user-a"),
    )
    assert answer.confidence == Confidence.INSUFFICIENT_EVIDENCE
    assert answer.citations == []


@pytest.mark.asyncio
async def test_summarize_is_grounded_in_chunks() -> None:
    vault = FakeVault()
    vault.add("asset-1", "text", b"partnership dissolution notice for the tribunal", "user-a")
    rag = make_rag(vault=vault, min_score=0.5)
    await rag.index_document(asset_id="asset-1", actor=actor("user-a"), bearer=make_token("user-a"))

    summary = await rag.summarize(
        asset_id="asset-1", actor=actor("user-a"), bearer=make_token("user-a")
    )
    assert summary.confidence == Confidence.SUPPORTED
    assert len(summary.citations) >= 1


@pytest.mark.asyncio
async def test_citizen_cannot_index_others_document() -> None:
    vault = FakeVault()
    vault.add("asset-1", "text", b"private settlement figures", "user-b")
    rag = make_rag(vault=vault, min_score=0.5)

    with pytest.raises(ForbiddenError):
        await rag.index_document(
            asset_id="asset-1", actor=actor("user-a"), bearer=make_token("user-a")
        )


@pytest.mark.asyncio
async def test_citizen_can_index_their_own_document() -> None:
    vault = FakeVault()
    vault.add("asset-1", "text", b"self owned exhibits", "user-a")
    rag = make_rag(vault=vault, min_score=0.5)
    await rag.index_document(asset_id="asset-1", actor=actor("user-a"), bearer=make_token("user-a"))
    assert rag.status_store().get("asset-1").status == AIStatus.INDEXED


@pytest.mark.asyncio
async def test_staff_can_index_any_document() -> None:
    vault = FakeVault()
    vault.add("asset-1", "text", b"judicial filings", "user-b")
    rag = make_rag(vault=vault, min_score=0.5)
    await rag.index_document(
        asset_id="asset-1", actor=actor("judge-9", "JUDGE"), bearer=make_token("judge-9", "JUDGE")
    )
    assert rag.status_store().get("asset-1").status == AIStatus.INDEXED


@pytest.mark.asyncio
async def test_authz_precedes_idempotent_indexing_short_circuit() -> None:
    """Security: an unauthorized citizen cannot learn/observe that a foreign
    asset is currently being indexed (the idempotency shortcut must not run
    before the ownership check)."""
    vault = FakeVault()
    vault.add("asset-1", "text", b"private settlement figures", "user-b")
    rag = make_rag(vault=vault, min_score=0.5)
    rag.status_store().set("asset-1", AIStatus.INDEXING)

    with pytest.raises(ForbiddenError):
        await rag.index_document(
            asset_id="asset-1", actor=actor("user-a"), bearer=make_token("user-a")
        )
