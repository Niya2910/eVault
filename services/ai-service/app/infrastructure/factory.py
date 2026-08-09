"""Provider assembly.

This is the single place Mission-004 decides which real provider backs each
port. Production choices (OpenAI, Qdrant) require their configuration to be
present in the environment; otherwise a readable ProviderNotConfiguredError is
raised instead of a silent placeholder.
"""

from __future__ import annotations

from app.config.settings import AISettings
from app.domain.contracts import (
    EmbeddingProvider,
    LLMChatProvider,
    VectorStoreProvider,
)
from app.domain.exceptions import ProviderNotConfiguredError
from app.infrastructure.embeddings import (
    DeterministicHashProvider,
    OllamaEmbeddingProvider,
    OpenAIEmbeddingProvider,
)
from app.infrastructure.llm import OllamaLLMProvider, OpenAILLMChatProvider
from app.infrastructure.vector_store import InMemoryVectorStore, QdrantVectorStore

__all__ = [
    "EmbeddingFactory",
    "LLMFactory",
    "VectorStoreFactory",
]


class EmbeddingFactory:
    @staticmethod
    def build(settings: AISettings) -> EmbeddingProvider:
        provider = (settings.embedding_provider or "openai").strip().lower()
        if provider == "deterministic":
            return DeterministicHashProvider()
        if provider == "ollama":
            if not settings.ollama_base_url or not settings.openai_embedding_model:
                raise ProviderNotConfiguredError(
                    "No Ollama embedding provider configured. Set AI_EMBEDDING_PROVIDER=ollama, "
                    "AI_EMBEDDING_MODEL (e.g. nomic-embed-text) and OLLAMA_BASE_URL."
                )
            return OllamaEmbeddingProvider(
                base_url=settings.ollama_base_url,
                model=settings.openai_embedding_model,
                dimensions=settings.embedding_dimensions,
                timeout_seconds=settings.request_timeout_seconds,
            )
        if provider in {"openai", ""}:
            if settings.embedding_configured:
                return OpenAIEmbeddingProvider(
                    api_key=settings.openai_api_key,
                    model=settings.openai_embedding_model,
                    base_url=settings.openai_base_url or None,
                    timeout_seconds=settings.request_timeout_seconds,
                )
            raise ProviderNotConfiguredError(
                "No embedding provider is configured. Set AI_EMBEDDING_PROVIDER "
                "and AI_EMBEDDING_MODEL (plus OPENAI_API_KEY) to enable real semantic search."
            )
        raise ProviderNotConfiguredError(f"Unknown embedding provider: {provider}")


class LLMFactory:
    @staticmethod
    def build(settings: AISettings) -> LLMChatProvider:
        provider = (settings.llm_provider or "openai").strip().lower()
        if provider == "ollama":
            if not settings.ollama_base_url or not settings.openai_llm_model:
                raise ProviderNotConfiguredError(
                    "No Ollama LLM provider configured. Set AI_LLM_PROVIDER=ollama, "
                    "AI_LLM_MODEL (e.g. qwen2.5:3b) and OLLAMA_BASE_URL."
                )
            return OllamaLLMProvider(
                base_url=settings.ollama_base_url,
                model=settings.openai_llm_model,
                timeout_seconds=settings.request_timeout_seconds,
            )
        if provider == "openai" and settings.llm_configured:
            return OpenAILLMChatProvider(
                api_key=settings.openai_api_key,
                model=settings.openai_llm_model,
                base_url=settings.openai_base_url or None,
                timeout_seconds=settings.request_timeout_seconds,
            )
        raise ProviderNotConfiguredError(
            "No LLM provider is configured. Set AI_LLM_MODEL (plus OPENAI_API_KEY)."
        )


class VectorStoreFactory:
    @staticmethod
    def build(settings: AISettings) -> VectorStoreProvider:
        url = settings.qdrant_url.strip()
        if not url:
            return InMemoryVectorStore()
        return QdrantVectorStore(
            url=url,
            collection=settings.qdrant_collection,
            dimensions=settings.embedding_dimensions,
            timeout_seconds=settings.request_timeout_seconds,
        )
