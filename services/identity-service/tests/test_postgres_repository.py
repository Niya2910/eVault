"""Live integration tests for the Identity service Postgres user repository.

These tests exercise ``PostgresUserRepository`` against a real PostgreSQL and
are skipped unless ``POSTGRES_TEST_URL`` is set, e.g.::

    docker compose up -d postgres
    python -m alembic -c infrastructure/postgres/alembic.ini upgrade head
    $env:POSTGRES_TEST_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/justicechain"
    pytest services/identity-service -k postgres
"""

from __future__ import annotations

import os
import uuid

import pytest
from shared.database import Database

from app.auth.role import Role
from app.infrastructure.postgres_user_repository import PostgresUserRepository

POSTGRES_TEST_URL = os.getenv("POSTGRES_TEST_URL")

pytestmark = [
    pytest.mark.skipif(not POSTGRES_TEST_URL, reason="POSTGRES_TEST_URL not set"),
]


@pytest.fixture()
def repo() -> PostgresUserRepository:
    assert POSTGRES_TEST_URL is not None
    return PostgresUserRepository(Database(POSTGRES_TEST_URL))


def test_seed_is_idempotent_and_preserves_existing_hash(repo: PostgresUserRepository) -> None:
    repo.seed_default_users()

    first = repo.find_by_email("admin@justicechain.local")
    assert first is not None
    assert first.role == Role.ADMIN

    repo.seed_default_users()
    second = repo.find_by_email("admin@justicechain.local")
    assert second is not None
    assert second.password_hash == first.password_hash


def test_authenticate_round_trip(repo: PostgresUserRepository) -> None:
    admin = repo.find_by_email("admin@justicechain.local")
    assert admin is not None
    assert repo.verify_password("wrong-password", admin.password_hash) is False
    assert repo.authenticate("admin@justicechain.local", "Admin@123") is not None
    assert repo.authenticate("admin@justicechain.local", "wrong") is None


def test_find_by_user_id(repo: PostgresUserRepository) -> None:
    admin = repo.find_by_email("admin@justicechain.local")
    assert admin is not None
    found = repo.find_by_user_id(admin.user_id)
    assert found is not None
    assert found.email == admin.email
    assert found.role == Role.ADMIN
    assert found.user_id == admin.user_id


def test_find_by_email_case_insensitive(repo: PostgresUserRepository) -> None:
    found = repo.find_by_email("ADMIN@JUSTICECHAIN.LOCAL")
    assert found is not None
    assert found.email == "admin@justicechain.local"


def test_missing_user(repo: PostgresUserRepository) -> None:
    assert repo.find_by_email("nobody@justicechain.local") is None
    assert repo.find_by_user_id(str(uuid.uuid4())) is None
    assert repo.authenticate("nobody@justicechain.local", "x") is None


def test_role_validation(repo: PostgresUserRepository) -> None:
    judge = repo.find_by_email("judge@justicechain.local")
    assert judge is not None
    assert judge.role == Role.JUDGE
