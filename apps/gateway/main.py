"""JusticeChain OS Gateway application."""

import asyncio
from datetime import UTC, datetime

import httpx
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from apps.gateway.ai import router as ai_router
from apps.gateway.assets import router as assets_router
from apps.gateway.auth_proxy import router as auth_router
from apps.gateway.config import get_gateway_settings
from shared.logging import get_logger

logger = get_logger(__name__)

settings = get_gateway_settings()

SERVICE_NAME = "gateway"
SERVICE_VERSION = "0.1.0"

app = FastAPI(title="JusticeChain Gateway", version=SERVICE_VERSION)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "X-Access-Key"],
)

app.include_router(assets_router)
app.include_router(auth_router)
app.include_router(ai_router)


def downstream_services() -> list[tuple[str, str]]:
    return [
        ("identity-service", settings.identity_service_url),
        ("vault-service", settings.vault_service_url),
        ("ai-service", settings.ai_service_url),
    ]


def get_http_client() -> httpx.AsyncClient:
    timeout = httpx.Timeout(settings.request_timeout_seconds)
    return httpx.AsyncClient(timeout=timeout)


@app.get("/health")
async def health_check() -> dict[str, str]:
    return {
        "status": "UP",
        "service": SERVICE_NAME,
        "timestamp": datetime.now(UTC).isoformat(),
    }


async def fetch_status(
    client: httpx.AsyncClient, service_name: str, base_url: str
) -> dict[str, object]:
    """Fetch /info for a downstream service with fallback on failure."""
    try:
        response = await client.get(f"{base_url}/info")
        response.raise_for_status()
        payload = response.json()
        status = payload.get("status", "UP")
        return {
            "service": service_name,
            "status": status,
            "details": payload,
        }
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("downstream %s unreachable: %s", service_name, exc)
        return {
            "service": service_name,
            "status": "OFFLINE",
            "details": {"service": service_name, "error": "unreachable"},
        }


@app.get("/platform/status")
async def platform_status(
    client: httpx.AsyncClient = Depends(get_http_client),
) -> dict[str, object]:
    try:
        results = await asyncio.gather(
            *(fetch_status(client, name, url) for name, url in downstream_services())
        )
    finally:
        await client.aclose()
    return {"gateway": "UP", "services": list(results)}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
