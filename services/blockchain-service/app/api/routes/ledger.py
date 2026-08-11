"""Ledger API routes for the Blockchain Service."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.dependencies.ledger import get_ledger_adapter
from app.domain.ledger import BlockchainAdapter, IntegrityRecord

router = APIRouter(prefix="/ledger", tags=["ledger"])


class RegisterRecordBody(BaseModel):
    asset_id: str
    content_hash: str
    owner_id: str
    asset_version: int


class VerifyIntegrityBody(BaseModel):
    content_hash: str


class RegisterAccessKeyBody(BaseModel):
    asset_id: str
    key_digest: str
    actor_user_id: str


AdapterDep = Annotated[BlockchainAdapter, Depends(get_ledger_adapter)]


def _record_or_404(adapter: BlockchainAdapter, asset_id: str) -> IntegrityRecord:
    record = adapter.get_integrity_record(asset_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"no ledger record for asset: {asset_id}")
    return record


@router.post("/records", status_code=status.HTTP_201_CREATED)
async def register_record(
    body: RegisterRecordBody,
    adapter: AdapterDep,
) -> dict[str, str | int]:
    """Commit a content hash to the demo ledger."""
    record = adapter.register_integrity_record(
        asset_id=body.asset_id,
        content_hash=body.content_hash,
        owner_id=body.owner_id,
        asset_version=body.asset_version,
    )
    return record.to_dict()


@router.get("/records/{asset_id}")
async def get_record(
    asset_id: str,
    adapter: AdapterDep,
) -> dict[str, str | int]:
    return _record_or_404(adapter, asset_id).to_dict()


@router.post("/records/{asset_id}/verify")
async def verify_record(
    asset_id: str,
    body: VerifyIntegrityBody,
    adapter: AdapterDep,
) -> dict[str, object]:
    record = adapter.get_integrity_record(asset_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"no ledger record for asset: {asset_id}")
    ok = adapter.verify_integrity(asset_id, body.content_hash)
    return {
        "asset_id": asset_id,
        "registered": True,
        "verified": ok,
        "record": record.to_dict(),
    }


@router.post("/access-keys", status_code=status.HTTP_201_CREATED)
async def register_access_key(
    body: RegisterAccessKeyBody,
    adapter: AdapterDep,
) -> dict[str, str]:
    """Anchor a blinded judge-issued access key on the demo ledger."""
    record = adapter.record_access_key(
        asset_id=body.asset_id,
        key_digest=body.key_digest,
        actor_user_id=body.actor_user_id,
    )
    return record.to_dict()


@router.get("/access-keys/{asset_id}")
async def get_access_key_record(
    asset_id: str,
    adapter: AdapterDep,
) -> dict[str, str]:
    record = adapter.get_access_key_record(asset_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"no access key record for asset: {asset_id}")
    return record.to_dict()


__all__ = ["router"]
