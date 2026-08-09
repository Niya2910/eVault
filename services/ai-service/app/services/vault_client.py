"""Client used by the AI service to obtain decrypted document content and metadata.

The AI service never touches storage buckets or encryption keys: it asks the
vault to decrypt the asset for it. The request carries the validated end-user
JWT so the vault can enforce its own ownership checks.
"""

from __future__ import annotations

from typing import cast

import httpx

from app.domain.exceptions import AIDependencyError, AssetNotFoundError, ForbiddenError

__all__ = ["VaultApiClient", "VaultDocument"]


class VaultDocument:
    __slots__ = ("content", "mime_type", "owner_id")

    def __init__(self, mime_type: str, content: bytes, owner_id: str | None) -> None:
        self.mime_type = mime_type
        self.content = content
        self.owner_id = owner_id


HTTP_NOT_FOUND = 404
HTTP_FORBIDDEN = 403
HTTP_UNAUTHORIZED = 401
HTTP_OK = 200


def _status_error(status_code: int) -> Exception:
    if status_code == HTTP_NOT_FOUND:
        return AssetNotFoundError("document not found in the vault")
    if status_code == HTTP_FORBIDDEN:
        return ForbiddenError("the vault refused content for this asset")
    if status_code == HTTP_UNAUTHORIZED:
        return ForbiddenError("the vault rejected the supplied token")
    return AIDependencyError(f"vault returned {status_code}")


class VaultApiClient:
    def __init__(self, base_url: str, timeout_seconds: float = 30.0) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds

    async def get_asset_metadata(self, asset_id: str, bearer: str) -> dict[str, object]:
        url = f"{self._base_url}/assets/{asset_id}"
        headers = {"Authorization": f"Bearer {bearer}"}
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.get(url, headers=headers)
        except httpx.HTTPError as exc:
            raise AIDependencyError(f"vault request failed: {exc}") from exc
        if response.status_code != HTTP_OK:
            raise _status_error(response.status_code)
        return cast(dict[str, object], response.json())

    async def get_document(self, asset_id: str, bearer: str) -> VaultDocument:
        if not self._base_url:
            raise AIDependencyError("vault service URL is not configured")
        url = f"{self._base_url}/assets/{asset_id}/content"
        headers = {"Authorization": f"Bearer {bearer}"}
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.get(url, headers=headers)
        except httpx.HTTPError as exc:
            raise AIDependencyError(f"vault request failed: {exc}") from exc

        if response.status_code != HTTP_OK:
            raise _status_error(response.status_code)

        mime_type = str(response.headers.get("content-type", "application/octet-stream"))
        return VaultDocument(mime_type=mime_type, content=response.content, owner_id=None)
