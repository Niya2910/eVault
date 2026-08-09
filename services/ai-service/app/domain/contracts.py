"""Ports (provider contracts) and their shared data types.

The Mission-004 slice never claims that retrieval or generation acts like a
real intelligence system unless a real provider is configured (OpenAI + Qdrant).
When the required provider is absent the factory raises an explicit
AI provider-not-configured error, it never silently invents an answer.
"""

from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod
from dataclasses import dataclass

__all__ = [
    "DocSupportError",
    "DocumentTextExtractor",
    "EmbeddingProvider",
    "LLMChatProvider",
    "SourceChunk",
    "VectorPoint",
    "VectorPointHit",
    "VectorStoreProvider",
]


@dataclass(frozen=True, slots=True)
class SourceChunk:
    """One logical source unit pulled out of a document (a page, a section)."""

    source: str
    page_or_section: str
    text: str


@dataclass(frozen=True, slots=True)
class VectorPoint:
    chunk_id: str
    asset_id: str
    page_or_section: str
    text: str
    embedding: list[float]

    @staticmethod
    def new(
        *, asset_id: str, page_or_section: str, text: str, embedding: list[float]
    ) -> VectorPoint:
        digest = hashlib.sha256(f"{asset_id}:{page_or_section}:{text}".encode()).hexdigest()
        return VectorPoint(
            chunk_id=digest,
            asset_id=asset_id,
            page_or_section=page_or_section,
            text=text,
            embedding=embedding,
        )


@dataclass(frozen=True, slots=True)
class VectorPointHit:
    point: VectorPoint
    score: float


class DocumentTextExtractor(ABC):
    """Port for turning raw document bytes into SourceChunk units."""

    @abstractmethod
    def extract(self, *, asset_id: str, mime_type: str, bytes_: bytes) -> list[SourceChunk]:
        raise NotImplementedError


class EmbeddingProvider(ABC):
    @abstractmethod
    async def embed(self, text: str) -> list[float]:
        raise NotImplementedError

    @abstractmethod
    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError


class LLMChatProvider(ABC):
    @abstractmethod
    async def complete(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 700,
    ) -> str:
        raise NotImplementedError


class VectorStoreProvider(ABC):
    """Persistent store of indexed chunks with upsert + similarity search."""

    @abstractmethod
    async def upsert(self, point: VectorPoint) -> None:
        raise NotImplementedError

    @abstractmethod
    async def search(
        self,
        *,
        embedding: list[float],
        asset_id: str,
        top_k: int,
        min_score: float = -1.0,
    ) -> list[VectorPointHit]:
        raise NotImplementedError

    @abstractmethod
    async def delete_asset(self, asset_id: str) -> None:
        raise NotImplementedError


class DocSupportError(Exception):
    pass
