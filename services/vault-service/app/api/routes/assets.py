"""Asset API routes for the Vault service."""

from io import BytesIO

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.dependencies.assets import get_asset_repository, get_asset_upload_service
from app.domain.exceptions import (
    EncryptionError,
    FileTooLargeError,
    StorageError,
    UnsupportedFileTypeError,
)
from app.infrastructure.repositories.in_memory_asset_repository import (
    InMemoryAssetRepository,
)
from app.services.asset_upload_service import AssetUploadService

router = APIRouter(prefix="/assets", tags=["assets"])


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_asset(
    service: AssetUploadService = Depends(get_asset_upload_service),
    file: UploadFile = File(...),
    owner_id: str = Form(default="anonymous"),
) -> dict[str, object]:
    """Accept a multipart file, AES-256-GCM encrypt, store, and return metadata.

    Errors: 400 unsupported type, 413 too large, 500 encryption/storage failure.
    """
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

    try:
        asset = service.upload(
            filename=filename,
            mime_type=mime_type,
            data=BytesIO(content),
            owner_id=owner_id,
        )
    except (EncryptionError, StorageError) as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return service.to_summary_dict(asset)


@router.get("")
async def list_assets(
    repository: InMemoryAssetRepository = Depends(get_asset_repository),
) -> list[dict[str, object]]:
    """Return metadata for all stored assets, newest first."""
    return [asset.to_dict() for asset in repository.find_all()]


@router.get("/{asset_id}")
async def get_asset(
    asset_id: str,
    repository: InMemoryAssetRepository = Depends(get_asset_repository),
) -> dict[str, object]:
    """Return a single asset's metadata by ID."""
    asset = repository.find_by_id(asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail=f"asset not found: {asset_id}")
    return asset.to_dict()


async def _read_capped(file: UploadFile, max_bytes: int) -> bytes:
    """Read the upload body, failing as soon as it exceeds max_bytes."""
    limit = max_bytes + 1
    return await file.read(limit)
