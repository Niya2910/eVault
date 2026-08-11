"""Asset API routes for the Vault service."""

from io import BytesIO
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile, status
from fastapi.responses import Response
from pydantic import BaseModel

from app.config.settings import get_vault_settings
from app.dependencies.assets import (
    get_access_key_service,
    get_asset_content_service,
    get_asset_repository,
    get_asset_upload_service,
    get_asset_verification_service,
)
from app.domain.entities.legal_asset import LegalAsset
from app.domain.exceptions import (
    AccessKeyLockedOutError,
    AssetNotFoundError,
    DocumentBlobMissingError,
    EncryptionError,
    FileTooLargeError,
    ForbiddenError,
    InvalidAccessKeyError,
    StorageError,
    UnsupportedFileTypeError,
)
from app.infrastructure.repositories.in_memory_asset_repository import (
    InMemoryAssetRepository,
)
from app.services.asset_content_service import STAFF_ROLES, AssetContentService
from app.services.asset_upload_service import AssetUploadService
from app.services.asset_verification_service import AssetVerificationService
from app.services.bearer import bearer_claims
from app.services.share_key_service import ShareKeyService

router = APIRouter(prefix="/assets", tags=["assets"])


class UnlockBody(BaseModel):
    access_key: str


def _parse_asset_id(asset_id: str) -> UUID:
    """Normalise an asset-id path segment to a UUID or raise a clean 404.

    Route params arrive as arbitrary strings; passing a malformed value to the
    repository raises ValueError (500). We reject it up front with the same
    404 a missing asset would produce, so no validation internals leak.
    """
    try:
        return UUID(asset_id)
    except (ValueError, AttributeError, TypeError) as exc:
        raise HTTPException(status_code=404, detail=f"asset not found: {asset_id}") from exc


def _resolve_access(
    *,
    asset_id: str,
    repository: InMemoryAssetRepository,
    authorization: str | None,
) -> tuple[LegalAsset, tuple[str, str]]:
    """Authenticate and load an asset, returning it together with its claims.

    Staff roles may act on any asset; a citizen may only act on their own. The
    check is authoritative here in the vault, independent of any frontend
    filtering or client-supplied identity headers.
    """
    claims = bearer_claims(authorization, get_vault_settings().jwt_secret)
    if claims is None:
        raise HTTPException(status_code=401, detail="invalid or missing bearer token")
    _parse_asset_id(asset_id)
    actor_user_id, role = claims
    asset = repository.find_by_id(asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail=f"asset not found: {asset_id}")
    if role not in STAFF_ROLES and asset.owner_id != actor_user_id:
        raise HTTPException(status_code=403, detail="You may not access another user's document.")
    return asset, claims


def _authorized_asset(
    *,
    asset_id: str,
    repository: InMemoryAssetRepository,
    authorization: str | None,
) -> LegalAsset:
    """Load an asset after verifying the actor may see it."""
    asset, _claims = _resolve_access(
        asset_id=asset_id, repository=repository, authorization=authorization
    )
    return asset


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_asset(
    service: AssetUploadService = Depends(get_asset_upload_service),
    file: UploadFile = File(...),
    owner_id: str = Form(default="anonymous"),
    authorization: str | None = Header(default=None),
) -> dict[str, object]:
    """Accept a multipart file, hash + AES-256-GCM encrypt, store, and anchor trust.

    The endpoint requires a valid bearer token. The acting user id is taken from
    the verified JWT, never from a client-supplied field, so the upload cannot be
    attributed to, or owned by, an arbitrary user. A CITIZEN may only upload for
    themselves; staff roles (ADMIN/LAWYER/JUDGE) may record an explicit owner.

    Errors: 400 unsupported type, 401 missing/invalid token, 413 too large,
    500 encryption/storage failure.
    """
    claims = bearer_claims(authorization, get_vault_settings().jwt_secret)
    if claims is None:
        raise HTTPException(status_code=401, detail="invalid or missing bearer token")
    actor_user_id, role = claims

    max_bytes = service.max_upload_bytes
    content = await _read_capped(file, max_bytes)
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail=f"file too large: max {max_bytes} bytes")
    if not content:
        raise HTTPException(status_code=400, detail="empty upload")

    filename = file.filename or "unnamed"
    mime_type = file.content_type or "application/octet-stream"

    try:
        service.validate(filename, mime_type, len(content))
    except UnsupportedFileTypeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileTooLargeError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc

    resolved_owner = actor_user_id
    if role in STAFF_ROLES and owner_id and owner_id != "anonymous":
        resolved_owner = owner_id

    try:
        asset = service.upload(
            filename=filename,
            mime_type=mime_type,
            data=BytesIO(content),
            owner_id=resolved_owner,
            actor_user_id=actor_user_id,
        )
    except (EncryptionError, StorageError) as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return service.to_summary_dict(asset)


