"""Decrypted-content retrieval for the Vault service.

The AI service fetches decrypted content through this service. Never touches
the encryption key or the storage bucket directly.

Access control: a caller may read an asset's content if they are staff
(ADMIN/LAWYER/JUDGE), if they own the asset, or if they present a valid
judge-issued access key via ``X-Access-Key``. The access-key path lets any
authenticated role (e.g. a citizen) unlock content that the judge has shared,
without relaxing the ownership gate for non-staff.
"""

from __future__ import annotations

from app.domain.entities.legal_asset import LegalAsset
from app.domain.exceptions import AssetNotFoundError, EncryptionError, ForbiddenError
from app.domain.repositories.asset_repository import AssetRepository
from app.infrastructure.storage.storage_adapter import StorageAdapter
from app.services.encryption_service import EncryptionService
from app.services.share_key_service import ShareKeyService

__all__ = ["STAFF_ROLES", "AssetContentService"]

STAFF_ROLES = {"ADMIN", "LAWYER", "JUDGE"}


class AssetContentService:
    def __init__(
        self,
        *,
        repository: AssetRepository,
        storage: StorageAdapter,
        encryption: EncryptionService,
        access_keys: ShareKeyService,
    ) -> None:
        self._repository = repository
        self._storage = storage
        self._encryption = encryption
        self._access_keys = access_keys

    def get_content(
        self,
        *,
        asset_id: str,
        actor_user_id: str,
        role: str,
        access_key: str | None,
    ) -> tuple[bytes, str, LegalAsset]:
        asset = self._repository.find_by_id(asset_id)
        if asset is None:
            raise AssetNotFoundError(asset_id)
        self._authorize(
            actor_user_id=actor_user_id,
            role=role,
            owner_id=asset.owner_id,
            access_key=access_key,
            asset_id=asset_id,
        )
        blob = self._storage.download(asset.storage_key)
        try:
            plaintext = self._encryption.decrypt_blob(blob)
        except Exception as exc:
            raise EncryptionError("failed to decrypt asset content") from exc
        return plaintext, asset.mime_type, asset

    def _authorize(
        self,
        *,
        actor_user_id: str,
        role: str,
        owner_id: str,
        access_key: str | None,
        asset_id: str,
    ) -> None:
        if role in STAFF_ROLES:
            return
        if actor_user_id and actor_user_id == owner_id:
            return
        if self._access_keys.has_valid_key(asset_id, access_key):
            return
        raise ForbiddenError(
            "unlock this document with a judge-issued access key to read its contents"
        )
