# Blockchain Service

Demo blockchain integrity ledger for JusticeChain OS.

## Overview

Hosts an append-only integrity ledger (`DemoLedgerAdapter`) that anchors the
SHA-256 content hash of each uploaded legal asset as a committed record with a
deterministic transaction ID. There is **no real Hyperledger Fabric** — the
ledger is an in-memory demo behind a `BlockchainAdapter` contract so a real
distributed ledger can be swapped in later.

## Features

- `POST /ledger/records` — commit a content hash (asset_id, content_hash, owner_id, asset_version)
- `GET /ledger/records/{asset_id}` — read the committed record (404 if absent)
- `POST /ledger/records/{asset_id}/verify` — compare a candidate hash against the record
- Deterministic transaction IDs derived from asset + content + version

## API Endpoints

- `GET /health` — health check
- `GET /version` — service version
- `GET /info` — service metadata (includes `ledger` name)
- `POST /ledger/records` — register a record
- `GET /ledger/records/{asset_id}` — fetch a record
- `POST /ledger/records/{asset_id}/verify` — verify a hash

## Development

```bash
# Install dependencies
pip install -e ".[dev]"

# Run service
python -m app.main

# Run tests
pytest

# Lint
ruff check .

# Type check
mypy app
```

## Docker

```bash
# Build
docker build -t blockchain-service .

# Run
docker run -p 8000:8000 blockchain-service
```

## Configuration

Environment variables (see `.env.example`):

- `LEDGER_NAME` - identifier for the demo ledger (default: `demo-ledger-v1`)