@router.get("")
async def list_assets(
    repository: InMemoryAssetRepository = Depends(get_asset_repository),
    authorization: str | None = Header(default=None),
) -> list[dict[str, object]]:
    """Return asset metadata, newest first, filtered by ownership.

    Staff roles see every asset; a citizen only sees their own, so a citizen
    cannot enumerate other users' documents.
    """
    claims = bearer_claims(authorization, get_vault_settings().jwt_secret)
    if claims is None:
        raise HTTPException(status_code=401, detail="invalid or missing bearer token")
    actor_user_id, role = claims
    assets = repository.find_all()
    if role not in STAFF_ROLES:
        assets = [asset for asset in assets if asset.owner_id == actor_user_id]
    return [asset.to_dict() for asset in assets]


@router.get("/{asset_id}")
async def get_asset(
    asset_id: str,
    repository: InMemoryAssetRepository = Depends(get_asset_repository),
    authorization: str | None = Header(default=None),
) -> dict[str, object]:
    """Return a single asset's metadata by ID, gated by JWT + ownership."""
    asset = _authorized_asset(asset_id=asset_id, repository=repository, authorization=authorization)
    return asset.to_dict()


@router.get("/{asset_id}/content")
async def get_asset_content(
    asset_id: str,
    service: AssetContentService = Depends(get_asset_content_service),
    authorization: str | None = Header(default=None),
    access_key: str | None = Header(default=None, alias="X-Access-Key"),
) -> Response:
    """Return the decrypted document content, gated by JWT + role/ownership/key.

    A caller may read content if they are staff (ADMIN/LAWYER/JUDGE), if they
    own the asset, or if they present a valid judge-issued access key in
    ``X-Access-Key``. The access-key path lets any authenticated role unlock
    content that the judge has shared. The AI service calls this endpoint with
    the end-user's token (and, optionally, their access key).
    """
    claims = bearer_claims(authorization, get_vault_settings().jwt_secret)
    if claims is None:
        raise HTTPException(status_code=401, detail="invalid or missing bearer token")
    actor_user_id, role = claims
    try:
        _parse_asset_id(asset_id)
        plaintext, mime_type, _asset = service.get_content(
            asset_id=asset_id,
            actor_user_id=actor_user_id,
            role=role,
            access_key=access_key,
        )
    except AssetNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except DocumentBlobMissingError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ForbiddenError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except (EncryptionError, StorageError) as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return Response(content=plaintext, media_type=mime_type or "application/octet-stream")


@router.post("/{asset_id}/access-key", status_code=status.HTTP_201_CREATED)
async def create_access_key(
    asset_id: str,
    service: ShareKeyService = Depends(get_access_key_service),
    repository: InMemoryAssetRepository = Depends(get_asset_repository),
    authorization: str | None = Header(default=None),
) -> dict[str, object]:
    """Let a Judge generate a unique, encrypted access key for a document.

    Judge-only: the key is returned exactly once; the server persists only its
    SHA-256 digest bound to the asset id, and anchors the digest on the demo
    ledger. Any authenticated role that later presents the key may read the
    document's content.
    """
    claims = bearer_claims(authorization, get_vault_settings().jwt_secret)
    if claims is None:
        raise HTTPException(status_code=401, detail="invalid or missing bearer token")
    actor_user_id, role = claims
    if role not in ("JUDGE", "ADMIN"):
        raise HTTPException(
            status_code=403,
            detail="only a judge or administrator may generate document access keys",
        )
    _parse_asset_id(asset_id)
    if repository.find_by_id(asset_id) is None:
        raise HTTPException(status_code=404, detail=f"asset not found: {asset_id}")
    result = service.generate(asset_id=asset_id, actor_user_id=actor_user_id)
    return result.to_dict()


