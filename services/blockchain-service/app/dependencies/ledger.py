"""FastAPI dependency wiring for the Blockchain Service."""

from app.domain.ledger import BlockchainAdapter
from app.infrastructure.demo_ledger import DemoLedgerAdapter

_ledger_adapter: DemoLedgerAdapter = DemoLedgerAdapter()


def get_ledger_adapter() -> BlockchainAdapter:
    return _ledger_adapter


def get_demo_ledger() -> DemoLedgerAdapter:
    return _ledger_adapter


__all__ = ["get_demo_ledger", "get_ledger_adapter"]
