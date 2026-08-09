"""PostgreSQL-backed user repository for the Identity service auth slice.

A drop-in durable replacement for :class:`InMemoryUserStore` exposing the same
auth interface (``find_by_email``, ``find_by_user_id``, ``verify_password`` and
``authenticate``) against ``identity.users``. Seeding is strictly idempotent
and never overwrites an existing bcrypt hash, so a restart does not reset the
user's password.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

import bcrypt
from shared.database import Database
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.auth.role import Role
from app.auth.user_store import AuthUser, build_seeded_users
from app.infrastructure.identity_tables import users


class PostgresUserRepository:
    """User store backed by the shared PostgreSQL ``identity.users`` table."""

    def __init__(self, database: Database) -> None:
        self._db = database

    def seed_default_users(self) -> None:
        """Idempotently insert the four demo users that do not yet exist.

        ``ON CONFLICT DO NOTHING`` keyed on email keeps any pre-existing bcrypt
        hash intact across service restarts.
        """
        self._db.run(self._seed_default_users())

    async def _seed_default_users(self) -> None:
        stmt = pg_insert(users)
        async with self._db.session_factory() as session:
            try:
                for seeded in build_seeded_users():
                    now = datetime.now(UTC)
                    row = {
                        "user_id": uuid.UUID(seeded.user_id),
                        "email": seeded.email,
                        "role": seeded.role.value,
                        "organization_id": (
                            uuid.UUID(seeded.organization_id)
                            if seeded.organization_id is not None
                            else None
                        ),
                        "password_hash": seeded.password_hash,
                        "is_active": True,
                        "created_at": now,
                        "updated_at": None,
                    }
                    await session.execute(
                        stmt.values(**row).on_conflict_do_nothing(index_elements=[users.c.email])
                    )
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    def find_by_email(self, email: str) -> AuthUser | None:
        return self._db.run(self._find_by_email(email))

    async def _find_by_email(self, email: str) -> AuthUser | None:
        stmt = select(users).where(func.lower(users.c.email) == email.lower())
        async with self._db.session_factory() as session:
            result = await session.execute(stmt)
            row = result.mappings().first()
        return _to_auth_user(row) if row else None

    def find_by_user_id(self, user_id: str) -> AuthUser | None:
        return self._db.run(self._find_by_user_id(user_id))

    async def _find_by_user_id(self, user_id: str) -> AuthUser | None:
        stmt = select(users).where(users.c.user_id == uuid.UUID(user_id))
        async with self._db.session_factory() as session:
            result = await session.execute(stmt)
            row = result.mappings().first()
        return _to_auth_user(row) if row else None

    def verify_password(self, plaintext: str, password_hash: str) -> bool:
        try:
            return bcrypt.checkpw(plaintext.encode("utf-8"), password_hash.encode("ascii"))
        except ValueError:
            return False

    def authenticate(self, email: str, password: str) -> AuthUser | None:
        user = self.find_by_email(email)
        if user is None:
            return None
        if not self.verify_password(password, user.password_hash):
            return None
        return user


def _to_auth_user(row: object) -> AuthUser:
    data: dict[str, Any] = dict(row.items())  # type: ignore[attr-defined]
    return AuthUser(
        user_id=str(data["user_id"]),
        email=str(data["email"]),
        role=Role(str(data["role"])),
        organization_id=str(data["organization_id"]) if data["organization_id"] else None,
        password_hash=str(data["password_hash"]),
    )


__all__ = ["PostgresUserRepository"]
