"""Tests for Vault asset integrity verification and audit events."""

from datetime import UTC, datetime, timedelta
from io import BytesIO

import jwt as pyjwt
import pytest
from fastapi.testclient import TestClient

from app.dependencies import assets as deps
from app.infrastructure.repositories.in_memory_asset_repository import (
    InMemoryAssetRepository,
)
from app.infrastructure.repositories.in_memory_audit_repository import (
    InMemoryAuditRepository,
)
from app.main import app
from app.services.asset_upload_service import AssetUploadService
from app.services.asset_verification_service import AssetVerificationService, VerifyStatus
from app.services.audit_service import AuditService
from app.services.encryption_service import EncryptionService
from app.services.hash_service import HashService
from tests.fakes import FakeBlockchainAdapter, FakeStorageAdapter

KEY = b"0123456789abcdef0123456789abcdef"


def _bearer(role: str, user_id: str = "u-1") -> dict[str, str]:
    now = datetime.now(UTC)
    token = pyjwt.encode(
        {
            "user_id": user_id,
            "email": f"{role.lower()}@justicechain.local",
            "role": role,
            "organization_id": None,
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(hours=1)).timestamp()),
        },
        "justicechain-dev-jwt-secret-change-me",
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def world() -> dict[str, object]:
    repo = InMemoryAssetRepository()
    storage = FakeStorageAdapter()
    encryption = EncryptionService(KEY)
    blockchain = FakeBlockchainAdapter()
    audit = AuditService(InMemoryAuditRepository())
    hash_service = HashService()
    uploader = AssetUploadService(
        repository=repo,
        storage=storage,
        encryption=encryption,
        blockchain=blockchain,
        hash_service=hash_service,
        audit=audit,
    )
    verifier = AssetVerificationService(
        repository=repo,
        storage=storage,
        encryption=encryption,
        blockchain=blockchain,
        hash_service=hash_service,
        audit=audit,
    )
    return {
        "repo": repo,
        "storage": storage,
        "blockchain": blockchain,
        "uploader": uploader,
        "verifier": verifier,
        "audit": audit,
        "hash_service": hash_service,
    }


@pytest.fixture
def client(world: dict[str, object]) -> TestClient:
    app.dependency_overrides[deps.get_asset_upload_service] = lambda: world["uploader"]
    app.dependency_overrides[deps.get_asset_repository] = lambda: world["repo"]
    app.dependency_overrides[deps.get_asset_verification_service] = lambda: world["verifier"]
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


def _upload(
    client: TestClient, content: bytes = b"original evidence", name: str = "case.pdf"
) -> dict[str, object]:
    response = client.post(
        "/assets/upload",
        files={"file": (name, BytesIO(content), "application/pdf")},
        data={"owner_id": "judge-1"},
        headers=_bearer("JUDGE", user_id="judge-1"),
    )
    assert response.status_code == 201
    return response.json()


def test_upload_anchors_sha256_and_records_transaction(client: TestClient) -> None:
    body = _upload(client, b"evidence bytes")
    assert body["content_hash"] == HashService().sha256_hex(b"evidence bytes")
    assert body["transaction_id"].startswith("txn-")
    assert body["integrity_status"] == "REGISTERED"
    assert body["asset_version"] == 1


def test_integrity_endpoint_returns_ledger_snapshot(client: TestClient) -> None:
    asset_id = _upload(client)["asset_id"]
    response = client.get(f"/assets/{asset_id}/integrity", headers=_bearer("JUDGE"))
    assert response.status_code == 200
    body = response.json()
    assert body["asset_id"] == asset_id
    assert body["algorithm"] == "SHA-256"
    assert body["content_hash"] is not None
    assert body["transaction_id"].startswith("txn-")
    assert body["integrity_status"] == "REGISTERED"


