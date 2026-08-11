"""Durable PostgreSQL ledger adapter for the Blockchain Service.

The ``PostgresLedgerAdapter`` replaces the volatile ``DemoLedgerAdapter`` with a
persistent, tamper-evident ledger anchored in the shared PostgreSQL database.
Every committed record carries a keyed HMAC-SHA256 signature computed over its
canonical fields; ``verify_integrity`` re-derives that signature so direct
edits to the ``blockchain.ledger_records`` table are detected as tampering.

Records survive container restarts, and the adapter implements the same
``BlockchainAdapter`` contract as the demo ledger, so no service-level code
needs to change.
"""

from __future__ import annotations

import hashlib
import hmac
from datetime import UTC, datetime
from typing import Any

import sqlalchemy as sa
from shared.database import Database
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.domain.ledger import (
    AccessKeyRecord,
    BlockchainAdapter,
    IntegrityRecord,
    LedgerStatus,
    deterministic_access_key_id,
    deterministic_transaction_id,
)

ledger_records = sa.Table(
    "ledger_records",
    sa.MetaData(),
    sa.Column("ledger_name", sa.Text(), nullable=False),
    sa.Column("asset_id", sa.Text(), primary_key=True),
    sa.Column("content_hash", sa.Text(), nullable=False),
    sa.Column("owner_id", sa.Text(), nullable=False),
    sa.Column("asset_version", sa.Integer(), nullable=False),
    sa.Column("transaction_id", sa.Text(), nullable=False),
    sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
    sa.Column("signature", sa.Text(), nullable=False),
    schema="blockchain",
)

access_key_records = sa.Table(
    "access_key_records",
    sa.MetaData(),
    sa.Column("ledger_name", sa.Text(), nullable=False),
    sa.Column("asset_id", sa.Text(), primary_key=True),
    sa.Column("key_digest", sa.Text(), nullable=False),
    sa.Column("actor_user_id", sa.Text(), nullable=False),
    sa.Column("transaction_id", sa.Text(), nullable=False),
    sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
    sa.Column("signature", sa.Text(), nullable=False),
    schema="blockchain",
)


