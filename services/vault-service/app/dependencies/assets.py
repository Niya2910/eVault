"""FastAPI dependency wiring for the Vault service."""

from app.config.settings import get_vault_settings
from app.infrastructure.repositories.in_memory_asset_repository import (
    InMemoryAssetRepository,
)
from app.infrastructure.storage.min_storage import MinioStorageAdapter
from app.services.asset_upload_service import AssetUploadService
from app.services.encryption_service import EncryptionService

_settings = get_vault_settings()

_encryption_service = EncryptionService.from_env_key(_settings.encryption_key)

_storage_adapter = MinioStorageAdapter(
    endpoint=_settings.minio_endpoint,
    access_key=_settings.minio_access_key,
    secret_key=_settings.minio_secret_key,
    bucket=_settings.minio_bucket,
)

_asset_repository = InMemoryAssetRepository()

_asset_upload_service = AssetUploadService(
    repository=_asset_repository,
    storage=_storage_adapter,
    encryption=_encryption_service,
    max_upload_bytes=_settings.max_upload_bytes,
)


def get_asset_upload_service() -> AssetUploadService:
    return _asset_upload_service


def get_asset_repository() -> InMemoryAssetRepository:
    return _asset_repository
