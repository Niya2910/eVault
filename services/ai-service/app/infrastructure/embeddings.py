"""Embedding provider implementations.

The production embedding provider is OpenAI's embeddings API. A separate
provider is provided purely so the test-suite can run without network access:
it must never be selected in the container's production profile (the settings
gate does not allow it).

If no real embedding provider is configured, the factory raises an explicit
configuration error rather than inventing semantic similarity.
"""

from __future__ import annotations

import json

import httpx

from app.domain.contracts import EmbeddingProvider
from app.domain.exceptions import ProviderTaskError

__all__ = [
    "DeterministicHashProvider",
    "OllamaEmbeddingProvider",
    "OpenAIEmbeddingProvider",
]


class OpenAIEmbeddingProvider(EmbeddingProvider):
    """OpenAI-compatible /v1/embeddings provider (works with other gateways)."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str | None = None,
        timeout_seconds: float = 60.0,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._base_url = (base_url or "https://api.openai.com/v1").rstrip("/") + "/embeddings"
        self._timeout = timeout_seconds

    async def embed(self, text: str) -> list[float]:
        return (await self.embed_batch([text]))[0]

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        payload = {
            "model": self._model,
            "input": texts,
        }
        headers = {"Authorization": f"Bearer {self._api_key}"}
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.post(self._base_url, json=payload, headers=headers)
            response.raise_for_status()
            body = response.json()
        return [item["embedding"] for item in body["data"]]


class OllamaEmbeddingProvider(EmbeddingProvider):
    """Ollama /api/embed provider (e.g. nomic-embed-text).

    Verifies that every returned vector matches the configured dimension (e.g.
    768 for nomic-embed-text) instead of silently feeding wrong shapes into the
    vector store.
    """

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        dimensions: int,
        timeout_seconds: float = 60.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = (base_url or "http://localhost:11434").rstrip("/")
        self._model = model
        self._dimensions = dimensions
        self._timeout = timeout_seconds
        self._transport = transport

    async def embed(self, text: str) -> list[float]:
        return (await self.embed_batch([text]))[0]

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        payload = {"model": self._model, "input": texts}
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout, transport=self._transport
            ) as client:
                response = await client.post(f"{self._base_url}/api/embed", json=payload)
                response.raise_for_status()
                body = response.json()
        except (httpx.HTTPError, json.JSONDecodeError) as exc:
            raise ProviderTaskError(f"Ollama embedding request failed: {exc}") from exc
        if len(texts) == 1:
            embeddings = body.get("embeddings") or [body.get("embedding")]
        else:
            embeddings = body.get("embeddings")
        if not isinstance(embeddings, list) or not embeddings or not embeddings[0]:
            raise ProviderTaskError("Ollama returned no embeddings")
        for vector in embeddings:
            if len(vector) != self._dimensions:
                raise ProviderTaskError(
                    "Ollama embedding dimension mismatch: "
                    f"returned {len(vector)} but configured {self._dimensions}"
                )
        return embeddings


class DeterministicHashProvider(EmbeddingProvider):
    """Very-light-weight fingerprint embeddings for local demos and unit tests.

    Not semantic and NOT usable for production IR. Raises an AttributeError if
    the application ever tries to select it through the production factory.
    """

    DIM = 64
    _MIN_DIMENSIONS = 16

    def __init__(self, dimensions: int = DIM) -> None:
        if dimensions < self._MIN_DIMENSIONS:
            raise ValueError("dimensions too small")
        self._dimensions = dimensions

    @staticmethod
    def _normalize(vector: list[float]) -> list[float]:
        norm = sum(x * x for x in vector) ** 0.5
        if norm == 0:
            return [0.0] * len(vector)
        return [x / norm for x in vector]

    async def embed(self, text: str) -> list[float]:
        return (await self.embed_batch([text]))[0]

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vector = [0.0] * self._dimensions
            for index in range(len(text) - 2):
                trigram = text[index : index + 3]
                slot = int.from_bytes(trigram.encode("utf-8"), byteorder="big") % self._dimensions
                vector[slot] += 1.0
            vectors.append(self._normalize(vector))
        return vectors
