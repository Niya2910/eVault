"""Request-scoped wiring for the FastAPI layer.

Providers are built lazily so the service can boot (and answer health/status)
even when an AI provider is not yet configured. The first request that actually
needs embeddings or an LLM surfaces a ProviderNotConfiguredError.
"""

from __future__ import annotations

from fastapi import Request

from app.config.settings import AISettings
from app.domain.contracts import (
    EmbeddingProvider,
    LLMChatProvider,
    VectorStoreProvider,
)
from app.domain.exceptions import AIDependencyError, AssetNotFoundError, ForbiddenError
from app.infrastructure.extractors.factory import get_document_text_extractor
from app.infrastructure.factory import EmbeddingFactory, LLMFactory, VectorStoreFactory
from app.services.ai_status import AIStatusStore
from app.services.auth import Actor, AuthService
from app.services.rag_service import RagDeps, RagService
from app.services.vault_client import VaultApiClient

__all__ = ["AIDependencies", "get_ai"]


class AIDependencies:
    def __init__(self, settings: AISettings) -> None:
        self.settings = settings
        self.auth = AuthService(settings.jwt_secret)
        self.statuses = AIStatusStore()
        self.vault = VaultApiClient(
            base_url=settings.vault_service_url,
            timeout_seconds=settings.request_timeout_seconds,
        )
        self._embedding: EmbeddingProvider | None = None
        self._llm: LLMChatProvider | None = None
        self._vector: VectorStoreProvider | None = None
        self._rag: RagService | None = None

    @property
    def embedding(self) -> EmbeddingProvider:
        if self._embedding is None:
            self._embedding = EmbeddingFactory.build(self.settings)
        return self._embedding

    @property
    def llm(self) -> LLMChatProvider:
        if self._llm is None:
            self._llm = LLMFactory.build(self.settings)
        return self._llm

    @property
    def vector_store(self) -> VectorStoreProvider:
        if self._vector is None:
            self._vector = VectorStoreFactory.build(self.settings)
        return self._vector

    def rag(self) -> RagService:
        if self._rag is None:
            deps = RagDeps(
                vault=self.vault,
                status_store=self.statuses,
                vector_store=self.vector_store,
                embedding=self.embedding,
                llm=self.llm,
                extractor_factory=get_document_text_extractor,
                auth=self.auth,
                chunk_size=self.settings.chunk_size,
                chunk_overlap=self.settings.chunk_overlap,
                top_k=self.settings.top_k,
                min_score=self.settings.similarity_threshold,
            )
            self._rag = RagService(deps)
        return self._rag

    async def can_access(self, asset_id: str, actor: Actor, bearer: str) -> bool:
        """Ownership gate for the look-aside status registers.

        Avoids constructing the full RAG pipeline (embedding/LLM/vector providers)
        which may be unconfigured; uses only auth + vault metadata so the status
        endpoints stay available and deny cross-tenant reads.
        """
        if self.auth.is_staff(actor.role):
            return True
        try:
            metadata = await self.vault.get_asset_metadata(asset_id, bearer)
            owner_id = str(metadata.get("owner_id") or "")
            await self.auth.require_asset_access(actor, owner_id)
            return True
        except (ForbiddenError, AssetNotFoundError, AIDependencyError):
            return False

    def actor_from(self, token: str) -> Actor:
        return self.auth.decode_token(token)


def get_ai(request: Request) -> AIDependencies:
    """Return the single app-scoped dependency bundle (statuses persist)."""
    dependencies = getattr(request.app.state, "ai", None)
    if dependencies is None:
        dependencies = AIDependencies(request.app.state.settings)
        request.app.state.ai = dependencies
    return dependencies
