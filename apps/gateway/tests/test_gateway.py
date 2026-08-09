"""Tests for the JusticeChain Gateway service."""

import asyncio
import os
from datetime import datetime

import httpx
import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("IDENTITY_SERVICE_URL", "http://identity-service:8000")
os.environ.setdefault("VAULT_SERVICE_URL", "http://vault-service:8000")
os.environ.setdefault("REQUEST_TIMEOUT_SECONDS", "2.0")

from apps.gateway.main import app, fetch_status

client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "UP"
    assert body["service"] == "gateway"
    assert "timestamp" in body
    datetime.fromisoformat(body["timestamp"])


async def _up_fetch(client, service_name: str, base_url: str) -> dict[str, object]:
    return {
        "service": service_name,
        "status": "UP",
        "details": {"service": service_name, "version": "0.1.0", "status": "UP"},
    }


async def _offline_fetch(client, service_name: str, base_url: str) -> dict[str, object]:
    return {
        "service": service_name,
        "status": "OFFLINE",
        "details": {"service": service_name, "error": "unreachable"},
    }


def test_platform_status_all_up(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("apps.gateway.main.fetch_status", _up_fetch)
    response = client.get("/platform/status")
    assert response.status_code == 200
    body = response.json()
    assert body["gateway"] == "UP"
    assert len(body["services"]) == 3
    assert all(item["status"] == "UP" for item in body["services"])
    assert [item["service"] for item in body["services"]] == [
        "identity-service",
        "vault-service",
        "ai-service",
    ]


def test_platform_status_partial_offline(monkeypatch: pytest.MonkeyPatch) -> None:
    async def partial_fetch(client, service_name: str, base_url: str) -> dict[str, object]:
        if service_name == "vault-service":
            return await _offline_fetch(client, service_name, base_url)
        return await _up_fetch(client, service_name, base_url)

    monkeypatch.setattr("apps.gateway.main.fetch_status", partial_fetch)
    response = client.get("/platform/status")
    assert response.status_code == 200
    body = response.json()
    by_name = {item["service"]: item for item in body["services"]}
    assert by_name["identity-service"]["status"] == "UP"
    assert by_name["vault-service"]["status"] == "OFFLINE"


def test_platform_status_total_offline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("apps.gateway.main.fetch_status", _offline_fetch)
    response = client.get("/platform/status")
    assert response.status_code == 200
    assert all(item["status"] == "OFFLINE" for item in response.json()["services"])


class _AlwaysFailClient:
    async def get(self, url: str):
        raise httpx.ConnectError("connection refused")


class _FakeResponse:
    def raise_for_status(self) -> None:
        return None

    def json(self):
        return {"service": "identity-service", "version": "0.1.0", "status": "UP"}


class _SuccessClient:
    async def get(self, url: str) -> _FakeResponse:
        return _FakeResponse()


def test_fetch_status_falls_back_on_network_error() -> None:
    result = asyncio.run(fetch_status(_AlwaysFailClient(), "identity-service", "http://x:1"))
    assert result["status"] == "OFFLINE"
    assert result["service"] == "identity-service"
    assert "error" in result["details"]


def test_fetch_status_success() -> None:
    result = asyncio.run(fetch_status(_SuccessClient(), "identity-service", "http://x:1"))
    assert result["status"] == "UP"
    assert result["details"]["service"] == "identity-service"
