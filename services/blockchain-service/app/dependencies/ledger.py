"""FastAPI dependency wiring for the Blockchain Service.

Selects the active ``BlockchainAdapter`` from settings:

- ``LEDGER_BACKEND=postgres`` (default in Docker) resolves the durable
  ``PostgresLedgerAdapter`` so records survive service restarts.
- ``LEDGER_BACKEND=memory`` (default locally) keeps the in-memory demo ledger
  for fast unit tests without a database.
"""

from app.config.settings import get_blockchain_settings
from app.domain.ledger import BlockchainAdapter
from app.infrastructure.demo_ledger import DemoLedgerAdapter
from app.infrastructure.postgres_ledger import PostgresLedgerAdapter

_settings = get_blockchain_settings()

if _settings.ledger_backend.lower() == "postgres":
    _ledger_adapter: BlockchainAdapter = PostgresLedgerAdapter(
        database_url=_settings.database_url,
        secret_key=_settings.ledger_signature_key,
        ledger_name=_settings.ledger_name,
    )
else:
    _ledger_adapter = DemoLedgerAdapter()


def get_ledger_adapter() -> BlockchainAdapter:
    return _ledger_adapter


def get_demo_ledger() -> DemoLedgerAdapter:
    assert isinstance(_ledger_adapter, DemoLedgerAdapter)
    return _ledger_adapter


__all__ = ["get_demo_ledger", "get_ledger_adapter"]
