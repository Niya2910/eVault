"""AI intelligence service entry point."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, FastAPI

from app.api.routes import router as ai_router
from app.config.settings import AISettings

__all__ = ["app", "create_app"]


SERVICE_NAME = "ai-service"
SERVICE_VERSION = "0.4.0"
SERVICE_DESCRIPTION = "AI intelligence service for JusticeChain OS"

system_router = APIRouter(tags=["system"])


@system_router.get("/health")
async def health_check() -> dict[str, str]:
    return {
        "status": "UP",
        "service": SERVICE_NAME,
        "timestamp": datetime.now(UTC).isoformat(),
    }


@system_router.get("/version")
async def version_check() -> dict[str, str]:
    return {"service": SERVICE_NAME, "version": SERVICE_VERSION}


@system_router.get("/info")
async def info_check() -> dict[str, str]:
    return {
        "service": SERVICE_NAME,
        "version": SERVICE_VERSION,
        "description": SERVICE_DESCRIPTION,
        "status": "UP",
    }


def create_app(settings: AISettings | None = None) -> FastAPI:
    loaded = settings or AISettings()
    application = FastAPI(title="JusticeChain AI Service", version=SERVICE_VERSION)
    application.state.settings = loaded
    application.include_router(system_router)
    application.include_router(ai_router)
    return application


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
