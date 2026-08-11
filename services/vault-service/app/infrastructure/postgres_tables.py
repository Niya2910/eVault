"""SQLAlchemy Table definitions for the Vault service against shared Postgres.

These mirrors of the Alembic-created schema are used by the durable repository
adapters. Columns map one-to-one with migration ``0001_initial``.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

legal_assets = sa.Table(
    "legal_assets",
    sa.MetaData(),
    sa.Column("asset_id", sa.Uuid(), primary_key=True),
    sa.Column("asset_name", sa.Text(), nullable=False),
    sa.Column("asset_type", sa.Text(), nullable=False),
    sa.Column("mime_type", sa.Text(), nullable=False),
    sa.Column("file_size", sa.BigInteger(), nullable=False),
    sa.Column("owner_id", sa.Text(), nullable=False),
    sa.Column("storage_key", sa.Text(), nullable=False),
    sa.Column("encryption_algorithm", sa.Text(), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("status", sa.Text(), nullable=False),
    sa.Column("content_hash", sa.Text(), nullable=True),
    sa.Column("asset_version", sa.Integer(), nullable=False),
    sa.Column("transaction_id", sa.Text(), nullable=True),
    sa.Column("integrity_status", sa.Text(), nullable=False),
    schema="vault",
)

asset_versions = sa.Table(
    "asset_versions",
    sa.MetaData(),
    sa.Column("version_id", sa.Uuid(), primary_key=True),
    sa.Column("asset_id", sa.Uuid(), nullable=False),
    sa.Column("content_hash", sa.Text(), nullable=False),
    sa.Column("asset_version", sa.Integer(), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    schema="vault",
)

audit_events = sa.Table(
    "audit_events",
    sa.MetaData(),
    sa.Column("event_id", sa.Uuid(), primary_key=True),
    sa.Column("asset_id", sa.Uuid(), nullable=False),
    sa.Column("actor_user_id", sa.Text(), nullable=False),
    sa.Column("event_type", sa.Text(), nullable=False),
    sa.Column("metadata", JSONB(), nullable=False),
    sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
    schema="vault",
)

integrity_records = sa.Table(
    "integrity_records",
    sa.MetaData(),
    sa.Column("asset_id", sa.Uuid(), primary_key=True),
    sa.Column("content_hash", sa.Text(), nullable=False),
    sa.Column("ledger_name", sa.Text(), nullable=False),
    sa.Column("transaction_id", sa.Text(), nullable=False),
    sa.Column("registration_state", sa.Text(), nullable=False),
    sa.Column("owner_id", sa.Text(), nullable=False),
    sa.Column("asset_version", sa.Integer(), nullable=False),
    sa.Column("registered_at", sa.DateTime(timezone=True), nullable=False),
    schema="vault",
)

access_keys = sa.Table(
    "access_keys",
    sa.MetaData(),
    sa.Column("key_id", sa.Uuid(), primary_key=True),
    sa.Column("asset_id", sa.Uuid(), nullable=False),
    sa.Column("key_digest", sa.Text(), nullable=False),
    sa.Column("created_by", sa.Text(), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("anchor_transaction_id", sa.Text(), nullable=True),
    schema="vault",
)

__all__ = [
    "access_keys",
    "asset_versions",
    "audit_events",
    "integrity_records",
    "legal_assets",
]