def test_verify_returns_verified_when_hash_matches(client: TestClient) -> None:
    asset_id = _upload(client, b"original")["asset_id"]
    response = client.post(
        f"/assets/{asset_id}/verify", headers=_bearer("JUDGE", user_id="judge-1")
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == VerifyStatus.VERIFIED.value
    assert body["actual_hash"] == HashService().sha256_hex(b"original")
    assert body["record"]["transaction_id"].startswith("txn-")
    assert body["verifier_user_id"] == "judge-1"


def test_verify_returns_failed_when_hash_mismatches(
    client: TestClient, world: dict[str, object]
) -> None:
    asset_id = _upload(client, b"original")["asset_id"]
    record = world["blockchain"].get_integrity_record(asset_id)
    assert record is not None
    storage = world["storage"]
    repo = world["repo"]
    asset = repo.find_by_id(asset_id)
    assert asset is not None
    blob = storage.download(asset.storage_key)
    tampered = EncryptionService(KEY).encrypt_to_blob(b"tampered content")
    storage.upload(asset.storage_key, tampered)
    assert blob != tampered
    response = client.post(f"/assets/{asset_id}/verify", headers=_bearer("JUDGE", user_id="u2"))
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == VerifyStatus.FAILED.value
    assert body["actual_hash"] != body["expected_hash"]


def test_verify_missing_asset_404(client: TestClient) -> None:
    response = client.post("/assets/nope/verify", headers=_bearer("ADMIN"))
    assert response.status_code == 404


def test_verify_authorization_gap_closed(client: TestClient) -> None:
    own = client.post(
        "/assets/upload",
        files={"file": ("own.pdf", BytesIO(b"own"), "application/pdf")},
        headers=_bearer("CITIZEN", user_id="citizen-a"),
    ).json()["asset_id"]
    other = client.post(
        "/assets/upload",
        files={"file": ("other.pdf", BytesIO(b"other"), "application/pdf")},
        headers=_bearer("CITIZEN", user_id="citizen-b"),
    ).json()["asset_id"]

    # Anonymous caller -> 401
    assert client.post(f"/assets/{own}/verify").status_code == 401

    # Spoofed actor header must no longer grant access
    assert (
        client.post(f"/assets/{other}/verify", headers={"X-Actor-User-Id": "citizen-a"}).status_code
        == 401
    )

    # Citizen A verifying Citizen B's asset -> 403
    assert (
        client.post(
            f"/assets/{other}/verify", headers=_bearer("CITIZEN", user_id="citizen-a")
        ).status_code
        == 403
    )

    # Citizen A verifying their own asset -> 200
    assert (
        client.post(
            f"/assets/{own}/verify", headers=_bearer("CITIZEN", user_id="citizen-a")
        ).status_code
        == 200
    )

    # Admin verifying a citizen asset -> preserved 200
    assert client.post(f"/assets/{other}/verify", headers=_bearer("ADMIN")).status_code == 200


def test_audit_trail_lists_events_newest_first(client: TestClient) -> None:
    asset_id = _upload(client)["asset_id"]
    client.post(f"/assets/{asset_id}/verify", headers=_bearer("JUDGE", user_id="judge-1"))
    response = client.get(f"/assets/{asset_id}/audit", headers=_bearer("JUDGE"))
    assert response.status_code == 200
    events = response.json()["events"]
    types = [event["event_type"] for event in events]
    assert "ASSET_UPLOADED" in types
    assert "INTEGRITY_REGISTERED" in types
    assert types[0] == "INTEGRITY_VERIFIED"
    assert all(event["asset_id"] == asset_id for event in events)
    assert events[0]["actor_user_id"] == "judge-1"


def test_metadata_idor_matrix(client: TestClient) -> None:
    mine = _upload(client, b"mine", name="mine.pdf")["asset_id"]
    theirs = _upload(client, b"theirs", name="theirs.pdf")["asset_id"]
    admin_uploaded = client.post(
        "/assets/upload",
        files={"file": ("admin.pdf", BytesIO(b"admin"), "application/pdf")},
        data={"owner_id": "admin-1"},
        headers=_bearer("ADMIN", user_id="admin-1"),
    )
    admin_asset = admin_uploaded.json()["asset_id"]

    # Citizen A accessing own asset -> 200 on all metadata endpoints
    for path in (mine, f"{mine}/integrity", f"{mine}/audit"):
        r = client.get(f"/assets/{path}", headers=_bearer("CITIZEN", user_id="judge-1"))
        assert r.status_code == 200, f"own asset {path} -> {r.status_code}"

    # Citizen B holding another citizen's asset -> 403
    for path in (mine, f"{mine}/integrity", f"{mine}/audit"):
        r = client.get(f"/assets/{path}", headers=_bearer("CITIZEN", user_id="citizen-b"))
        assert r.status_code == 403, f"other citizen {path} -> {r.status_code}"

    # Citizen B on an admin asset -> 403
    for path in (admin_asset, f"{admin_asset}/integrity", f"{admin_asset}/audit"):
        r = client.get(f"/assets/{path}", headers=_bearer("CITIZEN", user_id="citizen-b"))
        assert r.status_code == 403, f"admin asset {path} -> {r.status_code}"

    # Admin (staff) on a citizen asset -> preserved 200 on all metadata endpoints
    for path in (mine, f"{mine}/integrity", f"{mine}/audit"):
        r = client.get(f"/assets/{path}", headers=_bearer("ADMIN", user_id="admin-1"))
        assert r.status_code == 200, f"staff {path} -> {r.status_code}"

    # No JWT -> 401 on all metadata endpoints
    for path in (mine, f"{mine}/integrity", f"{mine}/audit"):
        r = client.get(f"/assets/{path}")
        assert r.status_code == 401, f"anonymous {path} -> {r.status_code}"

    # Nonexistent asset still 404 for an authorized caller
    r = client.get("/assets/00000000-0000-0000-0000-000000000000", headers=_bearer("ADMIN"))
    assert r.status_code == 404
    assert theirs is not None


def test_upload_ledger_failure_marks_trust_registration_failed(
    world: dict[str, object],
) -> None:
    blockchain = world["blockchain"]
    blockchain.fail_next_register = True
    uploader = world["uploader"]
    asset = uploader.upload(
        filename="b.pdf",
        mime_type="application/pdf",
        data=BytesIO(b"data"),
        owner_id="owner",
    )
    assert asset.status.value == "TRUST_REGISTRATION_FAILED"
