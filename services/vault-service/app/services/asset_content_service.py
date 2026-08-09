"""Decrypted-content retrieval for the Vault service.

The AI service fetches decrypted content through this service. Never touches
the encryption key or the storage bucket directly. Access control mirrors the
asset ownership rule: staff may read any asset, a citizen may read only their
own.
"""

from __future__ import annotations

from app.domain.entities.legal_asset import LegalAsset
from app.domain.exceptions import AssetNotFoundError, EncryptionError, ForbiddenError
from app.domain.repositories.asset_repository import AssetRepository
from app.infrastructure.storage.storage_adapter import StorageAdapter
from app.services.encryption_service import EncryptionService

__all__ = ["AssetContentService"]

STAFF_ROLES = {"ADMIN", "LAWYER", "JUDGE"}


class AssetContentService:
    def __init__(
        self,
        *,
        repository: AssetRepository,
        storage: StorageAdapter,
        encryption: EncryptionService,
    ) -> None:
        self._repository = repository
        self._storage = storage
        self._encryption = encryption

    def get_content(
        self,
        *,
        asset_id: str,
        actor_user_id: str,
        role: str,
    ) -> tuple[bytes, str, LegalAsset]:
        asset = self._repository.find_by_id(asset_id)
        if asset is None:
            raise AssetNotFoundError(asset_id)
        self._authorize(actor_user_id=actor_user_id, role=role.upper(), owner_id=asset.owner_id)
        blob = self._storage.download(asset.storage_key)
        try:
            plaintext = self._encryption.decrypt_blob(blob)
        except Exception as exc:
            raise EncryptionError("failed to decrypt asset content") from exc
        return plaintext, asset.mime_type, asset

    @staticmethod
    def _authorize(*, actor_user_id: str, role: str, owner_id: str) -> None:
        if role in STAFF_ROLES:
            return
        if actor_user_id and actor_user_id == owner_id:
            return
        raise ForbiddenError("You may not read another user's document.")
