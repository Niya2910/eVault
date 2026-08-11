"""PostgreSQL-backed AccessKeyRepository for the Vault service."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID

from shared.database import Database
from sqlalchemy import insert, select, update

from app.domain.entities.access_key import AccessKeyRecord
from app.domain.repositories.access_key_repository import AccessKeyRepository
from app.infrastructure.postgres_tables import access_keys


class PostgresAccessKeyRepository(AccessKeyRepository):
    """Access keys backed by the shared PostgreSQL ``vault.access_keys``."""

    def __init__(self, database: Database) -> None:
        self._db = database

    def save(self, record: AccessKeyRecord) -> None:
        self._db.run(self._save(record))

    async def _save(self, record: AccessKeyRecord) -> None:
        stmt = insert(access_keys).values(
            {
                "key_id": UUID(record.key_id),
                "asset_id": UUID(record.asset_id),
                "key_digest": record.key_digest,
                "created_by": record.created_by,
                "created_at": record.created_at,
                "revoked_at": record.revoked_at,
                "anchor_transaction_id": record.anchor_transaction_id,
            }
        )
        async with self._db.session_factory() as session:
            try:
                await session.execute(stmt)
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    def find_by_digest(self, asset_id: str, digest: str) -> AccessKeyRecord | None:
        return cast(
            AccessKeyRecord | None, self._db.run(self._find_by_digest(asset_id, digest))
        )

    async def _find_by_digest(self, asset_id: str, digest: str) -> AccessKeyRecord | None:
        stmt = (
            select(access_keys)
            .where(
                access_keys.c.asset_id == UUID(asset_id),
                access_keys.c.key_digest == digest,
                access_keys.c.revoked_at.is_(None),
            )
            .limit(1)
        )
        async with self._db.session_factory() as session:
            result = await session.execute(stmt)
            row = result.mappings().first()
        return _access_key(row) if row is not None else None

    def list_for_asset(self, asset_id: str) -> list[AccessKeyRecord]:
        return cast(list[AccessKeyRecord], self._db.run(self._list_for_asset(asset_id)))

    async def _list_for_asset(self, asset_id: str) -> list[AccessKeyRecord]:
        stmt = (
            select(access_keys)
            .where(access_keys.c.asset_id == UUID(asset_id))
            .order_by(access_keys.c.created_at.desc())
        )
        async with self._db.session_factory() as session:
            result = await session.execute(stmt)
            rows = result.mappings().all()
        return [_access_key(row) for row in rows]

    def revoke_all(self, asset_id: str) -> int:
        return cast(int, self._db.run(self._revoke_all(asset_id)))

    async def _revoke_all(self, asset_id: str) -> int:
        stmt = (
            update(access_keys)
            .where(access_keys.c.asset_id == UUID(asset_id), access_keys.c.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC))
        )
        async with self._db.session_factory() as session:
            try:
                result = await session.execute(stmt)
                await session.commit()
            except Exception:
                await session.rollback()
                raise
        return int(result.rowcount or 0)


def _access_key(row: object) -> AccessKeyRecord:
    data: dict[str, Any] = dict(row.items())  # type: ignore[attr-defined]
    return AccessKeyRecord(
        key_id=str(data["key_id"]),
        asset_id=str(data["asset_id"]),
        key_digest=str(data["key_digest"]),
        created_by=str(data["created_by"]),
        created_at=data["created_at"],
        revoked_at=data["revoked_at"],
        anchor_transaction_id=(
            str(data["anchor_transaction_id"]) if data["anchor_transaction_id"] else None
        ),
    )


__all__ = ["PostgresAccessKeyRepository"]
