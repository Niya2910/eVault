"""Tests for embedding providers and the factory gate."""

import pytest

from app.config.settings import AISettings
from app.domain.exceptions import ProviderNotConfiguredError
from app.infrastructure.embeddings import DeterministicHashProvider
from app.infrastructure.factory import EmbeddingFactory
from app.infrastructure.similarity import cosine_similarity


@pytest.mark.asyncio
async def test_deterministic_embeddings_are_stable_and_normalized() -> None:
    provider = DeterministicHashProvider()
    first = await provider.embed("the tenant filed a claim")
    second = await provider.embed("the tenant filed a claim")
    assert first == second
    norm = sum(x * x for x in first) ** 0.5
    assert abs(norm - 1.0) < 1e-9
    assert len(first) == DeterministicHashProvider.DIM


@pytest.mark.asyncio
async def test_identical_text_has_unit_cosine_similarity() -> None:
    provider = DeterministicHashProvider()
    a = await provider.embed("demand letter dated january fifth")
    b = await provider.embed("demand letter dated january fifth")
    assert cosine_similarity(a, b) > 0.999


@pytest.mark.asyncio
async def test_distinct_text_embeddings_differ() -> None:
    provider = DeterministicHashProvider()
    a = await provider.embed("breach of contract damages")
    b = await provider.embed("demand letter dated january fifth")
    assert a != b
    assert cosine_similarity(a, b) < 1.0


def test_factory_raises_when_provider_not_configured() -> None:
    settings = AISettings(AI_EMBEDDING_PROVIDER="", OPENAI_API_KEY="", AI_EMBEDDING_MODEL="")
    with pytest.raises(ProviderNotConfiguredError):
        EmbeddingFactory.build(settings)


def test_factory_accepts_deterministic_provider() -> None:
    settings = AISettings(AI_EMBEDDING_PROVIDER="deterministic")
    provider = EmbeddingFactory.build(settings)
    assert isinstance(provider, DeterministicHashProvider)


def test_factory_unknown_provider_is_rejected() -> None:
    settings = AISettings(
        AI_EMBEDDING_PROVIDER="made-up", OPENAI_API_KEY="k", AI_EMBEDDING_MODEL="m"
    )
    with pytest.raises(ProviderNotConfiguredError):
        EmbeddingFactory.build(settings)


def test_cosine_similarity_dimension_mismatch_raises() -> None:
    with pytest.raises(ValueError):
        cosine_similarity([1.0], [1.0, 2.0])
