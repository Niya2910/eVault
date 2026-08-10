"""Unit and integration tests for the Vault asset upload pipeline."""

from datetime import UTC, datetime, timedelta
from io import BytesIO

import jwt as pyjwt
import pytest
from fastapi.testclient import TestClient

from app.dependencies import assets as deps
from app.domain.exceptions import FileTooLargeError, StorageError, UnsupportedFileTypeError
from app.infrastructure.repositories.in_memory_asset_repository import (
    InMemoryAssetRepository,
)
from app.infrastructure.repositories.in_memory_audit_repository import (
    InMemoryAuditRepository,
)
from app.main import app
from app.services.asset_upload_service import AssetUploadService
from app.services.audit_service import AuditService
from app.services.encryption_service import EncryptionService
from app.services.hash_service import HashService
from tests.fakes import FailingStorageAdapter, FakeBlockchainAdapter, FakeStorageAdapter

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
def service() -> tuple[AssetUploadService, FakeStorageAdapter, InMemoryAssetRepository]:
    repo = InMemoryAssetRepository()
    storage = FakeStorageAdapter()
    encryption = EncryptionService(KEY)
    return (
        AssetUploadService(
            repository=repo,
            storage=storage,
            encryption=encryption,
            blockchain=FakeBlockchainAdapter(),
            hash_service=HashService(),
            audit=AuditService(InMemoryAuditRepository()),
        ),
        storage,
        repo,
    )


@pytest.fixture
def upload_service(
    service: tuple[AssetUploadService, FakeStorageAdapter, InMemoryAssetRepository],
) -> AssetUploadService:
    return service[0]


@pytest.fixture
def client(
    service: tuple[AssetUploadService, FakeStorageAdapter, InMemoryAssetRepository],
) -> TestClient:
    upload_service, _storage, repo = service

    app.dependency_overrides[deps.get_asset_upload_service] = lambda: upload_service
    app.dependency_overrides[deps.get_asset_repository] = lambda: repo
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


# --- Validation tests ---


def test_validate_accepts_allowed_files(upload_service: AssetUploadService) -> None:
    upload_service.validate("contract.pdf", "application/pdf", 100)
    upload_service.validate("photo.png", "image/png", 100)


def test_validate_rejects_unsupported_extension(upload_service: AssetUploadService) -> None:
    with pytest.raises(UnsupportedFileTypeError):
        upload_service.validate("malware.exe", "application/octet-stream", 100)


def test_validate_rejects_unsupported_mime(upload_service: AssetUploadService) -> None:
    with pytest.raises(UnsupportedFileTypeError):
        upload_service.validate("photo.txt", "text/plain", 100)


def test_validate_rejects_oversized_file(upload_service: AssetUploadService) -> None:
    too_big = upload_service.max_upload_bytes + 1
    with pytest.raises(FileTooLargeError):
        upload_service.validate("big.pdf", "application/pdf", too_big)


# --- Pipeline tests ---


def test_upload_encrypts_stores_and_saves(
    service: tuple[AssetUploadService, FakeStorageAdapter, InMemoryAssetRepository],
) -> None:
    upload_service, storage, repo = service
    asset = upload_service.upload(
        filename="case.pdf",
        mime_type="application/pdf",
        data=BytesIO(b"THE ORIGINAL CASE FILE CONTENT"),
        owner_id="judge-1",
    )

    assert asset.status.value == "STORED"
    assert asset.encryption_algorithm == "AES-256-GCM"
    assert asset.owner_id == "judge-1"

    stored = repo.find_by_id(str(asset.asset_id))
    assert stored is not None
    assert stored.storage_key == asset.storage_key

    blob = storage.download(asset.storage_key)
    assert b"ORIGINAL CASE" not in blob
    assert upload_service._encryption.decrypt_blob(blob) == b"THE ORIGINAL CASE FILE CONTENT"


def test_upload_storage_failure_raises(
    service: tuple[AssetUploadService, FakeStorageAdapter, InMemoryAssetRepository],
) -> None:
    upload_service, _storage, _repo = service
    upload_service._storage = FailingStorageAdapter()

    with pytest.raises(StorageError, match="storage failed"):
        upload_service.upload(
            filename="case.pdf",
            mime_type="application/pdf",
            data=BytesIO(b"data"),
            owner_id="u1",
        )


# --- API tests ---


def test_upload_endpoint_returns_summary(client: TestClient) -> None:
    response = client.post(
        "/assets/upload",
        files={"file": ("contract.pdf", BytesIO(b"legal bytes"), "application/pdf")},
        data={"owner_id": "judge-9"},
        headers=_bearer("JUDGE"),
    )
    assert response.status_code == 201
    body = response.json()
    assert body["asset_type"] == "PDF"
    assert body["mime_type"] == "application/pdf"
    assert body["encryption_algorithm"] == "AES-256-GCM"
    assert body["status"] == "STORED"
    assert body["owner_id"] == "judge-9"


def test_upload_requires_bearer(client: TestClient) -> None:
    response = client.post(
        "/assets/upload",
        files={"file": ("contract.pdf", BytesIO(b"legal bytes"), "application/pdf")},
    )
    assert response.status_code == 401


def test_upload_citizen_owner_bound_to_token(client: TestClient) -> None:
    response = client.post(
        "/assets/upload",
        files={"file": ("c.pdf", BytesIO(b"legal bytes"), "application/pdf")},
        data={"owner_id": "evil-owner-id"},
        headers=_bearer("CITIZEN", user_id="citizen-42"),
    )
    assert response.status_code == 201
    assert response.json()["owner_id"] == "citizen-42"


