"""FastAPI dependency wiring for the Vault service."""

from app.config.settings import get_vault_settings
from app.domain.blockchain import BlockchainAdapter
from app.domain.repositories.access_key_repository import AccessKeyRepository
from app.domain.repositories.asset_repository import AssetRepository
from app.domain.repositories.audit_repository import AuditRepository
from app.domain.repositories.integrity_repository import IntegrityRepository
from app.infrastructure.blockchain.http_blockchain_adapter import HttpBlockchainAdapter
from app.infrastructure.blockchain.in_memory_blockchain_adapter import (
    InMemoryBlockchainAdapter,
)
from app.infrastructure.blockchain.persistent_integrity_adapter import (
    PersistentIntegrityAdapter,
)
from app.infrastructure.database import get_database
from app.infrastructure.repositories.in_memory_access_key_repository import (
    InMemoryAccessKeyRepository,
)
from app.infrastructure.repositories.in_memory_asset_repository import (
    InMemoryAssetRepository,
)
from app.infrastructure.repositories.in_memory_audit_repository import (
    InMemoryAuditRepository,
)
from app.infrastructure.repositories.postgres_access_key_repository import (
    PostgresAccessKeyRepository,
)
from app.infrastructure.repositories.postgres_asset_repository import (
    PostgresAssetRepository,
)
from app.infrastructure.repositories.postgres_audit_repository import (
    PostgresAuditRepository,
)
from app.infrastructure.repositories.postgres_integrity_repository import (
    PostgresIntegrityRepository,
)
from app.infrastructure.storage.min_storage import MinioStorageAdapter
from app.services.asset_content_service import AssetContentService
from app.services.asset_upload_service import AssetUploadService
from app.services.asset_verification_service import AssetVerificationService
from app.services.audit_service import AuditService
from app.services.encryption_service import EncryptionService
from app.services.hash_service import HashService
from app.services.share_key_service import ShareKeyService

_settings = get_vault_settings()

_encryption_service = EncryptionService.from_env_key(_settings.encryption_key)

_storage_adapter = MinioStorageAdapter(
    endpoint=_settings.minio_endpoint,
    access_key=_settings.minio_access_key,
    secret_key=_settings.minio_secret_key,
    bucket=_settings.minio_bucket,
)

_database = get_database()

_asset_repository: AssetRepository
_audit_repository: AuditRepository
_integrity_repository: IntegrityRepository | None
_access_key_repository: AccessKeyRepository

if _settings.persistence_backend == "postgres":
    if _database is None:
        raise RuntimeError("postgres persistence backend requires DATABASE_URL")
    _asset_repository = PostgresAssetRepository(_database)
    _audit_repository = PostgresAuditRepository(_database)
    _access_key_repository = PostgresAccessKeyRepository(_database)
    _integrity_repository = PostgresIntegrityRepository(_database, _settings.ledger_name)
else:
    _asset_repository = InMemoryAssetRepository()
    _audit_repository = InMemoryAuditRepository()
    _access_key_repository = InMemoryAccessKeyRepository()
    _integrity_repository = None

_hash_service = HashService()

_blockchain_adapter: BlockchainAdapter
if _settings.blockchain_service_url:
    _blockchain_adapter = HttpBlockchainAdapter(
        base_url=_settings.blockchain_service_url,
        timeout_seconds=_settings.blockchain_timeout_seconds,
    )
else:
    _blockchain_adapter = InMemoryBlockchainAdapter()

if _integrity_repository is not None:
    _blockchain_adapter = PersistentIntegrityAdapter(
        inner=_blockchain_adapter,
        integrity=_integrity_repository,
    )

_audit_service = AuditService(_audit_repository)

_share_key_service = ShareKeyService(
    repository=_access_key_repository,
    blockchain=_blockchain_adapter,
    audit=_audit_service,
)

_asset_upload_service = AssetUploadService(
    repository=_asset_repository,
    storage=_storage_adapter,
    encryption=_encryption_service,
    blockchain=_blockchain_adapter,
    hash_service=_hash_service,
    audit=_audit_service,
    max_upload_bytes=_settings.max_upload_bytes,
)

_asset_verification_service = AssetVerificationService(
    repository=_asset_repository,
    storage=_storage_adapter,
    encryption=_encryption_service,
    blockchain=_blockchain_adapter,
    hash_service=_hash_service,
    audit=_audit_service,
)

_asset_content_service = AssetContentService(
    repository=_asset_repository,
    storage=_storage_adapter,
    encryption=_encryption_service,
    access_keys=_share_key_service,
)


def get_access_key_service() -> ShareKeyService:
    return _share_key_service


def get_asset_content_service() -> AssetContentService:
    return _asset_content_service


def get_asset_upload_service() -> AssetUploadService:
    return _asset_upload_service


def get_asset_verification_service() -> AssetVerificationService:
    return _asset_verification_service


def get_asset_repository() -> AssetRepository:
    return _asset_repository


def get_blockchain_adapter() -> BlockchainAdapter:
    return _blockchain_adapter


def get_audit_repository() -> AuditRepository:
    return _audit_repository
