"""In-memory implementation of the AccessKeyRepository contract."""

from threading import Lock

from app.domain.entities.access_key import AccessKeyRecord
from app.domain.repositories.access_key_repository import AccessKeyRepository


class InMemoryAccessKeyRepository(AccessKeyRepository):
    """Thread-safe in-memory store for blinded access keys."""

    def __init__(self) -> None:
        self._records: list[AccessKeyRecord] = []
        self._lock = Lock()

    def save(self, record: AccessKeyRecord) -> None:
        with self._lock:
            self._records.append(record)

    def find_by_digest(self, asset_id: str, digest: str) -> AccessKeyRecord | None:
        with self._lock:
            for record in self._records:
                if (
                    record.asset_id == asset_id
                    and record.key_digest == digest
                    and not record.revoked
                ):
                    return record
            return None

    def list_for_asset(self, asset_id: str) -> list[AccessKeyRecord]:
        with self._lock:
            return [r for r in self._records if r.asset_id == asset_id]

    def revoke_all(self, asset_id: str) -> int:
        revoked = 0
        with self._lock:
            for record in self._records:
                if record.asset_id == asset_id and not record.revoked:
                    record.revoke()
                    revoked += 1
        return revoked


__all__ = ["InMemoryAccessKeyRepository"]
