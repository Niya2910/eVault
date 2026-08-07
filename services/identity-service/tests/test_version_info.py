import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_version_endpoint():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/version")
        assert response.status_code == 200
        data = response.json()
        assert data["service"] == "identity-service"
        assert data["version"] == "0.1.0"


@pytest.mark.asyncio
async def test_info_endpoint():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/info")
        assert response.status_code == 200
        data = response.json()
        assert data["service"] == "identity-service"
        assert data["version"] == "0.1.0"
        assert data["status"] == "UP"
        assert data["description"]
