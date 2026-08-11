"""Access-key entity for the Judge authority sharing flow.

A Judge generates a high-entropy access key for a specific asset. The server
never persists the plaintext key; only its SHA-256 digest (bound to the asset
id) is stored so a database leak cannot be replayed against the content gate.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import uuid4


@dataclass
class AccessKeyRecord:
    """A stored (blinded) access key and its issuance metadata."""

    key_id: str = field(default_factory=lambda: str(uuid4()))
    asset_id: str = ""
    key_digest: str = ""
    created_by: str = ""
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    revoked_at: datetime | None = None
    anchor_transaction_id: str | None = None

    @property
    def revoked(self) -> bool:
        return self.revoked_at is not None

    def revoke(self) -> None:
        if self.revoked_at is None:
            self.revoked_at = datetime.now(UTC)

    def to_dict(self) -> dict[str, object]:
        """Public view of a stored key — never exposes ``key_digest``."""
        return {
            "key_id": self.key_id,
            "asset_id": self.asset_id,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat(),
            "revoked_at": self.revoked_at.isoformat() if self.revoked_at else None,
            "anchor_transaction_id": self.anchor_transaction_id,
        }


__all__ = ["AccessKeyRecord"]
