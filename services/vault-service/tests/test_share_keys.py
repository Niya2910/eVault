"""Tests for the Judge-authority access-key sharing workflow.

Covers: Judge-only key generation (digest-only storage, ledger anchor), the
content gate (staff, owner, or valid key), the unlock endpoint, and brute-force
lockout.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from io import BytesIO
from typing import cast

import jwt as pyjwt
import pytest
from fastapi.testclient import TestClient

from app.dependencies import assets as deps
from app.infrastructure.repositories.in_memory_access_key_repository import (
    InMemoryAccessKeyRepository,
)
from app.infrastructure.repositories.in_memory_asset_repository import (
    InMemoryAssetRepository,
)
from app.infrastructure.repositories.in_memory_audit_repository import (
    InMemoryAuditRepository,
)
from app.main import app
from app.services.asset_content_service import AssetContentService
from app.services.asset_upload_service import AssetUploadService
from app.services.audit_service import AuditService
from app.services.encryption_service import EncryptionService
from app.services.hash_service import HashService
from app.services.share_key_service import ShareKeyService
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


@dataclass
class World:
    repo: InMemoryAssetRepository
    storage: FakeStorageAdapter
    blockchain: FakeBlockchainAdapter
    uploader: AssetUploadService
    audit: AuditService
    share_keys: ShareKeyService
    content_service: AssetContentService


@pytest.fixture
def world() -> World:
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
    access_keys = ShareKeyService(
        repository=InMemoryAccessKeyRepository(),
        blockchain=blockchain,
        audit=audit,
    )
    content = AssetContentService(
        repository=repo,
        storage=storage,
        encryption=encryption,
        access_keys=access_keys,
    )
    return World(
        repo=repo,
        storage=storage,
        blockchain=blockchain,
        uploader=uploader,
        audit=audit,
        share_keys=access_keys,
        content_service=content,
    )


@pytest.fixture
def client(world: World) -> Iterator[TestClient]:
    app.dependency_overrides[deps.get_asset_upload_service] = lambda: world.uploader
    app.dependency_overrides[deps.get_access_key_service] = lambda: world.share_keys
    app.dependency_overrides[deps.get_asset_content_service] = lambda: world.content_service
    app.dependency_overrides[deps.get_asset_repository] = lambda: world.repo
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


def _upload(client: TestClient, content: bytes = b"judge evidence") -> dict[str, object]:
    response = client.post(
        "/assets/upload",
        files={"file": ("case.pdf", BytesIO(content), "application/pdf")},
        data={"owner_id": "judge-1"},
        headers=_bearer("JUDGE", user_id="judge-1"),
    )
    assert response.status_code == 201
    return cast(dict[str, object], response.json())


def test_judge_generates_access_key_returns_once(client: TestClient) -> None:
    asset_id = _upload(client)["asset_id"]
    response = client.post(
        f"/assets/{asset_id}/access-key", headers=_bearer("JUDGE", user_id="judge-1")
    )
    assert response.status_code == 201
    body = response.json()
    access_key = body["access_key"]
    assert len(access_key) >= 32
    assert body["asset_id"] == asset_id
    assert body["created_by"] == "judge-1"
    assert body["anchored"] is True
    assert body["anchor_transaction_id"].startswith("ak-")
    # digest is never exposed
    assert "digest" not in body


def test_only_judge_or_admin_may_generate_access_key(client: TestClient) -> None:
    asset_id = _upload(client)["asset_id"]
    for role in ("LAWYER", "CITIZEN"):
        response = client.post(f"/assets/{asset_id}/access-key", headers=_bearer(role))
        assert response.status_code == 403, f"{role} should be blocked"
    for role in ("JUDGE", "ADMIN"):
        response = client.post(
            f"/assets/{asset_id}/access-key", headers=_bearer(role, user_id="staff-1")
        )
        assert response.status_code == 201, f"{role} should be allowed to generate keys"


def test_staff_reads_content_without_key(client: TestClient) -> None:
    asset_id = _upload(client, b"confidential ruling")["asset_id"]
    for role in ("LAWYER", "JUDGE", "ADMIN"):
        response = client.get(f"/assets/{asset_id}/content", headers=_bearer(role))
        assert response.status_code == 200, f"{role} should be able to read content"


def test_non_owner_citizen_cannot_read_content_without_key(client: TestClient) -> None:
    asset_id = _upload(client, b"confidential ruling")["asset_id"]
    response = client.get(f"/assets/{asset_id}/content", headers=_bearer("CITIZEN"))
    assert response.status_code == 403


def test_lawyer_reads_content_with_correct_key(client: TestClient) -> None:
    asset_id = _upload(client, b"confidential ruling")["asset_id"]
    access_key = client.post(
        f"/assets/{asset_id}/access-key", headers=_bearer("JUDGE", user_id="judge-1")
    ).json()["access_key"]
    response = client.get(
        f"/assets/{asset_id}/content",
        headers={**_bearer("LAWYER", user_id="lawyer-1"), "X-Access-Key": access_key},
    )
    assert response.status_code == 200
    assert response.content == b"confidential ruling"


def test_non_owner_with_wrong_key_gets_403(client: TestClient) -> None:
    asset_id = _upload(client)["asset_id"]
    client.post(f"/assets/{asset_id}/access-key", headers=_bearer("JUDGE", user_id="judge-1"))
    response = client.get(
        f"/assets/{asset_id}/content",
        headers={**_bearer("CITIZEN"), "X-Access-Key": "x" * 43},
    )
    assert response.status_code == 403


def test_owner_reads_own_content_without_key(client: TestClient) -> None:
    asset_id = _upload(client, b"owner sees me")["asset_id"]
    response = client.get(
        f"/assets/{asset_id}/content", headers=_bearer("JUDGE", user_id="judge-1")
    )
    assert response.status_code == 200
    assert response.content == b"owner sees me"


def test_unlock_endpoint_validates_key_and_records_audit(
    client: TestClient, world: World
) -> None:
    asset_id = _upload(client)["asset_id"]
    access_key = client.post(
        f"/assets/{asset_id}/access-key", headers=_bearer("JUDGE", user_id="judge-1")
    ).json()["access_key"]
    response = client.post(
        f"/assets/{asset_id}/unlock",
        json={"access_key": access_key},
        headers=_bearer("LAWYER", user_id="lawyer-1"),
    )
    assert response.status_code == 200
    assert response.json()["asset_id"] == asset_id
    types = [e["event_type"] for e in world.audit.history(str(asset_id))]
    assert "ACCESS_KEY_GENERATED" in types
    assert "ACCESS_KEY_UNLOCKED" in types
    assert response.json()["key_id"] is not None


def test_unlock_with_wrong_key_is_forbidden(client: TestClient) -> None:
    asset_id = _upload(client)["asset_id"]
    client.post(f"/assets/{asset_id}/access-key", headers=_bearer("JUDGE", user_id="judge-1"))
    response = client.post(
        f"/assets/{asset_id}/unlock",
        json={"access_key": "nope-wrong-key-wrong-key-wrong"},
        headers=_bearer("LAWYER"),
    )
    assert response.status_code == 403


def test_unlock_lockout_after_repeated_failures(client: TestClient) -> None:
    asset_id = _upload(client)["asset_id"]
    client.post(f"/assets/{asset_id}/access-key", headers=_bearer("JUDGE", user_id="judge-1"))
    for _ in range(5):
        response = client.post(
            f"/assets/{asset_id}/unlock",
            json={"access_key": "bad-key"},
            headers=_bearer("LAWYER"),
        )
        assert response.status_code == 403
    response = client.post(
        f"/assets/{asset_id}/unlock",
        json={"access_key": "bad-key"},
        headers=_bearer("LAWYER"),
    )
    assert response.status_code == 429
    assert response.headers.get("retry-after") == "30"


def test_generate_key_requires_valid_bearer(client: TestClient) -> None:
    asset_id = _upload(client)["asset_id"]
    response = client.post(f"/assets/{asset_id}/access-key")
    assert response.status_code == 401
