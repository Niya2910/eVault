"""Asset integrity verification service for the Vault service.

Flow: fetch encrypted blob from storage -> AES decrypt -> recompute SHA-256 over
the original bytes -> consult the ledger record -> compare.
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum

from app.domain.blockchain import BlockchainAdapter, IntegrityRecord
from app.domain.entities.asset_audit_event import AuditEventType
from app.domain.entities.legal_asset import IntegrityStatus, LegalAsset
from app.domain.exceptions import AssetNotFoundError, StorageError
from app.domain.repositories.asset_repository import AssetRepository
from app.infrastructure.storage.storage_adapter import StorageAdapter
from app.services.audit_service import AuditService
from app.services.encryption_service import EncryptionService
from app.services.hash_service import HashService


class VerifyStatus(StrEnum):
    VERIFIED = "VERIFIED"
    FAILED = "FAILED"
    NOT_REGISTERED = "NOT_REGISTERED"


@dataclass
class VerificationResult:
    status: VerifyStatus
    expected_hash: str | None = None
    actual_hash: str | None = None
    record: IntegrityRecord | None = None
    verifier_user_id: str = ""
    verified_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    def to_dict(self) -> dict[str, object]:
        return {
            "status": self.status.value,
            "expected_hash": self.expected_hash,
            "actual_hash": self.actual_hash,
            "record": self.record.to_dict() if self.record else None,
            "verifier_user_id": self.verifier_user_id,
            "verified_at": self.verified_at,
        }


class AssetVerificationService:
    """Coordinates encryption round-trip and ledger comparison verification."""

    def __init__(
        self,
        *,
        repository: AssetRepository,
        storage: StorageAdapter,
        encryption: EncryptionService,
        blockchain: BlockchainAdapter,
        hash_service: HashService,
        audit: AuditService,
    ) -> None:
        self._repository = repository
        self._storage = storage
        self._encryption = encryption
        self._blockchain = blockchain
        self._hash = hash_service
        self._audit = audit

    @property
    def audit(self) -> AuditService:
        return self._audit

    def _decrypt_and_hash(self, asset: LegalAsset) -> str:
        try:
            blob = self._storage.download(asset.storage_key)
        except StorageError as exc:
            self._audit.record(
                event_type=AuditEventType.INTEGRITY_FAILED,
                actor_user_id="system",
                asset_id=str(asset.asset_id),
                metadata={"reason": f"storage download failed: {exc}"},
            )
            raise
        plaintext = self._encryption.decrypt_blob(blob)
        return self._hash.sha256_hex(plaintext)

    def verify(self, *, asset_id: str, actor_user_id: str) -> VerificationResult:
        asset = self._repository.find_by_id(asset_id)
        if asset is None:
            raise AssetNotFoundError(asset_id)

        record = self._blockchain.get_integrity_record(asset_id)
        actual_hash = self._decrypt_and_hash(asset)

        if record is None:
            self._audit.record(
                event_type=AuditEventType.INTEGRITY_FAILED,
                actor_user_id=actor_user_id,
                asset_id=asset_id,
                metadata={"reason": "no ledger record registered", "actual_hash": actual_hash},
            )
            return VerificationResult(
                status=VerifyStatus.NOT_REGISTERED,
                actual_hash=actual_hash,
                record=None,
                verifier_user_id=actor_user_id,
            )

        if actual_hash != record.content_hash:
            asset.integrity_status = IntegrityStatus.FAILED
            self._repository.save(asset)
            self._audit.record(
                event_type=AuditEventType.INTEGRITY_FAILED,
                actor_user_id=actor_user_id,
                asset_id=asset_id,
                metadata={"record_hash": record.content_hash, "actual_hash": actual_hash},
            )
            return VerificationResult(
                status=VerifyStatus.FAILED,
                expected_hash=record.content_hash,
                actual_hash=actual_hash,
                record=record,
                verifier_user_id=actor_user_id,
            )

        asset.integrity_status = IntegrityStatus.VERIFIED
        self._repository.save(asset)
        self._audit.record(
            event_type=AuditEventType.INTEGRITY_VERIFIED,
            actor_user_id=actor_user_id,
            asset_id=asset_id,
            metadata={"record_hash": record.content_hash, "actual_hash": actual_hash},
        )
        return VerificationResult(
            status=VerifyStatus.VERIFIED,
            expected_hash=record.content_hash,
            actual_hash=actual_hash,
            record=record,
            verifier_user_id=actor_user_id,
        )


__all__ = [
    "AssetVerificationService",
    "VerificationResult",
    "VerifyStatus",
]
