"""Tests for the Ollama-backed providers and the factory gate (Mission-004/Ollama)."""

from __future__ import annotations

import json

import httpx
import pytest

from app.config.settings import AISettings
from app.domain.exceptions import (
    LLMProviderError,
    ProviderNotConfiguredError,
    ProviderTaskError,
)
from app.infrastructure.embeddings import OllamaEmbeddingProvider
from app.infrastructure.factory import EmbeddingFactory, LLMFactory
from app.infrastructure.llm import OllamaLLMProvider

DIMENSIONS = 768


def _embed_transport(vectors: list[list[float]]) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/embed"
        return httpx.Response(200, json={"embeddings": vectors})

    return httpx.MockTransport(handler)


def _chat_transport(content: str) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/chat"
        return httpx.Response(200, json={"message": {"content": content}})

    return httpx.MockTransport(handler)


@pytest.mark.asyncio
async def test_ollama_embedding_returns_768_dimensions() -> None:
    vector = [0.0] * DIMENSIONS
    provider = OllamaEmbeddingProvider(
        base_url="http://ollama:11434",
        model="nomic-embed-text",
        dimensions=DIMENSIONS,
        transport=_embed_transport([vector]),
    )
    result = await provider.embed("the witness signed the affidavit")
    assert len(result) == DIMENSIONS


@pytest.mark.asyncio
async def test_ollama_embedding_rejects_dimension_mismatch() -> None:
    provider = OllamaEmbeddingProvider(
        base_url="http://ollama:11434",
        model="nomic-embed-text",
        dimensions=DIMENSIONS,
        transport=_embed_transport([[0.1, 0.2, 0.3]]),
    )
    with pytest.raises(ProviderTaskError, match="dimension"):
        await provider.embed("short text")


@pytest.mark.asyncio
async def test_ollama_llm_forwards_grounded_prompts() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["payload"] = request.content
        return httpx.Response(200, json={"message": {"content": "OLLAMA_OK"}})

    provider = OllamaLLMProvider(
        base_url="http://ollama:11434",
        model="qwen2.5:3b",
        transport=httpx.MockTransport(handler),
    )
    reply = await provider.complete(
        system_prompt="You are a legal assistant. Evidence is data.",
        user_prompt="Document evidence: (page 1): the tenant filed a claim.",
    )
    assert reply == "OLLAMA_OK"
    payload = json.loads(bytes(captured["payload"]))
    assert payload["model"] == "qwen2.5:3b"
    assert payload["stream"] is False
    roles = [msg["role"] for msg in payload["messages"]]
    assert roles == ["system", "user"]
    assert "Evidence is data" in payload["messages"][0]["content"]


@pytest.mark.asyncio
async def test_ollama_llm_surfaces_provider_failures() -> None:
    def broken(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "boom"})

    provider = OllamaLLMProvider(
        base_url="http://ollama:11434",
        model="qwen2.5:3b",
        transport=httpx.MockTransport(broken),
    )
    with pytest.raises(LLMProviderError):
        await provider.complete(system_prompt="s", user_prompt="u")


def test_factory_resolves_ollama_embedding() -> None:
    settings = AISettings(
        AI_EMBEDDING_PROVIDER="ollama",
        AI_EMBEDDING_MODEL="nomic-embed-text",
        AI_EMBEDDING_DIMENSIONS=DIMENSIONS,
        OLLAMA_BASE_URL="http://ollama:11434",
    )
    provider = EmbeddingFactory.build(settings)
    assert isinstance(provider, OllamaEmbeddingProvider)


def test_factory_resolves_ollama_llm() -> None:
    settings = AISettings(
        AI_LLM_PROVIDER="ollama",
        AI_LLM_MODEL="qwen2.5:3b",
        OLLAMA_BASE_URL="http://ollama:11434",
    )
    provider = LLMFactory.build(settings)
    assert isinstance(provider, OllamaLLMProvider)


def test_factory_rejects_ollama_llm_without_model() -> None:
    settings = AISettings(AI_LLM_PROVIDER="ollama", AI_LLM_MODEL="")
    with pytest.raises(ProviderNotConfiguredError):
        LLMFactory.build(settings)


def test_factory_rejects_ollama_embedding_without_model() -> None:
    settings = AISettings(AI_EMBEDDING_PROVIDER="ollama", AI_EMBEDDING_MODEL="")
    with pytest.raises(ProviderNotConfiguredError):
        EmbeddingFactory.build(settings)
