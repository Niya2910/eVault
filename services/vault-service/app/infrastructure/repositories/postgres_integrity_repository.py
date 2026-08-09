"""PostgreSQL-backed IntegrityRepository for the Vault service.

Mirrors ledger registrations into the durable ``vault.integrity_records`` table
so integrity state survives restarts of the (in-memory) demo ledger service.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from shared.database import Database
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.domain.blockchain import IntegrityRecord, LedgerStatus
from app.domain.repositories.integrity_repository import IntegrityRepository
from app.infrastructure.postgres_tables import integrity_records


class PostgresIntegrityRepository(IntegrityRepository):
    """IntegrityRepository backed by ``vault.integrity_records``."""

    def __init__(self, database: Database, ledger_name: str = "demo-ledger-v1") -> None:
        self._db = database
        self._ledger_name = ledger_name

    def save(self, record: IntegrityRecord) -> None:
        self._db.run(self._save(record))

    async def _save(self, record: IntegrityRecord) -> None:
        if record.asset_id:
            asset_id_value: UUID | None = UUID(record.asset_id)
        else:
            asset_id_value = None
        if asset_id_value is None:
            raise ValueError("integrity record requires a valid asset_id")
        stmt = pg_insert(integrity_records).values(
            {
                "asset_id": asset_id_value,
                "content_hash": record.content_hash,
                "ledger_name": self._ledger_name,
                "transaction_id": record.transaction_id,
                "registration_state": record.status.value,
                "owner_id": record.owner_id,
                "asset_version": record.asset_version,
                "registered_at": record.timestamp,
            }
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=[integrity_records.c.asset_id],
            set_={
                "content_hash": record.content_hash,
                "ledger_name": self._ledger_name,
                "transaction_id": record.transaction_id,
                "registration_state": record.status.value,
                "owner_id": record.owner_id,
                "asset_version": record.asset_version,
                "registered_at": record.timestamp,
            },
        )
        async with self._db.session_factory() as session:
            try:
                await session.execute(stmt)
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    def find_by_asset_id(self, asset_id: str) -> IntegrityRecord | None:
        return self._db.run(self._find_by_asset_id(asset_id))

    async def _find_by_asset_id(self, asset_id: str) -> IntegrityRecord | None:
        stmt = select(integrity_records).where(integrity_records.c.asset_id == UUID(asset_id))
        async with self._db.session_factory() as session:
            result = await session.execute(stmt)
            row = result.mappings().first()
        return _integrity_record(row) if row else None


def _integrity_record(row: object) -> IntegrityRecord | None:
    data: dict[str, Any] = dict(row.items())  # type: ignore[attr-defined]
    try:
        return IntegrityRecord(
            transaction_id=str(data["transaction_id"]),
            asset_id=str(data["asset_id"]),
            content_hash=str(data["content_hash"]),
            owner_id=str(data["owner_id"]),
            asset_version=int(data["asset_version"]),
            timestamp=data["registered_at"] or datetime.now(UTC),
            status=LedgerStatus(str(data["registration_state"])),
        )
    except (KeyError, TypeError, ValueError):
        return None


__all__ = ["PostgresIntegrityRepository"]
