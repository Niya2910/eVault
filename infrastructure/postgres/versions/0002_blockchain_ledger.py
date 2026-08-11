"""mission-007 durable blockchain ledger

Revision ID: 0002_blockchain_ledger
Revises: 0001_initial
Create Date: 2026-08-10

Adds a durable, tamper-evident ledger table in the ``blockchain`` schema,
backing the Blockchain Service's persistent ``PostgresLedgerAdapter``. Every
row stores an HMAC-SHA256 signature over its canonical fields so direct edits
to the table are detectable during integrity verification.
"""

import sqlalchemy as sa
from alembic import op

revision = "0002_blockchain_ledger"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ledger_records",
        sa.Column("ledger_name", sa.Text(), nullable=False),
        sa.Column("asset_id", sa.Text(), primary_key=True),
        sa.Column("content_hash", sa.Text(), nullable=False),
        sa.Column("owner_id", sa.Text(), nullable=False),
        sa.Column("asset_version", sa.Integer(), nullable=False),
        sa.Column("transaction_id", sa.Text(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("signature", sa.Text(), nullable=False),
        schema="blockchain",
    )


def downgrade() -> None:
    op.drop_table("ledger_records", schema="blockchain")
