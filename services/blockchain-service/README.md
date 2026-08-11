# Blockchain Service

Blockchain integrity ledger for JusticeChain OS.

## Overview

Anchors the SHA-256 content hash of each uploaded legal asset as a committed
record with a deterministic transaction ID. Two interchangeable backends behind
a `BlockchainAdapter` contract:

- **PostgreSQL (default in Docker)** — `PostgresLedgerAdapter` persists records
  to `blockchain.ledger_records` so integrity fingerprints survive service
  restarts. Every record carries an HMAC-SHA256 signature over its canonical
  fields; `verify_integrity` re-derives the signature, so any direct edit to
  the table is detected as tampering.
- **Memory (default locally)** — `DemoLedgerAdapter` in-memory demo for fast
  unit tests without a database.

There is **no real Hyperledger Fabric / EVM network** — this service is the
durable application-level ledger behind the documented `BlockchainAdapter`
contract.

## Features

- `POST /ledger/records` — commit a content hash (asset_id, content_hash, owner_id, asset_version)
- `GET /ledger/records/{asset_id}` — read the committed record (404 if absent)
- `POST /ledger/records/{asset_id}/verify` — verify a candidate hash, including
  re-checking the stored HMAC signature to catch tampering
- Deterministic transaction IDs derived from asset + content + version
- Durable, tamper-evident storage in PostgreSQL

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

# Run service (memory backend)
python -m app.main

# Run tests
pytest

# Lint
ruff check .

# Type check
mypy app
```

### Live PostgreSQL tests

Live integration tests are skipped unless `POSTGRES_TEST_URL` is set:

```bash
docker compose up -d postgres
python -m alembic -c infrastructure/postgres/alembic.ini upgrade head
$env:POSTGRES_TEST_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/justicechain"
pytest services/blockchain-service -k postgres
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

- `LEDGER_NAME` - identifier for the ledger (default: `demo-ledger-v1`)
- `LEDGER_BACKEND` - `postgres` (durable) or `memory` (demo, default)
- `DATABASE_URL` - PostgreSQL connection string used when `LEDGER_BACKEND=postgres`
- `LEDGER_SIGNATURE_KEY` - HMAC key guarding tamper-evidence for ledger records