@router.post("/{asset_id}/unlock")
async def unlock_asset(
    asset_id: str,
    body: UnlockBody,
    service: ShareKeyService = Depends(get_access_key_service),
    repository: InMemoryAssetRepository = Depends(get_asset_repository),
    authorization: str | None = Header(default=None),
) -> dict[str, object]:
    """Validate a pasted access key before the caller fetches document content.

    Authenticated callers only. Constant-time digest comparison; failed
    attempts are throttled per asset (429 after the lockout threshold).
    """
    claims = bearer_claims(authorization, get_vault_settings().jwt_secret)
    if claims is None:
        raise HTTPException(status_code=401, detail="invalid or missing bearer token")
    actor_user_id, _role = claims
    _parse_asset_id(asset_id)
    if repository.find_by_id(asset_id) is None:
        raise HTTPException(status_code=404, detail=f"asset not found: {asset_id}")
    try:
        result = service.unlock(
            asset_id=asset_id,
            access_key=body.access_key,
            actor_user_id=actor_user_id,
        )
    except InvalidAccessKeyError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except AccessKeyLockedOutError as exc:
        raise HTTPException(
            status_code=429,
            detail=str(exc),
            headers={"Retry-After": str(int(exc.retry_after_seconds))},
        ) from exc
    return result.to_dict()


@router.get("/{asset_id}/integrity")
async def get_integrity(
    asset_id: str,
    repository: InMemoryAssetRepository = Depends(get_asset_repository),
    authorization: str | None = Header(default=None),
) -> dict[str, object]:
    """Return the cryptographic integrity snapshot for an asset the caller may see."""
    asset = _authorized_asset(asset_id=asset_id, repository=repository, authorization=authorization)
    return {
        "asset_id": asset_id,
        "content_hash": asset.content_hash,
        "asset_version": asset.asset_version,
        "transaction_id": asset.transaction_id,
        "integrity_status": asset.integrity_status.value,
        "algorithm": "SHA-256",
    }


@router.post("/{asset_id}/verify")
async def verify_asset(
    asset_id: str,
    verifier: AssetVerificationService = Depends(get_asset_verification_service),
    repository: InMemoryAssetRepository = Depends(get_asset_repository),
    authorization: str | None = Header(default=None),
) -> dict[str, object]:
    """Recompute the content hash and compare it against the ledger record.

    Gated by JWT + ownership: a citizen may only verify their own asset; staff
    roles may verify any asset. The acting user id comes from the verified token,
    never from a client-supplied header.
    """
    _asset, claims = _resolve_access(
        asset_id=asset_id, repository=repository, authorization=authorization
    )
    actor_user_id, _role = claims
    try:
        result = verifier.verify(asset_id=asset_id, actor_user_id=actor_user_id)
    except AssetNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except StorageError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return result.to_dict()


@router.get("/{asset_id}/audit")
async def get_audit_trail(
    asset_id: str,
    verifier: AssetVerificationService = Depends(get_asset_verification_service),
    repository: InMemoryAssetRepository = Depends(get_asset_repository),
    authorization: str | None = Header(default=None),
) -> dict[str, object]:
    """Return the append-only audit trail for an asset the caller may see."""
    _authorized_asset(asset_id=asset_id, repository=repository, authorization=authorization)
    return {"asset_id": asset_id, "events": verifier.audit.history(asset_id)}


async def _read_capped(file: UploadFile, max_bytes: int) -> bytes:
    """Read the upload body, failing as soon as it exceeds max_bytes."""
    limit = max_bytes + 1
    return await file.read(limit)
