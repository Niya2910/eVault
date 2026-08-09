"""In-memory AI status tracker for assets.

Mission-004 requires the status registry to be in-memory; it resets on restart.
Recorded entries never fabricate an INDEXED state: success is recorded only
after the vector payload was committed.
"""

from __future__ import annotations

from app.domain.models import AIStatus, AIStatusRecord

__all__ = ["AIStatusStore"]


class AIStatusStore:
    def __init__(self) -> None:
        self._records: dict[str, AIStatusRecord] = {}

    def set(self, asset_id: str, status: AIStatus, error: str | None = None) -> None:
        self._records[asset_id] = AIStatusRecord(asset_id=asset_id, status=status, error=error)

    def get(self, asset_id: str) -> AIStatusRecord:
        return self._records.get(
            asset_id, AIStatusRecord(asset_id=asset_id, status=AIStatus.NOT_INDEXED)
        )

    def records(self) -> list[AIStatusRecord]:
        return list(self._records.values())