class PostgresLedgerAdapter(BlockchainAdapter):
    """``BlockchainAdapter`` backed by ``blockchain.ledger_records``.

    Uses the shared async database bridge so repository-style code keeps sync
    signatures while the underlying storage is fully asynchronous.
    """

    def __init__(
        self,
        database_url: str,
        secret_key: str,
        ledger_name: str = "demo-ledger-v1",
    ) -> None:
        self._db = Database(database_url)
        self._secret_key = secret_key.encode()
        self._ledger_name = ledger_name

    # ------------------------------------------------------------------ utils
    def _signature(self, record: IntegrityRecord) -> str:
        message = (
            f"{record.asset_id}:{record.content_hash}:{record.owner_id}:"
            f"{record.asset_version}:{record.transaction_id}:"
            f"{record.timestamp.isoformat()}"
        ).encode()
        return hmac.new(self._secret_key, message, hashlib.sha256).hexdigest()

    def _to_domain(self, row: Any) -> IntegrityRecord:
        timestamp = row[ledger_records.c.timestamp]
        if timestamp is None:
            timestamp = datetime.now(UTC)
        return IntegrityRecord(
            transaction_id=str(row[ledger_records.c.transaction_id]),
            asset_id=str(row[ledger_records.c.asset_id]),
            content_hash=str(row[ledger_records.c.content_hash]),
            owner_id=str(row[ledger_records.c.owner_id]),
            asset_version=int(row[ledger_records.c.asset_version]),
            timestamp=timestamp,
            status=LedgerStatus.COMMITTED,
        )

    # --------------------------------------------------- BlockchainAdapter API
    def register_integrity_record(
        self,
        *,
        asset_id: str,
        content_hash: str,
        owner_id: str,
        asset_version: int,
    ) -> IntegrityRecord:
        return self._db.run(
            self._register_integrity_record(
                asset_id=asset_id,
                content_hash=content_hash,
                owner_id=owner_id,
                asset_version=asset_version,
            )
        )

    async def _register_integrity_record(
        self,
        *,
        asset_id: str,
        content_hash: str,
        owner_id: str,
        asset_version: int,
    ) -> IntegrityRecord:
        record = IntegrityRecord(
            transaction_id=deterministic_transaction_id(asset_id, content_hash, asset_version),
            asset_id=asset_id,
            content_hash=content_hash,
            owner_id=owner_id,
            asset_version=asset_version,
            timestamp=datetime.now(UTC),
            status=LedgerStatus.COMMITTED,
        )
        signature = self._signature(record)
        values = {
            "ledger_name": self._ledger_name,
            "asset_id": asset_id,
            "content_hash": content_hash,
            "owner_id": owner_id,
            "asset_version": asset_version,
            "transaction_id": record.transaction_id,
            "timestamp": record.timestamp,
            "signature": signature,
        }
        stmt = pg_insert(ledger_records).values(values)
        stmt = stmt.on_conflict_do_update(
            index_elements=[ledger_records.c.asset_id],
            set_={
                "ledger_name": self._ledger_name,
                "content_hash": content_hash,
                "owner_id": owner_id,
                "asset_version": asset_version,
                "transaction_id": record.transaction_id,
                "timestamp": record.timestamp,
                "signature": signature,
            },
        )
        async with self._db.session_factory() as session:
            try:
                await session.execute(stmt)
                await session.commit()
            except Exception:
                await session.rollback()
                raise
        return record

    def get_integrity_record(self, asset_id: str) -> IntegrityRecord | None:
        return self._db.run(self._get_integrity_record(asset_id))

    async def _get_integrity_record(self, asset_id: str) -> IntegrityRecord | None:
        stmt = sa.select(ledger_records).where(ledger_records.c.asset_id == asset_id)
        async with self._db.session_factory() as session:
            result = await session.execute(stmt)
            row = result.mappings().first()
        return self._to_domain(row) if row is not None else None

    def verify_integrity(self, asset_id: str, content_hash: str) -> bool:
        return self._db.run(self._verify_integrity(asset_id, content_hash))

    async def _verify_integrity(self, asset_id: str, content_hash: str) -> bool:
        stmt = sa.select(ledger_records).where(ledger_records.c.asset_id == asset_id)
        async with self._db.session_factory() as session:
            result = await session.execute(stmt)
            row = result.mappings().first()
        if row is None:
            return False
        record = self._to_domain(row)
        expected = self._signature(record)
        if not hmac.compare_digest(expected, str(row[ledger_records.c.signature])):
            return False
        return record.content_hash == content_hash

    # ------------------------------------------------------ access-key anchors
    def record_access_key(
        self,
        *,
        asset_id: str,
        key_digest: str,
        actor_user_id: str,
    ) -> AccessKeyRecord:
        return self._db.run(
            self._record_access_key(
                asset_id=asset_id,
                key_digest=key_digest,
                actor_user_id=actor_user_id,
            )
        )

    async def _record_access_key(
        self,
        *,
        asset_id: str,
        key_digest: str,
        actor_user_id: str,
    ) -> AccessKeyRecord:
        record = AccessKeyRecord(
            transaction_id=deterministic_access_key_id(asset_id, key_digest),
            asset_id=asset_id,
            key_digest=key_digest,
            actor_user_id=actor_user_id,
            timestamp=datetime.now(UTC),
            status=LedgerStatus.COMMITTED,
        )
        message = (
            f"{record.asset_id}:{record.key_digest}:{record.actor_user_id}:"
            f"{record.transaction_id}:{record.timestamp.isoformat()}"
        ).encode()
        signature = hmac.new(self._secret_key, message, hashlib.sha256).hexdigest()
        values = {
            "ledger_name": self._ledger_name,
            "asset_id": asset_id,
            "key_digest": key_digest,
            "actor_user_id": actor_user_id,
            "transaction_id": record.transaction_id,
            "timestamp": record.timestamp,
            "signature": signature,
        }
        stmt = pg_insert(access_key_records).values(values)
        stmt = stmt.on_conflict_do_update(
            index_elements=[access_key_records.c.asset_id],
            set_={
                "ledger_name": self._ledger_name,
                "key_digest": key_digest,
                "actor_user_id": actor_user_id,
                "transaction_id": record.transaction_id,
                "timestamp": record.timestamp,
                "signature": signature,
            },
        )
        async with self._db.session_factory() as session:
            try:
                await session.execute(stmt)
                await session.commit()
            except Exception:
                await session.rollback()
                raise
        return record

    def get_access_key_record(self, asset_id: str) -> AccessKeyRecord | None:
        return self._db.run(self._get_access_key_record(asset_id))

    async def _get_access_key_record(self, asset_id: str) -> AccessKeyRecord | None:
        stmt = sa.select(access_key_records).where(access_key_records.c.asset_id == asset_id)
        async with self._db.session_factory() as session:
            result = await session.execute(stmt)
            row = result.mappings().first()
        if row is None:
            return None
        return AccessKeyRecord(
            transaction_id=str(row[access_key_records.c.transaction_id]),
            asset_id=str(row[access_key_records.c.asset_id]),
            key_digest=str(row[access_key_records.c.key_digest]),
            actor_user_id=str(row[access_key_records.c.actor_user_id]),
            timestamp=row[access_key_records.c.timestamp] or datetime.now(UTC),
            status=LedgerStatus.COMMITTED,
        )


__all__ = ["PostgresLedgerAdapter", "access_key_records", "ledger_records"]
