"""Shared test doubles for the AI service test-suite.

These implement the provider ports (embedding, chat, storage, extraction,
vault access) with deterministic in-process behavior so tests never touch a
network, a real model, or a real vector database.
"""

from __future__ import annotations

from collections.abc import Callable

from app.domain.contracts import (
    DocumentTextExtractor,
    EmbeddingProvider,
    LLMChatProvider,
    SourceChunk,
    VectorStoreProvider,
)
from app.domain.exceptions import AssetNotFoundError
from app.infrastructure.embeddings import DeterministicHashProvider
from app.infrastructure.vector_store import InMemoryVectorStore
from app.services.ai_status import AIStatusStore
from app.services.auth import AuthService
from app.services.rag_service import RagDeps, RagService
from app.services.vault_client import VaultDocument

DEV_JWT_SECRET = "justicechain-dev-jwt-secret-change-me"


class FakeVault:
    """In-memory stand-in for the vault API client."""

    def __init__(self) -> None:
        self.assets: dict[str, VaultDocument] = {}

    def add(self, asset_id: str, mime_type: str, content: bytes, owner_id: str) -> None:
        self.assets[asset_id] = VaultDocument(
            mime_type=mime_type, content=content, owner_id=owner_id
        )

    async def get_asset_metadata(self, asset_id: str, bearer: str) -> dict[str, object]:
        document = self.assets.get(asset_id)
        if document is None:
            raise AssetNotFoundError(asset_id)
        return {"asset_id": asset_id, "owner_id": document.owner_id or ""}

    async def get_document(self, asset_id: str, bearer: str) -> VaultDocument:
        document = self.assets.get(asset_id)
        if document is None:
            raise AssetNotFoundError(asset_id)
        return document


class FakeExtractor(DocumentTextExtractor):
    """Text extractor that splits fake documents on the ---PAGE--- separator."""

    def extract(self, *, asset_id: str, mime_type: str, bytes_: bytes) -> list[SourceChunk]:
        text = bytes_.decode("utf-8")
        sources: list[SourceChunk] = []
        for index, page in enumerate(text.split("---PAGE---"), start=1):
            stripped = page.strip()
            if stripped:
                sources.append(
                    SourceChunk(source="txt", page_or_section=f"page {index}", text=stripped)
                )
        return sources


class FakeLLM(LLMChatProvider):
    """Chat provider that records calls and returns a configurable reply."""

    def __init__(self, *, reply: str = "SUPPORTED_ANSWER") -> None:
        self.reply = reply
        self.calls: list[tuple[str, str]] = []

    async def complete(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 700,
    ) -> str:
        self.calls.append((system_prompt, user_prompt))
        return self.reply


class FakeEmbedding(DeterministicHashProvider):
    pass


def make_rag(
    *,
    vault: FakeVault,
    llm: FakeLLM | None = None,
    embedding: EmbeddingProvider | None = None,
    store: VectorStoreProvider | None = None,
    min_score: float = -1.0,
    extractor_factory: Callable[[str], DocumentTextExtractor] | None = None,
) -> RagService:
    factory: Callable[[str], DocumentTextExtractor] = extractor_factory or (
        lambda _mime: FakeExtractor()
    )
    return RagService(
        RagDeps(
            vault=vault,
            status_store=AIStatusStore(),
            vector_store=store or InMemoryVectorStore(),
            embedding=embedding or FakeEmbedding(),
            llm=llm or FakeLLM(),
            extractor_factory=factory,
            auth=AuthService(DEV_JWT_SECRET),
            chunk_size=64,
            chunk_overlap=8,
            top_k=3,
            min_score=min_score,
        )
    )
