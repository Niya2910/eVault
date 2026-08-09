"""Application-level exceptions that map to HTTP error responses in the API layer."""

from __future__ import annotations

from app.domain.contracts import DocSupportError

__all__ = [
    "AIDependencyError",
    "AssetNotFoundError",
    "DocSupportError",
    "ForbiddenError",
    "LLMProviderError",
    "ProviderNotConfiguredError",
    "ProviderTaskError",
]


class ProviderNotConfiguredError(Exception):
    """Raised when a needed provider (embedder/LLM/store) has no config."""


class AIDependencyError(Exception):
    """Raised when a runtime dependency (e.g. Qdrant) is unreachable."""


class AssetNotFoundError(Exception):
    """The user asked about an asset the vault cannot find."""


class ForbiddenError(Exception):
    """The caller may not index/read the requested asset."""


class ProviderTaskError(Exception):
    """Raised when an operation against a provider fails unexpectedly."""


class LLMProviderError(ProviderTaskError):
    """Raised when the chat provider request or payload is invalid."""
