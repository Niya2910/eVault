"""Unit tests for the InMemoryAssetRepository."""

from datetime import UTC, datetime, timedelta

from app.domain.entities.legal_asset import LegalAsset
from app.infrastructure.repositories.in_memory_asset_repository import (
    InMemoryAssetRepository,
)


def _asset(name: str, created_at: datetime | None = None) -> LegalAsset:
    return LegalAsset(
        asset_name=name,
        asset_type="PDF",
        mime_type="application/pdf",
        file_size=1024,
        owner_id="u1",
        storage_key=f"key/{name}",
        encryption_algorithm="AES-256-GCM",
        created_at=created_at,
    )


def test_save_and_find_by_id() -> None:
    repo = InMemoryAssetRepository()
    asset = _asset("a.pdf")
    repo.save(asset)

    found = repo.find_by_id(str(asset.asset_id))
    assert found is not None
    assert found.asset_name == "a.pdf"


def test_find_by_id_missing_returns_none() -> None:
    repo = InMemoryAssetRepository()
    assert repo.find_by_id("nonexistent") is None


def test_find_all_newest_first() -> None:
    repo = InMemoryAssetRepository()
    older = _asset("older.pdf", datetime.now(UTC) - timedelta(minutes=10))
    newer = _asset("newer.pdf", datetime.now(UTC))
    repo.save(older)
    repo.save(newer)

    result = repo.find_all()
    assert [a.asset_name for a in result] == ["newer.pdf", "older.pdf"]


def test_delete_returns_true_and_false() -> None:
    repo = InMemoryAssetRepository()
    asset = _asset("a.pdf")
    repo.save(asset)

    assert repo.delete(str(asset.asset_id)) is True
    assert repo.delete(str(asset.asset_id)) is False
    assert repo.find_by_id(str(asset.asset_id)) is None


def test_save_updates_updated_at() -> None:
    repo = InMemoryAssetRepository()
    asset = _asset("a.pdf")
    repo.save(asset)
    before = asset.updated_at

    repo.save(asset)
    assert asset.updated_at >= before
