"""Gateway proxy routes for legal assets.

These routes proxy upload/list requests directly to the Vault service. The
gateway performs no encryption and no direct storage access.
"""

import httpx
from fastapi import APIRouter, Depends, File, UploadFile, status
from fastapi.responses import JSONResponse, Response

from apps.gateway.auth import get_actor_header, get_bearer_header
from apps.gateway.config import get_gateway_settings

router = APIRouter(prefix="/api/assets", tags=["assets"])


def upload_http_client() -> httpx.AsyncClient:
    timeout = httpx.Timeout(get_gateway_settings().upload_timeout_seconds)
    return httpx.AsyncClient(timeout=timeout)


def _vault_base() -> str:
    return get_gateway_settings().vault_service_url


def _to_json_response(response: httpx.Response) -> Response:
    try:
        body = response.json()
    except ValueError:
        body = None
    return JSONResponse(status_code=response.status_code, content=body)


@router.post("/upload")
async def proxy_upload(
    file: UploadFile = File(...),
    owner_id: str | None = None,
    client: httpx.AsyncClient = Depends(upload_http_client),
    auth: dict[str, str] = Depends(get_bearer_header),
) -> Response:
    """Forward an authenticated multipart upload to the Vault Service."""
    content = await file.read()
    if not content:
        return JSONResponse(status_code=400, content={"detail": "empty upload"})

    filename = file.filename or "unnamed"
    mime_type = file.content_type or "application/octet-stream"
    data: dict[str, str] | None = {"owner_id": owner_id} if owner_id else None
    files = {"file": (filename, content, mime_type)}

    try:
        response = await client.post(
            f"{_vault_base()}/assets/upload",
            files=files,
            data=data,
            headers=auth,
        )
    except httpx.HTTPError as exc:
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={"detail": "vault service unreachable", "error": str(exc)},
        )
    finally:
        await client.aclose()
    return _to_json_response(response)


@router.get("")
async def proxy_list(
    client: httpx.AsyncClient = Depends(upload_http_client),
    auth: dict[str, str] = Depends(get_bearer_header),
) -> Response:
    """Proxy the authenticated asset list request to the Vault Service."""
    try:
        response = await client.get(f"{_vault_base()}/assets", headers=auth)
    except httpx.HTTPError as exc:
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={"detail": "vault service unreachable", "error": str(exc)},
        )
    finally:
        await client.aclose()
    return _to_json_response(response)


def _with_actor(auth: dict[str, str], actor: dict[str, str]) -> dict[str, str]:
    merged: dict[str, str] = {}
    merged.update(auth)
    merged.update(actor)
    return merged


@router.get("/{asset_id}/integrity")
async def proxy_integrity(
    asset_id: str,
    client: httpx.AsyncClient = Depends(upload_http_client),
    auth: dict[str, str] = Depends(get_bearer_header),
) -> Response:
    """Proxy the integrity snapshot lookup to the Vault Service (JWT-guarded)."""
    try:
        response = await client.get(f"{_vault_base()}/assets/{asset_id}/integrity", headers=auth)
    except httpx.HTTPError as exc:
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={"detail": "vault service unreachable", "error": str(exc)},
        )
    finally:
        await client.aclose()
    return _to_json_response(response)


@router.post("/{asset_id}/verify")
async def proxy_verify(
    asset_id: str,
    client: httpx.AsyncClient = Depends(upload_http_client),
    auth: dict[str, str] = Depends(get_bearer_header),
    actor: dict[str, str] = Depends(get_actor_header),
) -> Response:
    """Proxy the integrity verification to the Vault Service (JWT-guarded)."""
    headers = _with_actor(auth, actor)
    try:
        response = await client.post(f"{_vault_base()}/assets/{asset_id}/verify", headers=headers)
    except httpx.HTTPError as exc:
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={"detail": "vault service unreachable", "error": str(exc)},
        )
    finally:
        await client.aclose()
    return _to_json_response(response)


@router.get("/{asset_id}/audit")
async def proxy_audit(
    asset_id: str,
    client: httpx.AsyncClient = Depends(upload_http_client),
    auth: dict[str, str] = Depends(get_bearer_header),
) -> Response:
    """Proxy the audit trail lookup to the Vault Service (JWT-guarded)."""
    try:
        response = await client.get(f"{_vault_base()}/assets/{asset_id}/audit", headers=auth)
    except httpx.HTTPError as exc:
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={"detail": "vault service unreachable", "error": str(exc)},
        )
    finally:
        await client.aclose()
    return _to_json_response(response)
