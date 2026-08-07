"""Repository contracts for the Vault service."""

from abc import ABC, abstractmethod

from app.domain.entities.legal_asset import LegalAsset


class AssetRepository(ABC):
    """Contract for persisting LegalAsset metadata.

    Designed so a future PostgreSQL implementation can swap in without changing
    any service-level code.
    """

    @abstractmethod
    def save(self, asset: LegalAsset) -> None: ...

    @abstractmethod
    def find_by_id(self, asset_id: str) -> LegalAsset | None: ...

    @abstractmethod
    def find_all(self) -> list[LegalAsset]: ...

    @abstractmethod
    def delete(self, asset_id: str) -> bool: ...
