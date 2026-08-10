"""End-to-end asset upload pipeline service.

Pipeline: validate -> SHA-256 hash (original bytes) -> AES-256-GCM encrypt ->
store -> save metadata -> register content hash on the demo blockchain ledger ->
record audit events.
"""

from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

from app.config.settings import get_vault_settings
from app.domain.blockchain import BlockchainAdapter
from app.domain.entities.asset_audit_event import AuditEventType
from app.domain.entities.legal_asset import AssetStatus, IntegrityStatus, LegalAsset
from app.domain.exceptions import (
    EncryptionError,
    FileTooLargeError,
    StorageError,
    UnsupportedFileTypeError,
)
from app.domain.repositories.asset_repository import AssetRepository
from app.infrastructure.storage.storage_adapter import StorageAdapter
from app.services.audit_service import AuditService
from app.services.encryption_service import EncryptionService
from app.services.hash_service import HashService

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
    """Coordinates hashing, encryption, storage, metadata, and ledger commit."""

    def __init__(
        self,
        *,
        repository: AssetRepository,
        storage: StorageAdapter,
        encryption: EncryptionService,
        blockchain: BlockchainAdapter,
        hash_service: HashService,
        audit: AuditService,
        metadata_service: AssetMetadataService | None = None,
        max_upload_bytes: int | None = None,
    ) -> None:
        self._repository = repository
        self._storage = storage
        self._encryption = encryption
        self._blockchain = blockchain
        self._hash = hash_service
        self._audit = audit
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
        actor_user_id: str | None = None,
    ) -> LegalAsset:
        content = data.read()
        self.validate(filename, mime_type, len(content))

        content_hash = self._hash.sha256_hex(content)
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
            content_hash=content_hash,
            asset_version=1,
        )

        self._audit.record(
            event_type=AuditEventType.ASSET_UPLOADED,
            actor_user_id=actor_user_id or owner_id,
            asset_id=str(asset.asset_id),
            metadata={"status": asset.status.value, "content_hash": content_hash},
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

        try:
            record = self._blockchain.register_integrity_record(
                asset_id=str(asset.asset_id),
                content_hash=content_hash,
                owner_id=owner_id,
                asset_version=asset.asset_version,
            )
            asset.transaction_id = record.transaction_id
            asset.integrity_status = IntegrityStatus.REGISTERED
            self._repository.save(asset)
            self._audit.record(
                event_type=AuditEventType.INTEGRITY_REGISTERED,
                actor_user_id="vault",
                asset_id=str(asset.asset_id),
                metadata={
                    "transaction_id": record.transaction_id,
                    "content_hash": content_hash,
                },
            )
        except Exception:
            asset.status = AssetStatus.TRUST_REGISTRATION_FAILED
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


__all__ = ["AssetMetadataService", "AssetUploadService"]
