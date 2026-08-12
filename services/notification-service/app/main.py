from datetime import UTC, datetime

from fastapi import FastAPI
from shared.logging import get_logger

logger = get_logger(__name__)

app = FastAPI(title="Notification Service", version="0.1.0")


@app.get("/health")
async def health_check() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "notification-service",
        "version": "0.1.0",
        "timestamp": datetime.now(UTC).isoformat(),
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
