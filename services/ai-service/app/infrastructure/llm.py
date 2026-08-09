"""OpenAI-compatible chat provider used to power the grounded QA planner.

Uses plain HTTP so it works with OpenAI or any compatible gateway. No prompt
logic lives here: the caller owns the prompts and receives a plain reply.
"""

from __future__ import annotations

import json

import httpx

from app.domain.contracts import LLMChatProvider
from app.domain.exceptions import LLMProviderError

__all__ = ["OllamaLLMProvider", "OpenAILLMChatProvider"]


class OllamaLLMProvider(LLMChatProvider):
    """Local Ollama chat provider (e.g. qwen2.5:3b).

    Talks to the Ollama /api/chat endpoint with the same system/user prompt
    contract as the OpenAI implementation, so the grounded-RAG instructions,
    retrieved evidence, and the user question reach the model unchanged.
    """

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        timeout_seconds: float = 60.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = (base_url or "http://localhost:11434").rstrip("/")
        self._model = model
        self._timeout = timeout_seconds
        self._transport = transport

    async def complete(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 700,
    ) -> str:
        payload = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "options": {"temperature": 0, "num_predict": max_tokens},
        }
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout, transport=self._transport
            ) as client:
                response = await client.post(f"{self._base_url}/api/chat", json=payload)
                response.raise_for_status()
                body = response.json()
        except (httpx.HTTPError, json.JSONDecodeError) as exc:
            raise LLMProviderError(f"Ollama chat request failed: {exc}") from exc
        try:
            return str(body["message"]["content"])
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMProviderError("Ollama returned an unexpected payload") from exc


class OpenAILLMChatProvider(LLMChatProvider):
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
        self._base_url = (base_url or "https://api.openai.com/v1").rstrip("/") + "/chat/completions"
        self._timeout = timeout_seconds

    async def complete(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 700,
    ) -> str:
        payload = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "max_tokens": max_tokens,
            "temperature": 0.0,
        }
        headers = {"Authorization": f"Bearer {self._api_key}"}
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(self._base_url, json=payload, headers=headers)
                response.raise_for_status()
                body = response.json()
        except (httpx.HTTPError, json.JSONDecodeError) as exc:
            raise LLMProviderError(f"LLM provider request failed: {exc}") from exc
        try:
            return str(body["choices"][0]["message"]["content"])
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMProviderError("LLM provider returned an unexpected payload") from exc
