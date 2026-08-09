"""SQLAlchemy Table definitions for the Identity service against shared Postgres.

Mirrors of the Alembic-created schema used by the durable repository adapters.
"""

from __future__ import annotations

import sqlalchemy as sa

users = sa.Table(
    "users",
    sa.MetaData(),
    sa.Column("user_id", sa.Uuid(), primary_key=True),
    sa.Column("email", sa.Text(), nullable=False),
    sa.Column("role", sa.Text(), nullable=False),
    sa.Column("organization_id", sa.Uuid(), nullable=True),
    sa.Column("password_hash", sa.Text(), nullable=False),
    sa.Column("is_active", sa.Boolean(), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    schema="identity",
)

__all__ = ["users"]
