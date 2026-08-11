"""mission-008 judge access keys

Revision ID: 0003_share_and_access_keys
Revises: 0002_blockchain_ledger
Create Date: 2026-08-11

Adds the vault's blinded access-key store (``vault.access_keys``) and the
blockchain service's durable access-key anchor table
(``blockchain.access_key_records``) that backs the Judge-authority sharing
workflow. Only SHA-256 digests are persisted, never plaintext keys.
"""

import sqlalchemy as sa
from alembic import op

revision = "0003_share_and_access_keys"
down_revision = "0002_blockchain_ledger"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "access_keys",
        sa.Column("key_id", sa.Uuid(), primary_key=True),
        sa.Column("asset_id", sa.Uuid(), nullable=False),
        sa.Column("key_digest", sa.Text(), nullable=False),
        sa.Column("created_by", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("anchor_transaction_id", sa.Text(), nullable=True),
        schema="vault",
    )
    op.create_index(
        "ix_vault_access_keys_asset_digest",
        "access_keys",
        ["asset_id", "key_digest"],
        schema="vault",
    )

    op.create_table(
        "access_key_records",
        sa.Column("ledger_name", sa.Text(), nullable=False),
        sa.Column("asset_id", sa.Text(), primary_key=True),
        sa.Column("key_digest", sa.Text(), nullable=False),
        sa.Column("actor_user_id", sa.Text(), nullable=False),
        sa.Column("transaction_id", sa.Text(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("signature", sa.Text(), nullable=False),
        schema="blockchain",
    )


def downgrade() -> None:
    op.drop_table("access_key_records", schema="blockchain")
    op.drop_index("ix_vault_access_keys_asset_digest", table_name="access_keys", schema="vault")
    op.drop_table("access_keys", schema="vault")