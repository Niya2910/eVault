"""FastAPI dependency wiring for the Vault service."""

from app.config.settings import get_vault_settings
from app.domain.blockchain import BlockchainAdapter
from app.domain.repositories.audit_repository import AuditRepository
from app.infrastructure.blockchain.http_blockchain_adapter import HttpBlockchainAdapter
from app.infrastructure.blockchain.in_memory_blockchain_adapter import (
    InMemoryBlockchainAdapter,
)
from app.infrastructure.repositories.in_memory_asset_repository import (
    InMemoryAssetRepository,
)
from app.infrastructure.repositories.in_memory_audit_repository import (
    InMemoryAuditRepository,
)
from app.infrastructure.storage.min_storage import MinioStorageAdapter
from app.services.asset_content_service import AssetContentService
from app.services.asset_upload_service import AssetUploadService
from app.services.asset_verification_service import AssetVerificationService
from app.services.audit_service import AuditService
from app.services.encryption_service import EncryptionService
from app.services.hash_service import HashService

_settings = get_vault_settings()

_encryption_service = EncryptionService.from_env_key(_settings.encryption_key)

_storage_adapter = MinioStorageAdapter(
    endpoint=_settings.minio_endpoint,
    access_key=_settings.minio_access_key,
    secret_key=_settings.minio_secret_key,
    bucket=_settings.minio_bucket,
)

_asset_repository = InMemoryAssetRepository()
_audit_repository = InMemoryAuditRepository()

_hash_service = HashService()

_blockchain_adapter: BlockchainAdapter
if _settings.blockchain_service_url:
    _blockchain_adapter = HttpBlockchainAdapter(
        base_url=_settings.blockchain_service_url,
        timeout_seconds=_settings.blockchain_timeout_seconds,
    )
else:
    _blockchain_adapter = InMemoryBlockchainAdapter()

_asset_upload_service = AssetUploadService(
    repository=_asset_repository,
    storage=_storage_adapter,
    encryption=_encryption_service,
    blockchain=_blockchain_adapter,
    hash_service=_hash_service,
    audit=AuditService(_audit_repository),
    max_upload_bytes=_settings.max_upload_bytes,
)

_asset_verification_service = AssetVerificationService(
    repository=_asset_repository,
    storage=_storage_adapter,
    encryption=_encryption_service,
    blockchain=_blockchain_adapter,
    hash_service=_hash_service,
    audit=AuditService(_audit_repository),
)

_asset_content_service = AssetContentService(
    repository=_asset_repository,
    storage=_storage_adapter,
    encryption=_encryption_service,
)


def get_asset_content_service() -> AssetContentService:
    return _asset_content_service


def get_asset_upload_service() -> AssetUploadService:
    return _asset_upload_service


def get_asset_verification_service() -> AssetVerificationService:
    return _asset_verification_service


def get_asset_repository() -> InMemoryAssetRepository:
    return _asset_repository


def get_blockchain_adapter() -> BlockchainAdapter:
    return _blockchain_adapter


def get_audit_repository() -> AuditRepository:
    return _audit_repository
