from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI
from shared.logging import get_logger

from app.auth import auth_router
from app.auth.dependencies import seed_configured_users

logger = get_logger(__name__)

SERVICE_NAME = "identity-service"
SERVICE_VERSION = "0.1.0"
SERVICE_DESCRIPTION = "Identity management for JusticeChain OS"


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    seed_configured_users()
    yield


app = FastAPI(title="Identity Service", version=SERVICE_VERSION, lifespan=lifespan)

app.include_router(auth_router)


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
