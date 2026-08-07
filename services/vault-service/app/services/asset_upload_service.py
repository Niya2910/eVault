"""End-to-end asset upload pipeline service."""

from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

from app.config.settings import get_vault_settings
from app.domain.entities.legal_asset import AssetStatus, LegalAsset
from app.domain.exceptions import (
    EncryptionError,
    FileTooLargeError,
    StorageError,
    UnsupportedFileTypeError,
)
from app.domain.repositories.asset_repository import AssetRepository
from app.infrastructure.storage.storage_adapter import StorageAdapter
from app.services.encryption_service import EncryptionService

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".png", ".jpg", ".jpeg"}
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "image/png",
    "image/jpeg",
}


class AssetMetadataService:
    def to_summary_dict(self, asset: LegalAsset) -> dict[str, object]:
        return asset.to_dict()


class AssetUploadService:
    """Coordinates validation, encryption (AES-256-GCM), storage, and metadata save."""

    def __init__(
        self,
        *,
        repository: AssetRepository,
        storage: StorageAdapter,
        encryption: EncryptionService,
        metadata_service: AssetMetadataService | None = None,
        max_upload_bytes: int | None = None,
    ) -> None:
        self._repository = repository
        self._storage = storage
        self._encryption = encryption
        self._metadata = metadata_service or AssetMetadataService()
        self._max_upload_bytes = max_upload_bytes or get_vault_settings().max_upload_bytes

    def validate(self, filename: str, mime_type: str, size: int) -> None:
        ext = Path(filename).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS or mime_type not in ALLOWED_MIME_TYPES:
            raise UnsupportedFileTypeError(filename, mime_type)
        if size > self._max_upload_bytes:
            raise FileTooLargeError(size, self._max_upload_bytes)

    def upload(
        self,
        *,
        filename: str,
        mime_type: str,
        data: BinaryIO,
        owner_id: str,
    ) -> LegalAsset:
        content = data.read()
        self.validate(filename, mime_type, len(content))

        asset_id = uuid4()
        storage_key = f"{asset_id}/{filename}"
        asset = LegalAsset(
            asset_name=filename,
            asset_type=Path(filename).suffix.lstrip(".").upper(),
            mime_type=mime_type,
            file_size=len(content),
            owner_id=owner_id,
            storage_key=storage_key,
            encryption_algorithm=self._encryption.algorithm,
            status=AssetStatus.PENDING,
        )

        try:
            encrypted_blob = self._encryption.encrypt_to_blob(content)
            asset.status = AssetStatus.ENCRYPTED
        except Exception as exc:
            asset.status = AssetStatus.FAILED
            raise EncryptionError(f"AES-256 encryption failed: {exc}") from exc

        try:
            self._storage.upload(storage_key, encrypted_blob)
            asset.status = AssetStatus.STORED
        except StorageError as exc:
            asset.status = AssetStatus.FAILED
            raise StorageError(f"storage failed for {storage_key}: {exc}") from exc

        asset.storage_key = storage_key
        self._repository.save(asset)
        return asset

    @property
    def algorithm(self) -> str:
        return self._encryption.algorithm

    @property
    def max_upload_bytes(self) -> int:
        return self._max_upload_bytes

    def to_summary_dict(self, asset: LegalAsset) -> dict[str, object]:
        return self._metadata.to_summary_dict(asset)
