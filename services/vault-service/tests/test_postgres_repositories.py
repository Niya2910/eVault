"""Live integration tests for the Vault service Postgres repositories.

Exercises the durable AssetRepository, AuditRepository and IntegrityRepository
against a real PostgreSQL. Skipped unless ``POSTGRES_TEST_URL`` is set::

    docker compose up -d postgres
    python -m alembic -c infrastructure/postgres/alembic.ini upgrade head
    $env:POSTGRES_TEST_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/justicechain"
    pytest services/vault-service -k postgres
"""

from __future__ import annotations

import os
import uuid
from datetime import UTC, datetime

import pytest
from shared.database import Database

from app.domain.blockchain import IntegrityRecord, LedgerStatus
from app.domain.entities.access_key import AccessKeyRecord
from app.domain.entities.asset_audit_event import AssetAuditEvent, AuditEventType
from app.domain.entities.legal_asset import AssetStatus, IntegrityStatus, LegalAsset
from app.infrastructure.repositories.postgres_access_key_repository import (
    PostgresAccessKeyRepository,
)
from app.infrastructure.repositories.postgres_asset_repository import (
    PostgresAssetRepository,
)
from app.infrastructure.repositories.postgres_audit_repository import (
    PostgresAuditRepository,
)
from app.infrastructure.repositories.postgres_integrity_repository import (
    PostgresIntegrityRepository,
)

POSTGRES_TEST_URL = os.getenv("POSTGRES_TEST_URL")

pytestmark = [
    pytest.mark.skipif(not POSTGRES_TEST_URL, reason="POSTGRES_TEST_URL not set"),
]


@pytest.fixture()
def db() -> Database:
    assert POSTGRES_TEST_URL is not None
    return Database(POSTGRES_TEST_URL)


@pytest.fixture()
def asset_repo(db: Database) -> PostgresAssetRepository:
    return PostgresAssetRepository(db)


@pytest.fixture()
def audit_repo(db: Database) -> PostgresAuditRepository:
    return PostgresAuditRepository(db)


@pytest.fixture()
def integrity_repo(db: Database) -> PostgresIntegrityRepository:
    return PostgresIntegrityRepository(db)


@pytest.fixture()
def access_key_repo(db: Database) -> PostgresAccessKeyRepository:
    return PostgresAccessKeyRepository(db)


def _make_asset() -> LegalAsset:
    asset_id = uuid.uuid4()
    return LegalAsset(
        asset_name="persistence-case.pdf",
        asset_type="legal_document",
        mime_type="application/pdf",
        file_size=1234,
        owner_id="owner",
        storage_key=f"{asset_id}/persistence-case.pdf",
        encryption_algorithm="AES-256-GCM",
        asset_id=asset_id,
        content_hash="sha256:live-check",
        transaction_id="txn-live-1",
        integrity_status=IntegrityStatus.REGISTERED,
        status=AssetStatus.STORED,
    )


def test_asset_save_find_delete_round_trip(asset_repo: PostgresAssetRepository) -> None:
    asset = _make_asset()
    asset_repo.save(asset)
    fetched = asset_repo.find_by_id(str(asset.asset_id))
    assert fetched is not None
    for key, value in asset.to_dict().items():
        if key not in {"created_at", "updated_at"}:
            assert fetched.to_dict()[key] == value
    assert asset_repo.find_all() != []
    assert asset_repo.delete(str(asset.asset_id)) is True
    assert asset_repo.find_by_id(str(asset.asset_id)) is None


def test_asset_save_is_idempotent_upsert(asset_repo: PostgresAssetRepository) -> None:
    asset = _make_asset()
    asset_repo.save(asset)
    asset_repo.save(asset)
    fetched = asset_repo.find_by_id(str(asset.asset_id))
    assert fetched is not None
    assert fetched.asset_id == asset.asset_id


def test_audit_append_and_order(audit_repo: PostgresAuditRepository) -> None:
    asset_id = str(uuid.uuid4())
    audit_repo.append(
        AssetAuditEvent(
            event_type=AuditEventType.ASSET_UPLOADED,
            actor_user_id="owner",
            asset_id=asset_id,
            metadata={"key": "value"},
        )
    )
    audit_repo.append(
        AssetAuditEvent(
            event_type=AuditEventType.INTEGRITY_REGISTERED,
            actor_user_id="owner",
            asset_id=asset_id,
            metadata={"key2": "value2"},
        )
    )
    events = audit_repo.list_for_asset(asset_id)
    assert len(events) == 2
    assert events[0].event_type == AuditEventType.INTEGRITY_REGISTERED
    assert events[1].event_type == AuditEventType.ASSET_UPLOADED
    assert events[1].metadata.get("key") == "value"


def test_integrity_record_round_trip(
    integrity_repo: PostgresIntegrityRepository,
) -> None:
    record = IntegrityRecord(
        transaction_id="txn-live-1",
        asset_id=str(uuid.uuid4()),
        content_hash="sha256:live-check",
        owner_id="owner",
        asset_version=1,
        timestamp=datetime.now(UTC),
        status=LedgerStatus.COMMITTED,
    )
    integrity_repo.save(record)
    fetched = integrity_repo.find_by_asset_id(record.asset_id)
    assert fetched is not None
    assert fetched.transaction_id == record.transaction_id
    assert fetched.content_hash == record.content_hash
    assert fetched.status == LedgerStatus.COMMITTED


def test_access_key_save_find_revoke_round_trip(
    access_key_repo: PostgresAccessKeyRepository,
) -> None:
    asset_id = str(uuid.uuid4())
    record = AccessKeyRecord(
        asset_id=asset_id,
        key_digest="sha256:blinded-key-digest",
        created_by="judge-1",
        anchor_transaction_id="ak-txn-1",
    )
    access_key_repo.save(record)

    fetched = access_key_repo.find_by_digest(asset_id, record.key_digest)
    assert fetched is not None
    assert fetched.key_id == record.key_id
    assert fetched.asset_id == asset_id
    assert fetched.created_by == "judge-1"
    assert fetched.anchor_transaction_id == "ak-txn-1"
    assert fetched.revoked is False

    listed = access_key_repo.list_for_asset(asset_id)
    assert len(listed) == 1
    assert listed[0].key_digest == record.key_digest

    assert access_key_repo.revoke_all(asset_id) == 1
    assert access_key_repo.find_by_digest(asset_id, record.key_digest) is None
    assert access_key_repo.revoke_all(asset_id) == 0


def test_access_key_digest_is_scoped_to_asset(
    access_key_repo: PostgresAccessKeyRepository,
) -> None:
    asset_id = str(uuid.uuid4())
    other_asset_id = str(uuid.uuid4())
    digest = "sha256:scoped-digest"
    access_key_repo.save(AccessKeyRecord(asset_id=asset_id, key_digest=digest))

    assert access_key_repo.find_by_digest(asset_id, digest) is not None
    assert access_key_repo.find_by_digest(other_asset_id, digest) is None
    assert access_key_repo.list_for_asset(other_asset_id) == []
