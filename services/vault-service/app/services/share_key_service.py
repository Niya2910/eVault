"""Judge-authority access-key service for sharing a specific document.

A Judge generates a high-entropy access key for a single asset. Only the
``SHA-256`` digest of the key — bound to the asset id — is persisted, so the
plaintext key is shown to the Judge exactly once and is never stored or logged.
The key authorizes content reads for *any* authenticated role; brute-force
attempts on the explicit unlock endpoint are throttled per asset.

The key digest is also anchored to the demo blockchain ledger for auditability.
Anchoring is best-effort: a ledger outage does not block issuing the key, but
the generated key is still bound to the asset via the vault-side digest.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
from dataclasses import dataclass
from datetime import datetime

from app.domain.blockchain import BlockchainAdapter
from app.domain.entities.access_key import AccessKeyRecord
from app.domain.entities.asset_audit_event import AuditEventType
from app.domain.exceptions import AccessKeyLockedOutError, InvalidAccessKeyError
from app.domain.repositories.access_key_repository import AccessKeyRepository
from app.services.audit_service import AuditService

__all__ = [
    "KEY_BYTES",
    "GeneratedAccessKey",
    "ShareKeyService",
    "UnlockResult",
]

NAMESPACE = "justicechain:access:"
KEY_BYTES = 24
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_SECONDS = 30.0


@dataclass(frozen=True)
class GeneratedAccessKey:
    """The key handed back to a Judge — this is the only time it is returned."""

    access_key: str
    key_id: str
    asset_id: str
    created_by: str
    created_at: datetime
    anchor_transaction_id: str | None
    anchored: bool

    def to_dict(self) -> dict[str, object]:
        return {
            "access_key": self.access_key,
            "key_id": self.key_id,
            "asset_id": self.asset_id,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat(),
            "anchor_transaction_id": self.anchor_transaction_id,
            "anchored": self.anchored,
        }


@dataclass(frozen=True)
class UnlockResult:
    """Confirms a valid access key without ever revealing its digest."""

    asset_id: str
    key_id: str
    created_by: str
    created_at: datetime

    def to_dict(self) -> dict[str, object]:
        return {
            "asset_id": self.asset_id,
            "key_id": self.key_id,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat(),
        }


class ShareKeyService:
    """Generates, validates, and revokes judge-issued document access keys."""

    def __init__(
        self,
        *,
        repository: AccessKeyRepository,
        blockchain: BlockchainAdapter,
        audit: AuditService,
    ) -> None:
        self._repository = repository
        self._blockchain = blockchain
        self._audit = audit
        self._failures: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    @staticmethod
    def digest_for(asset_id: str, access_key: str) -> str:
        """Blind an access key so it is bound to exactly one asset."""
        return hashlib.sha256(f"{NAMESPACE}{asset_id}:{access_key}".encode()).hexdigest()

    def generate(self, *, asset_id: str, actor_user_id: str) -> GeneratedAccessKey:
        access_key = secrets.token_urlsafe(KEY_BYTES)
        digest = self.digest_for(asset_id, access_key)
        record = AccessKeyRecord(
            asset_id=asset_id,
            key_digest=digest,
            created_by=actor_user_id,
        )

        anchor_transaction_id: str | None = None
        anchored = False
        try:
            anchor = self._blockchain.register_access_key(
                asset_id=asset_id,
                key_digest=digest,
                actor_user_id=actor_user_id,
            )
            anchor_transaction_id = anchor.transaction_id
            anchored = True
        except Exception:
            # Best-effort ledger anchoring: the vault store is authoritative.
            pass

        record.anchor_transaction_id = anchor_transaction_id
        self._repository.save(record)
        self._audit.record(
            event_type=AuditEventType.ACCESS_KEY_GENERATED,
            actor_user_id=actor_user_id,
            asset_id=asset_id,
            metadata={
                "key_id": record.key_id,
                "anchored": anchored,
                "anchor_transaction_id": anchor_transaction_id,
            },
        )
        return GeneratedAccessKey(
            access_key=access_key,
            key_id=record.key_id,
            asset_id=asset_id,
            created_by=actor_user_id,
            created_at=record.created_at,
            anchor_transaction_id=anchor_transaction_id,
            anchored=anchored,
        )

    def unlock(self, *, asset_id: str, access_key: str, actor_user_id: str) -> UnlockResult:
        self._enforce_lockout(asset_id)
        record = self._repository.find_by_digest(asset_id, self.digest_for(asset_id, access_key))
        if record is None:
            self._note_failure(asset_id)
            raise InvalidAccessKeyError(asset_id)
        self._clear_failures(asset_id)
        self._audit.record(
            event_type=AuditEventType.ACCESS_KEY_UNLOCKED,
            actor_user_id=actor_user_id,
            asset_id=asset_id,
            metadata={"key_id": record.key_id},
        )
        return UnlockResult(
            asset_id=asset_id,
            key_id=record.key_id,
            created_by=record.created_by,
            created_at=record.created_at,
        )

    def has_valid_key(self, asset_id: str, access_key: str | None) -> bool:
        """Guard for content reads: true only for a live, correct digest."""
        if not access_key:
            return False
        digest = self.digest_for(asset_id, access_key)
        record = self._repository.find_by_digest(asset_id, digest)
        if record is None:
            return False
        return hmac.compare_digest(record.key_digest, digest)

    def revoke_all(self, *, asset_id: str, actor_user_id: str) -> int:
        count = self._repository.revoke_all(asset_id)
        if count:
            self._audit.record(
                event_type=AuditEventType.ACCESS_KEY_REVOKED,
                actor_user_id=actor_user_id,
                asset_id=asset_id,
                metadata={"revoked": count},
            )
        return count

    def list_for_asset(self, asset_id: str) -> list[dict[str, object]]:
        return [record.to_dict() for record in self._repository.list_for_asset(asset_id)]

    # ------------------------------------------------------ brute-force guard
    def _enforce_lockout(self, asset_id: str) -> None:
        now = time.monotonic()
        with self._lock:
            recent = [t for t in self._failures.get(asset_id, []) if now - t < LOCKOUT_SECONDS]
            self._failures[asset_id] = recent
            attempts = len(recent)
        if attempts >= MAX_FAILED_ATTEMPTS:
            raise AccessKeyLockedOutError(asset_id, LOCKOUT_SECONDS)

    def _note_failure(self, asset_id: str) -> None:
        with self._lock:
            self._failures.setdefault(asset_id, []).append(time.monotonic())

    def _clear_failures(self, asset_id: str) -> None:
        with self._lock:
            self._failures.pop(asset_id, None)
