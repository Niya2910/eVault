"""Gateway proxy routes for the AI intelligence service.

Requests are forwarded to the AI service with the caller's verified bearer
token. The target method/path is preserved so the AI service sees identical
/api/ai/* endpoints; the gateway performs no AI logic itself.
"""

import httpx
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response

from apps.gateway.auth import get_bearer_header
from apps.gateway.config import get_gateway_settings

router = APIRouter(prefix="/api/ai", tags=["ai"])

# Client-supplied identity/actor headers are never trustworthy. They are
# stripped before forwarding so a caller cannot impersonate a different user to
# the AI service (which always relies on the verified bearer token instead).
_SPOOFABLE_HEADERS = frozenset(
    {
        "x-actor-user-id",
        "x-user-id",
        "x-email",
        "x-organization-id",
        "x-forwarded-user",
        "x-remote-user",
        "x-request-editor",
    }
)


def _ai_base() -> str:
    return get_gateway_settings().ai_service_url


def ai_http_client() -> httpx.AsyncClient:
    timeout = httpx.Timeout(get_gateway_settings().ai_timeout_seconds)
    return httpx.AsyncClient(timeout=timeout)


@router.get("/{path:path}")
@router.post("/{path:path}")
async def proxy_ai(
    path: str,
    request: Request,
    client: httpx.AsyncClient = Depends(ai_http_client),
    auth: dict[str, str] = Depends(get_bearer_header),
) -> Response:
    """Forward any AI-service request under /api/ai with the caller's token."""
    base = _ai_base()
    if not base:
        return JSONResponse(
            status_code=502,
            content={"detail": "AI service is not configured"},
        )
    target = f"{base}/api/ai/{path}"
    headers = {k: v for k, v in request.headers.items() if k.lower() not in _SPOOFABLE_HEADERS}
    headers = dict(headers)
    headers.pop("host", None)
    headers.pop("authorization", None)
    headers.update(auth)
    body = await request.body()
    try:
        response = await client.request(
            request.method,
            target,
            content=body,
            headers=headers,
        )
    except httpx.HTTPError:
        return JSONResponse(
            status_code=502,
            content={"detail": "AI service unreachable"},
        )
    finally:
        await client.aclose()

    try:
        content: object = response.json()
    except ValueError:
        content = None
    return JSONResponse(status_code=response.status_code, content=content)
