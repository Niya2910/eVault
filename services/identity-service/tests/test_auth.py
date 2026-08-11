"""Tests for the auth slice: login, bcrypt, JWT, and /auth/me."""

import datetime

import jwt as pyjwt
import pytest
from fastapi.testclient import TestClient

from app.auth.role import Role
from app.auth.token_service import TokenService
from app.auth.user_store import InMemoryUserStore
from app.main import app

client = TestClient(app)


@pytest.fixture
def store() -> InMemoryUserStore:
    return InMemoryUserStore()


@pytest.fixture
def token_service() -> TokenService:
    return TokenService()


def test_seeded_credentials_login_success() -> None:
    response = client.post(
        "/auth/login", json={"email": "admin@justicechain.local", "password": "Admin@123"}
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["token_type"] == "bearer"
    assert isinstance(payload["expires_in"], int) and payload["expires_in"] > 0
    assert payload["user"]["email"] == "admin@justicechain.local"
    assert payload["user"]["role"] == "ADMIN"
    assert payload["user"]["organization_id"] is None
    assert "access_token" in payload


def test_login_rejects_bad_password() -> None:
    response = client.post(
        "/auth/login", json={"email": "admin@justicechain.local", "password": "Wrong123"}
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "invalid email or password"


def test_login_rejects_unknown_email() -> None:
    response = client.post(
        "/auth/login", json={"email": "nobody@justicechain.local", "password": "Admin@123"}
    )
    assert response.status_code == 401


def test_login_lockout_after_repeated_failures() -> None:
    payload = {"email": "lockout@justicechain.local", "password": "Wrong123"}
    for _ in range(5):
        response = client.post("/auth/login", json=payload)
        assert response.status_code == 401
    response = client.post("/auth/login", json=payload)
    assert response.status_code == 429
    assert "too many failed login attempts" in response.json()["detail"]


def test_login_success_resets_failure_counter() -> None:
    payload = {"email": "citizen@justicechain.local", "password": "Wrong123"}
    for _ in range(3):
        assert client.post("/auth/login", json=payload).status_code == 401
    success = client.post(
        "/auth/login", json={"email": "citizen@justicechain.local", "password": "Citizen@123"}
    )
    assert success.status_code == 200


def test_all_test_personas_login() -> None:
    personas = {
        "admin@justicechain.local": ("Admin@123", "ADMIN"),
        "judge@justicechain.local": ("Judge@123", "JUDGE"),
        "lawyer@justicechain.local": ("Lawyer@123", "LAWYER"),
        "citizen@justicechain.local": ("Citizen@123", "CITIZEN"),
    }
    for email, (password, role) in personas.items():
        response = client.post("/auth/login", json={"email": email, "password": password})
        assert response.status_code == 200, email
        assert response.json()["user"]["role"] == role, email


def test_bcrypt_roundtrip(store: InMemoryUserStore) -> None:
    user = store.find_by_email("judge@justicechain.local")
    assert user is not None
    assert store.verify_password("Judge@123", user.password_hash) is True
    assert store.verify_password("Nope@123", user.password_hash) is False
    assert user.role == Role.JUDGE


def test_seeded_users_use_bcrypt_hashes() -> None:
    store = InMemoryUserStore()
    for user in store._users.values():
        assert user.password_hash.startswith("$2b$")


def test_jwt_has_expected_claims(token_service: TokenService, store: InMemoryUserStore) -> None:
    user = store.find_by_email("lawyer@justicechain.local")
    assert user is not None
    token, _ = token_service.issue_token(user)
    claims = token_service.decode_token(token)
    assert claims["user_id"] == user.user_id
    assert claims["email"] == user.email
    assert claims["role"] == "LAWYER"
    assert claims["organization_id"] is None
    assert isinstance(claims["iat"], int)
    assert isinstance(claims["exp"], int)


def test_jwt_expiry_validation(token_service: TokenService, store: InMemoryUserStore) -> None:
    user = store.find_by_email("citizen@justicechain.local")
    assert user is not None
    now = datetime.datetime.now(datetime.UTC)
    token = pyjwt.encode(
        {
            "user_id": user.user_id,
            "email": user.email,
            "role": user.role.value,
            "organization_id": user.organization_id,
            "iat": int(now.timestamp()) - 7200,
            "exp": int((now - datetime.timedelta(hours=1)).timestamp()),
        },
        token_service.secret,
        algorithm="HS256",
    )
    with pytest.raises(pyjwt.ExpiredSignatureError):
        token_service.decode_token(token)


def test_me_returns_profile() -> None:
    login = client.post(
        "/auth/login", json={"email": "citizen@justicechain.local", "password": "Citizen@123"}
    )
    token = login.json()["access_token"]
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "citizen@justicechain.local"
    assert body["role"] == "CITIZEN"


def test_me_rejects_missing_token() -> None:
    response = client.get("/auth/me")
    assert response.status_code == 401
    assert response.json()["detail"] == "missing bearer token"


def test_me_rejects_garbage_token() -> None:
    response = client.get("/auth/me", headers={"Authorization": "Bearer not.a.jwt"})
    assert response.status_code == 401


def test_logout_clears_cookie() -> None:
    response = client.post("/auth/logout")
    assert response.status_code == 200
    assert response.json()["status"] == "logged_out"
    set_cookie = response.headers.get("set-cookie", "")
    assert "justicechain_session=" in set_cookie
