"""mission-005 persistence schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-08-10

Creates the durable PostgreSQL tables for the Identity, Vault, Blockchain, and
Audit services. Schemas themselves are provisioned by infrastructure/postgres/
init.sql on the first container start.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ------------------------------------------------------------------ users
    op.create_table(
        "users",
        sa.Column("user_id", sa.Uuid(), primary_key=True),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("email", name="uq_users_email"),
        schema="identity",
    )

    # --------------------------------------------------------- organizations
    op.create_table(
        "organizations",
        sa.Column("organization_id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("organization_type", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        schema="identity",
    )

    # ----------------------------------------------------------- legal_assets
    op.create_table(
        "legal_assets",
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
        sa.Column("asset_version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("transaction_id", sa.Text(), nullable=True),
        sa.Column("integrity_status", sa.Text(), nullable=False),
        schema="vault",
    )
    op.create_index("ix_vault_legal_assets_owner", "legal_assets", ["owner_id"], schema="vault")

    # --------------------------------------------------------------- sessions
    # NOTE: marked UNKNOWN — the auth slice tracks a JWT revocation set in
    # memory rather than a persistent session aggregate. No table created.

    # --------------------------------------------------------------- versions
    op.create_table(
        "asset_versions",
        sa.Column("version_id", sa.Uuid(), primary_key=True),
        sa.Column("asset_id", sa.Uuid(), nullable=False),
        sa.Column("content_hash", sa.Text(), nullable=False),
        sa.Column("asset_version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["asset_id"], ["vault.legal_assets.asset_id"], name="fk_asset_versions_asset"
        ),
        schema="vault",
    )
    op.create_index("ix_vault_asset_versions_asset", "asset_versions", ["asset_id"], schema="vault")
    op.create_index(
        "uq_vault_asset_versions_version",
        "asset_versions",
        ["asset_id", "asset_version"],
        unique=True,
        schema="vault",
    )

    # ------------------------------------------------------------ audit_events
    op.create_table(
        "audit_events",
        sa.Column("event_id", sa.Uuid(), primary_key=True),
        sa.Column("asset_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Text(), nullable=False),
        sa.Column("event_type", sa.Text(), nullable=False),
        sa.Column("metadata", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        schema="vault",
    )
    op.create_index("ix_vault_audit_events_asset", "audit_events", ["asset_id"], schema="vault")
    op.create_index(
        "ix_vault_audit_events_asset_time",
        "audit_events",
        ["asset_id", "occurred_at"],
        schema="vault",
    )

    # ------------------------------------------------------- integrity_records
    op.create_table(
        "integrity_records",
        sa.Column("asset_id", sa.Uuid(), primary_key=True),
        sa.Column("content_hash", sa.Text(), nullable=False),
        sa.Column("ledger_name", sa.Text(), nullable=False),
        sa.Column("transaction_id", sa.Text(), nullable=False),
        sa.Column("registration_state", sa.Text(), nullable=False),
        sa.Column("owner_id", sa.Text(), nullable=False),
        sa.Column("asset_version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("registered_at", sa.DateTime(timezone=True), nullable=False),
        schema="vault",
    )


def downgrade() -> None:
    op.drop_table("integrity_records", schema="vault")
    op.drop_index("ix_vault_audit_events_asset_time", table_name="audit_events", schema="vault")
    op.drop_index("ix_vault_audit_events_asset", table_name="audit_events", schema="vault")
    op.drop_table("audit_events", schema="vault")
    op.drop_index("ix_vault_asset_versions_asset", table_name="asset_versions", schema="vault")
    op.drop_index("uq_vault_asset_versions_version", table_name="asset_versions", schema="vault")
    op.drop_table("asset_versions", schema="vault")
    op.drop_index("ix_vault_legal_assets_owner", table_name="legal_assets", schema="vault")
    op.drop_table("legal_assets", schema="vault")
    op.drop_table("organizations", schema="identity")
    op.drop_table("users", schema="identity")
