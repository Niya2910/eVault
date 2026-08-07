"""Domain entities for the Vault service."""

from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4


class AssetStatus(StrEnum):
    PENDING = "PENDING"
    ENCRYPTED = "ENCRYPTED"
    STORED = "STORED"
    FAILED = "FAILED"


class LegalAsset:
    """Aggregate root describing a stored legal asset."""

    def __init__(
        self,
        *,
        asset_name: str,
        asset_type: str,
        mime_type: str,
        file_size: int,
        owner_id: str,
        storage_key: str,
        encryption_algorithm: str,
        asset_id: UUID | None = None,
        created_at: datetime | None = None,
        updated_at: datetime | None = None,
        status: AssetStatus = AssetStatus.STORED,
    ) -> None:
        now = datetime.now(UTC)
        self.asset_id = asset_id or uuid4()
        self.asset_name = asset_name
        self.asset_type = asset_type
        self.mime_type = mime_type
        self.file_size = file_size
        self.owner_id = owner_id
        self.storage_key = storage_key
        self.encryption_algorithm = encryption_algorithm
        self.created_at = created_at or now
        self.updated_at = updated_at or now
        self.status = status

    def to_dict(self) -> dict[str, object]:
        return {
            "asset_id": str(self.asset_id),
            "asset_name": self.asset_name,
            "asset_type": self.asset_type,
            "mime_type": self.mime_type,
            "file_size": self.file_size,
            "owner_id": self.owner_id,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "storage_key": self.storage_key,
            "encryption_algorithm": self.encryption_algorithm,
            "status": self.status.value,
        }