def test_upload_staff_may_set_explicit_owner(client: TestClient) -> None:
    response = client.post(
        "/assets/upload",
        files={"file": ("c.pdf", BytesIO(b"legal bytes"), "application/pdf")},
        data={"owner_id": "client-listed-owner"},
        headers=_bearer("ADMIN"),
    )
    assert response.status_code == 201
    assert response.json()["owner_id"] == "client-listed-owner"


def test_upload_rejects_unknown_role_token(client: TestClient) -> None:
    headers = _bearer("PARALEGAL")
    response = client.post(
        "/assets/upload",
        files={"file": ("c.pdf", BytesIO(b"legal bytes"), "application/pdf")},
        headers=headers,
    )
    assert response.status_code == 401


def test_upload_rejects_expired_token(client: TestClient) -> None:
    now = datetime.now(UTC)
    token = pyjwt.encode(
        {
            "user_id": "u-1",
            "email": "citizen@justicechain.local",
            "role": "CITIZEN",
            "organization_id": None,
            "iat": int((now - timedelta(hours=2)).timestamp()),
            "exp": int((now - timedelta(hours=1)).timestamp()),
        },
        "justicechain-dev-jwt-secret-change-me",
        algorithm="HS256",
    )
    response = client.post(
        "/assets/upload",
        files={"file": ("c.pdf", BytesIO(b"legal bytes"), "application/pdf")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 401


def test_upload_rejects_token_missing_required_claims(client: TestClient) -> None:
    now = datetime.now(UTC)
    token = pyjwt.encode(
        {
            "email": "citizen@justicechain.local",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(hours=1)).timestamp()),
        },
        "justicechain-dev-jwt-secret-change-me",
        algorithm="HS256",
    )
    response = client.post(
        "/assets/upload",
        files={"file": ("c.pdf", BytesIO(b"legal bytes"), "application/pdf")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 401


def test_upload_unsupported_type_400(client: TestClient) -> None:
    response = client.post(
        "/assets/upload",
        files={"file": ("script.exe", BytesIO(b"x"), "application/octet-stream")},
        headers=_bearer("JUDGE"),
    )
    assert response.status_code == 400


def test_upload_too_large_413(client: TestClient) -> None:
    content = b"x" * (25 * 1024 * 1024 + 10)
    response = client.post(
        "/assets/upload",
        files={"file": ("big.pdf", BytesIO(content), "application/pdf")},
        headers=_bearer("JUDGE"),
    )
    assert response.status_code == 413


def test_list_assets_newest_first(client: TestClient) -> None:
    client.post(
        "/assets/upload",
        files={"file": ("first.pdf", BytesIO(b"1"), "application/pdf")},
        headers=_bearer("JUDGE"),
    )
    client.post(
        "/assets/upload",
        files={"file": ("second.pdf", BytesIO(b"2"), "application/pdf")},
        headers=_bearer("JUDGE"),
    )

    response = client.get("/assets", headers=_bearer("JUDGE"))
    assert response.status_code == 200
    names = [item["asset_name"] for item in response.json()]
    assert names == ["second.pdf", "first.pdf"]


def test_list_assets_requires_bearer(client: TestClient) -> None:
    response = client.get("/assets")
    assert response.status_code == 401


def test_list_assets_citizen_unit_sees_only_own(client: TestClient) -> None:
    client.post(
        "/assets/upload",
        files={"file": ("mine.pdf", BytesIO(b"1"), "application/pdf")},
        headers=_bearer("CITIZEN", user_id="citizen-1"),
    )
    client.post(
        "/assets/upload",
        files={"file": ("theirs.pdf", BytesIO(b"2"), "application/pdf")},
        headers=_bearer("CITIZEN", user_id="citizen-2"),
    )

    mine = client.get("/assets", headers=_bearer("CITIZEN", user_id="citizen-1"))
    assert mine.status_code == 200
    assert [item["asset_name"] for item in mine.json()] == ["mine.pdf"]

    staff = client.get("/assets", headers=_bearer("ADMIN", user_id="citizen-x"))
    assert staff.status_code == 200
    assert {item["asset_name"] for item in staff.json()} == {"mine.pdf", "theirs.pdf"}


def test_get_asset_by_id(client: TestClient) -> None:
    created = client.post(
        "/assets/upload",
        files={"file": ("case.pdf", BytesIO(b"data"), "application/pdf")},
        headers=_bearer("ADMIN"),
    ).json()
    response = client.get(f"/assets/{created['asset_id']}", headers=_bearer("ADMIN"))
    assert response.status_code == 200
    assert response.json()["asset_id"] == created["asset_id"]


def test_get_asset_missing_404(client: TestClient) -> None:
    response = client.get("/assets/not-a-real-uuid", headers=_bearer("ADMIN"))
    assert response.status_code == 404


def test_get_asset_other_users_asset_403(client: TestClient) -> None:
    created = client.post(
        "/assets/upload",
        files={"file": ("case.pdf", BytesIO(b"data"), "application/pdf")},
        data={"owner_id": "somebody-else"},
        headers=_bearer("JUDGE"),
    ).json()
    response = client.get(
        f"/assets/{created['asset_id']}", headers=_bearer("CITIZEN", user_id="citizen-x")
    )
    assert response.status_code == 403
