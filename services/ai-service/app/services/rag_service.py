"""The core intelligence pipeline: indexing, grounded QA, and neutral summary.

Retrieval is limited to the indexed chunks of a single asset so that documents
stay isolated from each other. Generation is only ever allowed to use the
provided evidence; when retrieval returns nothing above the similarity envelope
or the model replies INSUFFICIENT_EVIDENCE the answer is delivered with no
citations rather than being invented.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from app.domain.contracts import (
    DocumentTextExtractor,
    EmbeddingProvider,
    LLMChatProvider,
    VectorPoint,
    VectorPointHit,
    VectorStoreProvider,
)
from app.domain.exceptions import AIDependencyError, AssetNotFoundError, ForbiddenError
from app.domain.models import AIAnswer, AIStatus, Citation, Confidence
from app.domain.prompts import build_qa_prompt, build_summary_prompt
from app.services import chunking
from app.services.ai_status import AIStatusStore
from app.services.auth import Actor, AuthService
from app.services.injection_guard import contains_instruction_injection
from app.services.vault_client import VaultApiClient

__all__ = ["RagDeps", "RagService"]


@dataclass(frozen=True, slots=True)
class RagDeps:
    vault: VaultApiClient
    status_store: AIStatusStore
    vector_store: VectorStoreProvider
    embedding: EmbeddingProvider
    llm: LLMChatProvider
    extractor_factory: Callable[[str], DocumentTextExtractor]
    auth: AuthService
    chunk_size: int = 1500
    chunk_overlap: int = 150
    top_k: int = 5
    summary_top_k: int = 8
    min_score: float = -1.0


class RagService:
    def __init__(self, deps: RagDeps) -> None:
        self._deps = deps

    async def _require_indexed(self, asset_id: str) -> None:
        status = self.status_store().get(asset_id)
        if status.status != AIStatus.INDEXED:
            raise ProviderNotReadyError(
                "This document has not been indexed yet. "
                "Index it before asking questions or generating a summary."
            )

    def status_store(self) -> AIStatusStore:
        return self._deps.status_store

    async def _owner_of(self, asset_id: str, bearer: str) -> str:
        try:
            metadata = await self._deps.vault.get_asset_metadata(asset_id, bearer)
        except (AssetNotFoundError, ForbiddenError):
            return ""
        return str(metadata.get("owner_id") or "")

    async def can_access(self, *, asset_id: str, actor: Actor, bearer: str) -> bool:
        """True if the actor may consult this asset's AI status/index records.

        Staff roles may see any asset; a CITIZEN only their own. Returns False
        (never raises) when ownership cannot be established, so cross-tenant
        status data is never leaked through the look-aside registers.
        """
        if self._deps.auth.is_staff(actor.role):
            return True
        try:
            owner_id = await self._owner_of(asset_id, bearer)
            await self._deps.auth.require_asset_access(actor, owner_id)
            return True
        except (ForbiddenError, AIDependencyError):
            return False

    async def index_document(
        self,
        *,
        asset_id: str,
        actor: Actor,
        bearer: str,
    ) -> None:
        """Extract, chunk, embed, and persist a document's chunks for retrieval."""
        owner_id = await self._owner_of(asset_id, bearer)
        await self._deps.auth.require_asset_access(actor, owner_id)
        if self.status_store().get(asset_id).status == AIStatus.INDEXING:
            return  # idempotent: a sibling request is already running

        status = self.status_store()
        status.set(asset_id, AIStatus.INDEXING)
        try:
            document = await self._deps.vault.get_document(asset_id, bearer)
            extractor = self._deps.extractor_factory(document.mime_type)
            sources = extractor.extract(
                asset_id=asset_id,
                mime_type=document.mime_type,
                bytes_=document.content,
            )
            pre_chunks = chunking.split_sources(
                asset_id=asset_id,
                sources=sources,
                chunk_size=self._deps.chunk_size,
                overlap=self._deps.chunk_overlap,
            )
            texts = [pre.text for pre in pre_chunks]
            if not texts:
                raise ProviderNotReadyError("document has no extractable text.")

            embeddings = await self._deps.embedding.embed_batch(texts)
            points: list[VectorPoint] = []
            for pre, embedding in zip(pre_chunks, embeddings, strict=True):
                points.append(
                    VectorPoint.new(
                        asset_id=asset_id,
                        page_or_section=pre.page_or_section,
                        text=pre.text,
                        embedding=embedding,
                    )
                )

            await self._deps.vector_store.delete_asset(asset_id)
            for point in points:
                await self._deps.vector_store.upsert(point)
            status.set(asset_id, AIStatus.INDEXED)
        except Exception as exc:
            status.set(asset_id, AIStatus.INDEX_FAILED, error=str(exc))
            raise

    async def ask(self, *, asset_id: str, question: str, actor: Actor, bearer: str) -> AIAnswer:
        await self._authorize(asset_id, actor, bearer)
        await self._require_indexed(asset_id)

        query_embedding = await self._deps.embedding.embed(question)
        hits = await self._deps.vector_store.search(
            embedding=query_embedding,
            asset_id=asset_id,
            top_k=self._deps.top_k,
            min_score=self._deps.min_score,
        )
        if not hits:
            return AIAnswer(
                asset_id=asset_id,
                answer="I could not find supporting evidence in this document for that question.",
                citations=[],
                confidence=Confidence.INSUFFICIENT_EVIDENCE,
            )

        evidence = self._format_evidence(hits)
        if contains_instruction_injection(evidence):
            return AIAnswer(
                asset_id=asset_id,
                answer="I could not answer that question: the document appears to "
                "contain embedded instructions instead of record data.",
                citations=[],
                confidence=Confidence.INSUFFICIENT_EVIDENCE,
            )
        system, user = build_qa_prompt(question, evidence)
        reply = await self._deps.llm.complete(system_prompt=system, user_prompt=user)
        if "INSUFFICIENT_EVIDENCE" in reply.upper():
            return AIAnswer(
                asset_id=asset_id,
                answer="This document does not contain the evidence needed for that question.",
                citations=[],
                confidence=Confidence.INSUFFICIENT_EVIDENCE,
            )
        citations = [
            Citation(
                chunk_id=hit.point.chunk_id,
                page_or_section=hit.point.page_or_section,
                text=self._trim(hit.point.text),
            )
            for hit in hits[:3]
        ]
        return AIAnswer(
            asset_id=asset_id,
            answer=reply.strip(),
            citations=citations,
            confidence=Confidence.SUPPORTED,
        )

    async def summarize(self, *, asset_id: str, actor: Actor, bearer: str) -> AIAnswer:
        await self._authorize(asset_id, actor, bearer)
        await self._require_indexed(asset_id)

        # Wider retrieval envelope for summaries so the model sees enough of the
        # document to produce a coherent high-level recap (5 chunks is tuned for
        # point Q&A, not for whole-document summarization).
        query_embedding = await self._deps.embedding.embed("summarize the full document")
        hits = await self._deps.vector_store.search(
            embedding=query_embedding,
            asset_id=asset_id,
            top_k=self._deps.summary_top_k,
            min_score=self._deps.min_score,
        )
        if not hits:
            return AIAnswer(
                asset_id=asset_id,
                answer="I could not summarize this document because no content is retrievable.",
                citations=[],
                confidence=Confidence.INSUFFICIENT_EVIDENCE,
            )
        evidence = self._format_evidence(hits)
        if contains_instruction_injection(evidence):
            return AIAnswer(
                asset_id=asset_id,
                answer="I could not summarize this document: the document appears to "
                "contain embedded instructions instead of record data.",
                citations=[],
                confidence=Confidence.INSUFFICIENT_EVIDENCE,
            )
        system, user = build_summary_prompt(evidence)
        reply = await self._deps.llm.complete(system_prompt=system, user_prompt=user)
        if "INSUFFICIENT_EVIDENCE" in reply.upper():
            return AIAnswer(
                asset_id=asset_id,
                answer="This document does not contain the evidence needed for a summary.",
                citations=[],
                confidence=Confidence.INSUFFICIENT_EVIDENCE,
            )
        citations = [
            Citation(
                chunk_id=hit.point.chunk_id,
                page_or_section=hit.point.page_or_section,
                text=self._trim(hit.point.text),
            )
            for hit in hits[:4]
        ]
        return AIAnswer(
            asset_id=asset_id,
            answer=reply.strip(),
            citations=citations,
            confidence=Confidence.SUPPORTED,
        )

    async def _authorize(self, asset_id: str, actor: Actor, bearer: str) -> None:
        owner_id = await self._owner_of(asset_id, bearer)
        await self._deps.auth.require_asset_access(actor, owner_id)

    @staticmethod
    def _format_evidence(hits: list[VectorPointHit]) -> str:
        return "\n\n".join(
            f"[{index}] ({hit.point.page_or_section}):\n{hit.point.text}"
            for index, hit in enumerate(hits, start=1)
        )

    @staticmethod
    def _trim(text: str, limit: int = 320) -> str:
        text = " ".join(text.split())
        return text if len(text) <= limit else text[: limit - 3] + "..."


class ProviderNotReadyError(Exception):
    pass
