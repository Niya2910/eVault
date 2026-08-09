"""PostgreSQL-backed AssetRepository for the Vault service.

Implements the synchronous AssetRepository contract against an async SQLAlchemy
engine via the shared Database bridge. Transactions are scoped to a single
operation: each method opens its own session, commits on success, and rolls
back on error. No transaction is ever held open across MinIO I/O or any other
I/O performed by the caller.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import NAMESPACE_DNS, UUID, uuid5

from shared.database import Database
from sqlalchemy import delete as sa_delete
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.domain.entities.legal_asset import AssetStatus, IntegrityStatus, LegalAsset
from app.domain.repositories.asset_repository import AssetRepository
from app.infrastructure.postgres_tables import asset_versions, legal_assets


def _version_id(asset_id: UUID, asset_version: int) -> UUID:
    return uuid5(NAMESPACE_DNS, f"asset-version:{asset_id}:{asset_version}")


class PostgresAssetRepository(AssetRepository):
    """AssetRepository backed by the shared PostgreSQL ``vault.legal_assets``."""

    def __init__(self, database: Database) -> None:
        self._db = database

    def save(self, asset: LegalAsset) -> None:
        self._db.run(self._save(asset))

    async def _save(self, asset: LegalAsset) -> None:
        now = datetime.now(UTC)
        asset.updated_at = now
        payload = {
            "asset_id": asset.asset_id,
            "asset_name": asset.asset_name,
            "asset_type": asset.asset_type,
            "mime_type": asset.mime_type,
            "file_size": asset.file_size,
            "owner_id": asset.owner_id,
            "storage_key": asset.storage_key,
            "encryption_algorithm": asset.encryption_algorithm,
            "created_at": asset.created_at,
            "updated_at": now,
            "status": asset.status.value,
            "content_hash": asset.content_hash,
            "asset_version": asset.asset_version,
            "transaction_id": asset.transaction_id,
            "integrity_status": asset.integrity_status.value,
        }
        stmt = pg_insert(legal_assets).values(**payload)
        stmt = stmt.on_conflict_do_update(
            index_elements=[legal_assets.c.asset_id],
            set_={key: value for key, value in payload.items() if key != "asset_id"},
        )
        version_stmt = (
            pg_insert(asset_versions)
            .values(
                {
                    "version_id": _version_id(asset.asset_id, asset.asset_version),
                    "asset_id": asset.asset_id,
                    "content_hash": asset.content_hash or "",
                    "asset_version": asset.asset_version,
                    "created_at": now,
                }
            )
            .on_conflict_do_nothing(index_elements=[asset_versions.c.version_id])
        )
        async with self._db.session_factory() as session:
            try:
                await session.execute(stmt)
                await session.execute(version_stmt)
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    def find_by_id(self, asset_id: str) -> LegalAsset | None:
        return self._db.run(self._find_by_id(asset_id))

    async def _find_by_id(self, asset_id: str) -> LegalAsset | None:
        stmt = select(legal_assets).where(legal_assets.c.asset_id == UUID(asset_id))
        async with self._db.session_factory() as session:
            result = await session.execute(stmt)
            row = result.mappings().first()
        return _legacy_asset(row) if row else None

    def find_all(self) -> list[LegalAsset]:
        return self._db.run(self._find_all())

    async def _find_all(self) -> list[LegalAsset]:
        stmt = select(legal_assets).order_by(legal_assets.c.created_at.desc())
        async with self._db.session_factory() as session:
            result = await session.execute(stmt)
            rows = result.mappings().all()
        assets: list[LegalAsset] = []
        for row in rows:
            asset = _legacy_asset(row)
            if asset is not None:
                assets.append(asset)
        return assets

    def delete(self, asset_id: str) -> bool:
        return self._db.run(self._delete(asset_id))

    async def _delete(self, asset_id: str) -> bool:
        stmt = sa_delete(legal_assets).where(legal_assets.c.asset_id == UUID(asset_id))
        version_stmt = sa_delete(asset_versions).where(asset_versions.c.asset_id == UUID(asset_id))
        async with self._db.session_factory() as session:
            try:
                await session.execute(version_stmt)
                result = await session.execute(stmt)
                await session.commit()
            except Exception:
                await session.rollback()
                raise
        return (result.rowcount or 0) > 0  # type: ignore[attr-defined]


def _legacy_asset(row: object) -> LegalAsset | None:
    data: dict[str, Any] = dict(row.items())  # type: ignore[attr-defined]
    try:
        return LegalAsset(
            asset_name=str(data["asset_name"]),
            asset_type=str(data["asset_type"]),
            mime_type=str(data["mime_type"]),
            file_size=int(data["file_size"]),
            owner_id=str(data["owner_id"]),
            storage_key=str(data["storage_key"]),
            encryption_algorithm=str(data["encryption_algorithm"]),
            asset_id=data["asset_id"],
            created_at=data["created_at"],
            updated_at=data["updated_at"],
            status=AssetStatus(str(data["status"])),
            content_hash=str(data["content_hash"]) if data["content_hash"] else None,
            asset_version=int(data["asset_version"]),
            transaction_id=str(data["transaction_id"]) if data["transaction_id"] else None,
            integrity_status=IntegrityStatus(str(data["integrity_status"])),
        )
    except (KeyError, TypeError, ValueError):
        return None


__all__ = ["PostgresAssetRepository"]
