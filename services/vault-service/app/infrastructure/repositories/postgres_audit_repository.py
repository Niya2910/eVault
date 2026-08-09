"""PostgreSQL-backed AuditRepository for the Vault service.

Append-only contract. Events are returned newest-first ordered by
``occurred_at DESC`` (with the UUID as a deterministic tie-breaker).
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from shared.database import Database
from sqlalchemy import insert, select

from app.domain.entities.asset_audit_event import AssetAuditEvent, AuditEventType
from app.domain.repositories.audit_repository import AuditRepository
from app.infrastructure.postgres_tables import audit_events


class PostgresAuditRepository(AuditRepository):
    """AuditRepository backed by the shared PostgreSQL ``vault.audit_events``."""

    def __init__(self, database: Database) -> None:
        self._db = database

    def append(self, event: AssetAuditEvent) -> None:
        self._db.run(self._append(event))

    async def _append(self, event: AssetAuditEvent) -> None:
        stmt = insert(audit_events).values(
            {
                "event_id": UUID(event.event_id),
                "asset_id": UUID(event.asset_id),
                "actor_user_id": event.actor_user_id,
                "event_type": event.event_type.value,
                "metadata": event.metadata,
                "occurred_at": event.timestamp,
            }
        )
        async with self._db.session_factory() as session:
            try:
                await session.execute(stmt)
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    def list_for_asset(self, asset_id: str) -> list[AssetAuditEvent]:
        return self._db.run(self._list_for_asset(asset_id))

    async def _list_for_asset(self, asset_id: str) -> list[AssetAuditEvent]:
        stmt = (
            select(audit_events)
            .where(audit_events.c.asset_id == UUID(asset_id))
            .order_by(audit_events.c.occurred_at.desc(), audit_events.c.event_id.desc())
        )
        async with self._db.session_factory() as session:
            result = await session.execute(stmt)
            rows = result.mappings().all()
        return [_audit_event(row) for row in rows]

    def list_all(self) -> list[AssetAuditEvent]:
        return self._db.run(self._list_all())

    async def _list_all(self) -> list[AssetAuditEvent]:
        stmt = select(audit_events).order_by(audit_events.c.occurred_at.desc())
        async with self._db.session_factory() as session:
            result = await session.execute(stmt)
            rows = result.mappings().all()
        return [_audit_event(row) for row in rows]


def _audit_event(row: object) -> AssetAuditEvent:
    data: dict[str, Any] = dict(row.items())  # type: ignore[attr-defined]
    return AssetAuditEvent(
        event_id=str(data["event_id"]),
        event_type=AuditEventType(str(data["event_type"])),
        actor_user_id=str(data["actor_user_id"]),
        asset_id=str(data["asset_id"]),
        timestamp=data["occurred_at"],
        metadata=dict(data["metadata"] or {}),
    )


__all__ = ["PostgresAuditRepository"]
