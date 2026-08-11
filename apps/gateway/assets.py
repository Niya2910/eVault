"""Gateway proxy routes for legal assets.

These routes proxy upload/list requests directly to the Vault service. The
gateway performs no encryption and no direct storage access.
"""

import httpx
import jwt as pyjwt
from fastapi import APIRouter, Depends, File, Form, Header, UploadFile, status
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from apps.gateway.auth import get_actor_header, get_bearer_header
from apps.gateway.config import get_gateway_settings

router = APIRouter(prefix="/api/assets", tags=["assets"])

STAFF_ROLES = {"ADMIN", "LAWYER", "JUDGE"}


class AccessKeyBody(BaseModel):
    access_key: str


def _resolve_owner(bearer: str, requested: str | None) -> str | None:
    """Return the asset owner to record, derived from the verified token.

    A citizen may only own assets they upload themselves, so any client-supplied
    owner id is ignored. Staff may record an explicit owner id for a document.
    """
    secret = get_gateway_settings().jwt_secret
    _, _, token = bearer.partition(" ")
    try:
        payload = pyjwt.decode(token, secret, algorithms=["HS256"], options={"verify_exp": True})
    except pyjwt.PyJWTError:
        return None
    role = str(payload.get("role", "")).upper()
    user_id = str(payload.get("user_id", "")) or None
    if role in STAFF_ROLES:
        return requested or user_id
    return user_id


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


def _vault_unreachable() -> Response:
    """Sanitized 502: internal URLs/exceptions are never echoed to callers."""
    return JSONResponse(
        status_code=status.HTTP_502_BAD_GATEWAY,
        content={"detail": "vault service unreachable"},
    )


@router.post("/upload")
async def proxy_upload(
    file: UploadFile = File(...),
    owner_id: str | None = Form(None),
    client: httpx.AsyncClient = Depends(upload_http_client),
    auth: dict[str, str] = Depends(get_bearer_header),
) -> Response:
    """Forward an authenticated multipart upload to the Vault Service."""
    content = await file.read()
    if not content:
        return JSONResponse(status_code=400, content={"detail": "empty upload"})

    filename = file.filename or "unnamed"
    mime_type = file.content_type or "application/octet-stream"
    resolved_owner = _resolve_owner(auth.get("Authorization", ""), owner_id)
    data: dict[str, str] | None = {"owner_id": resolved_owner} if resolved_owner else None
    files = {"file": (filename, content, mime_type)}

    try:
        response = await client.post(
            f"{_vault_base()}/assets/upload",
            files=files,
            data=data,
            headers=auth,
        )
    except httpx.HTTPError:
        return _vault_unreachable()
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
    except httpx.HTTPError:
        return _vault_unreachable()
    finally:
        await client.aclose()
    return _to_json_response(response)


def _with_actor(auth: dict[str, str], actor: dict[str, str]) -> dict[str, str]:
    merged: dict[str, str] = {}
    merged.update(auth)
    merged.update(actor)
    return merged


@router.get("/{asset_id}")
async def proxy_get_asset(
    asset_id: str,
    client: httpx.AsyncClient = Depends(upload_http_client),
    auth: dict[str, str] = Depends(get_bearer_header),
) -> Response:
    """Proxy the asset metadata lookup to the Vault Service (JWT-guarded).

    The vault authoritatively enforces ownership; a citizen only sees their own
    asset metadata (403 otherwise).
    """
    try:
        response = await client.get(f"{_vault_base()}/assets/{asset_id}", headers=auth)
    except httpx.HTTPError:
        return _vault_unreachable()
    finally:
        await client.aclose()
    return _to_json_response(response)


@router.get("/{asset_id}/integrity")
async def proxy_integrity(
    asset_id: str,
    client: httpx.AsyncClient = Depends(upload_http_client),
    auth: dict[str, str] = Depends(get_bearer_header),
) -> Response:
    """Proxy the integrity snapshot lookup to the Vault Service (JWT-guarded)."""
    try:
        response = await client.get(f"{_vault_base()}/assets/{asset_id}/integrity", headers=auth)
    except httpx.HTTPError:
        return _vault_unreachable()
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
    except httpx.HTTPError:
        return _vault_unreachable()
    finally:
        await client.aclose()
    return _to_json_response(response)


@router.get("/{asset_id}/content")
async def proxy_content(
    asset_id: str,
    client: httpx.AsyncClient = Depends(upload_http_client),
    auth: dict[str, str] = Depends(get_bearer_header),
    access_key: str | None = Header(default=None, alias="X-Access-Key"),
) -> Response:
    """Proxy the decrypted document content request to the Vault Service.

    The authoritative JWT check happens downstream in the vault; this proxy only
    forwards the caller's token and streams the body back. When the caller holds
    a judge-issued access key it is forwarded too, so a lawyer may unlock a
    document and read its contents without any token being placed in a URL.
    """
    headers = dict(auth)
    if access_key:
        headers["X-Access-Key"] = access_key
    try:
        response = await client.get(f"{_vault_base()}/assets/{asset_id}/content", headers=headers)
    except httpx.HTTPError:
        return _vault_unreachable()
    finally:
        await client.aclose()
    return Response(
        content=response.content,
        media_type=response.headers.get("content-type", "application/octet-stream"),
        status_code=response.status_code,
    )


@router.post("/{asset_id}/access-key")
async def proxy_create_access_key(
    asset_id: str,
    client: httpx.AsyncClient = Depends(upload_http_client),
    auth: dict[str, str] = Depends(get_bearer_header),
    actor: dict[str, str] = Depends(get_actor_header),
) -> Response:
    """Proxy a Judge's access-key generation to the Vault Service (JWT-guarded)."""
    headers = _with_actor(auth, actor)
    try:
        response = await client.post(
            f"{_vault_base()}/assets/{asset_id}/access-key", headers=headers
        )
    except httpx.HTTPError:
        return _vault_unreachable()
    finally:
        await client.aclose()
    return _to_json_response(response)


@router.post("/{asset_id}/unlock")
async def proxy_unlock_asset(
    asset_id: str,
    body: AccessKeyBody,
    client: httpx.AsyncClient = Depends(upload_http_client),
    auth: dict[str, str] = Depends(get_bearer_header),
) -> Response:
    """Proxy an access-key unlock attempt to the Vault Service (JWT-guarded)."""
    try:
        response = await client.post(
            f"{_vault_base()}/assets/{asset_id}/unlock",
            json=body.model_dump(),
            headers=auth,
        )
    except httpx.HTTPError:
        return _vault_unreachable()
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
    except httpx.HTTPError:
        return _vault_unreachable()
    finally:
        await client.aclose()
    return _to_json_response(response)
