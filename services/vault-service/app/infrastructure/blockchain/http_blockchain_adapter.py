"""HTTP client for the Blockchain Service demo ledger.

The Vault Service registers a SHA-256 content hash and reading commits from the
Blockchain Service over HTTP (env-configured BLOCKCHAIN_SERVICE_URL).
"""

from datetime import datetime

import httpx
from fastapi import status

from app.domain.blockchain import (
    AccessKeyAnchor,
    BlockchainAdapter,
    IntegrityRecord,
    LedgerStatus,
)


class BlockchainServiceError(Exception):
    """Raised when the Blockchain Service is unreachable or misbehaves."""


class HttpBlockchainAdapter(BlockchainAdapter):
    """BlockchainAdapter backed by the Blockchain Service HTTP API."""

    def __init__(self, base_url: str, timeout_seconds: float = 5.0) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    def _record_from_payload(self, payload: dict[str, object]) -> IntegrityRecord:
        try:
            timestamp = datetime.fromisoformat(str(payload["timestamp"]))
            return IntegrityRecord(
                transaction_id=str(payload["transaction_id"]),
                asset_id=str(payload["asset_id"]),
                content_hash=str(payload["content_hash"]),
                owner_id=str(payload["owner_id"]),
                asset_version=int(str(payload["asset_version"])),
                timestamp=timestamp,
                status=LedgerStatus(str(payload["status"])),
            )
        except (KeyError, ValueError) as exc:
            raise BlockchainServiceError(f"malformed ledger payload: {exc}") from exc

    def register_integrity_record(
        self,
        *,
        asset_id: str,
        content_hash: str,
        owner_id: str,
        asset_version: int,
    ) -> IntegrityRecord:
        url = f"{self._base_url}/ledger/records"
        payload: dict[str, object] = {
            "asset_id": asset_id,
            "content_hash": content_hash,
            "owner_id": owner_id,
            "asset_version": asset_version,
        }
        try:
            response = httpx.post(url, json=payload, timeout=self._timeout_seconds)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise BlockchainServiceError(f"ledger registration failed: {exc}") from exc
        return self._record_from_payload(response.json())

    def get_integrity_record(self, asset_id: str) -> IntegrityRecord | None:
        url = f"{self._base_url}/ledger/records/{asset_id}"
        try:
            response = httpx.get(url, timeout=self._timeout_seconds)
        except httpx.HTTPError as exc:
            raise BlockchainServiceError(f"ledger lookup failed: {exc}") from exc
        if response.status_code == status.HTTP_404_NOT_FOUND:
            return None
        response.raise_for_status()
        return self._record_from_payload(response.json())

    def _anchor_from_payload(self, payload: dict[str, object]) -> AccessKeyAnchor:
        try:
            timestamp = datetime.fromisoformat(str(payload["timestamp"]))
            return AccessKeyAnchor(
                transaction_id=str(payload["transaction_id"]),
                asset_id=str(payload["asset_id"]),
                key_digest=str(payload["key_digest"]),
                actor_user_id=str(payload["actor_user_id"]),
                timestamp=timestamp,
                status=LedgerStatus(str(payload["status"])),
            )
        except (KeyError, ValueError) as exc:
            raise BlockchainServiceError(f"malformed access-key anchor: {exc}") from exc

    def register_access_key(
        self,
        *,
        asset_id: str,
        key_digest: str,
        actor_user_id: str,
    ) -> AccessKeyAnchor:
        url = f"{self._base_url}/ledger/access-keys"
        payload: dict[str, str] = {
            "asset_id": asset_id,
            "key_digest": key_digest,
            "actor_user_id": actor_user_id,
        }
        try:
            response = httpx.post(url, json=payload, timeout=self._timeout_seconds)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise BlockchainServiceError(f"access-key anchoring failed: {exc}") from exc
        return self._anchor_from_payload(response.json())


__all__ = ["BlockchainServiceError", "HttpBlockchainAdapter"]
