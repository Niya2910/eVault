from datetime import UTC, datetime

from fastapi import FastAPI
from shared.logging import get_logger

from app.api.routes.ledger import router as ledger_router
from app.config.settings import get_blockchain_settings

logger = get_logger(__name__)

SERVICE_NAME = "blockchain-service"
SERVICE_VERSION = "0.1.0"
SERVICE_DESCRIPTION = "Blockchain integrity ledger for JusticeChain OS (durable PostgreSQL backend)"

settings = get_blockchain_settings()

app = FastAPI(title="Blockchain Service", version=SERVICE_VERSION)

app.include_router(ledger_router)


@app.get("/health")
async def health_check() -> dict[str, str]:
    return {
        "status": "ok",
        "service": SERVICE_NAME,
        "version": SERVICE_VERSION,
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
        "ledger": settings.ledger_name,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
