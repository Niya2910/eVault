from datetime import UTC, datetime

from fastapi import FastAPI
from shared.logging import get_logger

from app.api.routes.assets import router as assets_router

logger = get_logger(__name__)

SERVICE_NAME = "vault-service"
SERVICE_VERSION = "0.1.0"
SERVICE_DESCRIPTION = "Legal record vault for JusticeChain OS"

app = FastAPI(title="Vault Service", version=SERVICE_VERSION)

app.include_router(assets_router)


@app.get("/health")
async def health_check() -> dict[str, str]:
    return {
        "status": "UP",
        "service": SERVICE_NAME,
        "timestamp": datetime.now(UTC).isoformat(),
    }


@app.get("/version")
async def version_check() -> dict[str, str]:
    return {
        "service": SERVICE_NAME,
        "version": SERVICE_VERSION,
    }


@app.get("/info")
async def info_check() -> dict[str, str]:
    return {
        "service": SERVICE_NAME,
        "version": SERVICE_VERSION,
        "description": SERVICE_DESCRIPTION,
        "status": "UP",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
