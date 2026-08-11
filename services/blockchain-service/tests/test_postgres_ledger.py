"""Live integration tests for the durable PostgreSQL ledger adapter.

Exercises ``PostgresLedgerAdapter`` against a real PostgreSQL. Skipped unless
``POSTGRES_TEST_URL`` is set::

    docker compose up -d postgres
    python -m alembic -c infrastructure/postgres/alembic.ini upgrade head
    $env:POSTGRES_TEST_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/justicechain"
    pytest services/blockchain-service -k postgres
"""

from __future__ import annotations

import os
import uuid

import pytest
import sqlalchemy as sa

from app.domain.ledger import IntegrityRecord, deterministic_transaction_id
from app.infrastructure.postgres_ledger import PostgresLedgerAdapter, ledger_records

POSTGRES_TEST_URL = os.getenv("POSTGRES_TEST_URL")

pytestmark = [
    pytest.mark.skipif(not POSTGRES_TEST_URL, reason="POSTGRES_TEST_URL not set"),
]


@pytest.fixture()
def adapter() -> PostgresLedgerAdapter:
    assert POSTGRES_TEST_URL is not None
    return PostgresLedgerAdapter(
        database_url=POSTGRES_TEST_URL,
        secret_key="test-ledger-signature-key",
        ledger_name="test-ledger-v1",
    )


def _clean(adapter: PostgresLedgerAdapter) -> None:
    async def go() -> None:
        async with adapter._db.session_factory() as session:
            await session.execute(sa.delete(ledger_records))
            await session.commit()

    adapter._db.run(go())


def test_registered_record_roundtrip(adapter: PostgresLedgerAdapter) -> None:
    _clean(adapter)
    asset_id = str(uuid.uuid4())
    record = adapter.register_integrity_record(
        asset_id=asset_id,
        content_hash="abc123",
        owner_id="judge-1",
        asset_version=1,
    )
    assert isinstance(record, IntegrityRecord)
    assert record.transaction_id == deterministic_transaction_id(asset_id, "abc123", 1)

    fetched = adapter.get_integrity_record(asset_id)
    assert fetched is not None
    assert fetched.content_hash == "abc123"
    assert fetched.owner_id == "judge-1"
    assert fetched.asset_version == 1
    assert fetched.transaction_id == record.transaction_id


def test_verify_integrity_matches_registered_hash(adapter: PostgresLedgerAdapter) -> None:
    _clean(adapter)
    asset_id = str(uuid.uuid4())
    adapter.register_integrity_record(
        asset_id=asset_id,
        content_hash="right",
        owner_id="o",
        asset_version=1,
    )
    assert adapter.verify_integrity(asset_id, "right") is True
    assert adapter.verify_integrity(asset_id, "tampered") is False
    assert adapter.verify_integrity("missing-asset", "right") is False


def test_tampered_record_detected_via_signature(adapter: PostgresLedgerAdapter) -> None:
    _clean(adapter)
    asset_id = str(uuid.uuid4())
    adapter.register_integrity_record(
        asset_id=asset_id,
        content_hash="original",
        owner_id="o",
        asset_version=1,
    )

    async def tamper() -> None:
        async with adapter._db.session_factory() as session:
            stmt = (
                sa.update(ledger_records)
                .where(ledger_records.c.asset_id == asset_id)
                .values(content_hash="forged")
            )
            await session.execute(stmt)
            await session.commit()

    adapter._db.run(tamper())
    assert adapter.verify_integrity(asset_id, "forged") is False
    assert adapter.verify_integrity(asset_id, "original") is False


def test_re_registration_overwrites_with_newer_version(adapter: PostgresLedgerAdapter) -> None:
    _clean(adapter)
    asset_id = str(uuid.uuid4())
    adapter.register_integrity_record(
        asset_id=asset_id, content_hash="v1", owner_id="o", asset_version=1
    )
    record = adapter.register_integrity_record(
        asset_id=asset_id, content_hash="v2", owner_id="o", asset_version=2
    )
    fetched = adapter.get_integrity_record(asset_id)
    assert fetched is not None
    assert fetched.content_hash == "v2"
    assert fetched.asset_version == 2
    assert fetched.transaction_id == record.transaction_id
