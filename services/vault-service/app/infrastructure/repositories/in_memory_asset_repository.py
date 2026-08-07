"""In-memory implementation of the AssetRepository contract."""

from datetime import UTC, datetime
from threading import Lock

from app.domain.entities.legal_asset import LegalAsset
from app.domain.repositories.asset_repository import AssetRepository


class InMemoryAssetRepository(AssetRepository):
    """Thread-safe in-memory store. Swap-in for future PostgreSQL repository."""

    def __init__(self) -> None:
        self._assets: dict[str, LegalAsset] = {}
        self._lock = Lock()

    def save(self, asset: LegalAsset) -> None:
        with self._lock:
            asset.updated_at = datetime.now(UTC)
            self._assets[str(asset.asset_id)] = asset

    def find_by_id(self, asset_id: str) -> LegalAsset | None:
        with self._lock:
            return self._assets.get(asset_id)

    def find_all(self) -> list[LegalAsset]:
        with self._lock:
            return sorted(
                self._assets.values(),
                key=lambda a: a.created_at,
                reverse=True,
            )

    def delete(self, asset_id: str) -> bool:
        with self._lock:
            return self._assets.pop(asset_id, None) is not None
