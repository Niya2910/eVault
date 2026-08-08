"""Tests for the in-memory demo ledger adapter."""

from app.domain.ledger import IntegrityRecord, deterministic_transaction_id
from app.infrastructure.demo_ledger import DemoLedgerAdapter


def test_register_creates_committed_record() -> None:
    ledger = DemoLedgerAdapter()
    record = ledger.register_integrity_record(
        asset_id="asset-1",
        content_hash="abc123",
        owner_id="judge-1",
        asset_version=1,
    )
    assert isinstance(record, IntegrityRecord)
    assert record.status.value == "COMMITTED"
    assert record.asset_id == "asset-1"
    assert record.content_hash == "abc123"
    assert record.owner_id == "judge-1"
    assert record.asset_version == 1
    assert record.timestamp is not None


def test_transaction_id_is_deterministic() -> None:
    ledger = DemoLedgerAdapter()
    r1 = ledger.register_integrity_record(
        asset_id="asset-1", content_hash="aaa", owner_id="o", asset_version=1
    )
    r2 = ledger.register_integrity_record(
        asset_id="asset-1", content_hash="aaa", owner_id="o", asset_version=1
    )
    assert r1.transaction_id == r2.transaction_id
    assert r1.transaction_id.startswith("txn-")


def test_transaction_id_differs_for_different_version() -> None:
    ledger = DemoLedgerAdapter()
    r1 = ledger.register_integrity_record(
        asset_id="asset-1", content_hash="aaa", owner_id="o", asset_version=1
    )
    r2 = ledger.register_integrity_record(
        asset_id="asset-1", content_hash="bbb", owner_id="o", asset_version=2
    )
    assert r1.transaction_id != r2.transaction_id
    assert r1.transaction_id == deterministic_transaction_id("asset-1", "aaa", 1)


def test_get_record_returns_none_when_absent() -> None:
    ledger = DemoLedgerAdapter()
    assert ledger.get_integrity_record("missing") is None


def test_verify_integrity_roundtrip() -> None:
    ledger = DemoLedgerAdapter()
    ledger.register_integrity_record(
        asset_id="asset-1", content_hash="abc123", owner_id="o", asset_version=1
    )
    assert ledger.verify_integrity("asset-1", "abc123") is True
    assert ledger.verify_integrity("asset-1", "tampered") is False
    assert ledger.verify_integrity("missing", "abc123") is False


def test_ledger_entry_overwrites_same_asset_with_newer_record() -> None:
    ledger = DemoLedgerAdapter()
    ledger.register_integrity_record(
        asset_id="asset-1", content_hash="v1", owner_id="o", asset_version=1
    )
    ledger.register_integrity_record(
        asset_id="asset-1", content_hash="v2", owner_id="o", asset_version=2
    )
    assert ledger.count() == 1
    record = ledger.get_integrity_record("asset-1")
    assert record is not None
    assert record.content_hash == "v2"
    assert record.asset_version == 2
