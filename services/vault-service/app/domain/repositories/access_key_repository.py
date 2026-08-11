"""Repository contract for storing blinded access keys."""

from abc import ABC, abstractmethod

from app.domain.entities.access_key import AccessKeyRecord


class AccessKeyRepository(ABC):
    """Contract for persisting access-key digests against the vault store."""

    @abstractmethod
    def save(self, record: AccessKeyRecord) -> None: ...

    @abstractmethod
    def find_by_digest(self, asset_id: str, digest: str) -> AccessKeyRecord | None: ...

    @abstractmethod
    def list_for_asset(self, asset_id: str) -> list[AccessKeyRecord]: ...

    @abstractmethod
    def revoke_all(self, asset_id: str) -> int: ...


__all__ = ["AccessKeyRepository"]
