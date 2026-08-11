# Vault Service

Legal asset storage & encryption service for JusticeChain OS.

## Overview

Owns the Mission-001 legal-asset vertical slice: AES-256-GCM encryption, MinIO
object storage, and asset metadata persistence. The service is the single
authoritative owner of encryption and storage — the Gateway and Web never touch
blob bytes directly.

## Pipeline (upload)

```
client -> Gateway POST /api/assets/upload -> Vault POST /assets/upload
                                             1. validate type/size (PDF/DOCX/PNG/JPG, <=25MB)
                                             2. AES-256-GCM encrypt (random 12-byte nonce)
                                             3. store nonce+ciphertext blob in MinIO
                                             4. save metadata to InMemoryAssetRepository
                                             5. return AssetSummary
```

## API Endpoints

- `GET /health` — service health
- `GET /version` — version info
- `GET /info` — service info
- `POST /assets/upload` — multipart upload (multipart field `file`, `owner_id`)
- `GET /assets` — list stored assets, newest first
- `GET /assets/{asset_id}` — single asset metadata

## Encryption Protocol

- Algorithm: **AES-256-GCM** (`app/services/encryption_service.py`).
- A fresh random 12-byte nonce is generated per upload.
- Stored blob format: `nonce (12B) + ciphertext + auth tag`.
- Key resolution (`EncryptionService.from_env_key`): a 64-char hex or a
  base64/32-byte key in `ENCRYPTION_KEY`, otherwise a stable SHA-256 digest of
  the dev secret.

## Storage Layout (MinIO)

- Bucket: `justicechain-assets` (configurable via `MINIO_BUCKET`).
- Object key: `{asset_id}/{filename}` — encrypted blob only (no plaintext at rest).
- Adapter: `app/infrastructure/storage/min_storage.py` (MinIO)
  with contract `StorageAdapter` (`upload`, `download`, `exists`, `delete`, `list`).

## Repository

- `InMemoryAssetRepository` satisfies `AssetRepository`
  (`save`, `find_by_id`, `find_all`, `delete`) with newest-first ordering.
- Swapping to PostgreSQL in a later mission requires zero service-level code
  changes.

## Error Mapping

| Condition | Code |
|-----------|------|
| Unsupported type/extension | 400 |
| File > 25MB | 413 |
| Asset missing | 404 |
| AES encryption failure | 500 |
| MinIO storage failure | 500 |

## Configuration

Environment variables:

- `MINIO_ENDPOINT` (default `localhost:9000`)
- `MINIO_ACCESS_KEY`, `MINIO_SECRET_KEY` (default `minioadmin`)
- `MINIO_BUCKET` (default `justicechain-assets`)
- `ENCRYPTION_KEY` (dev fallback provided)
- `MAX_UPLOAD_BYTES` (default 25 MB)
- `PERSISTENCE_BACKEND` - `memory` (default, dev) or `postgres` (durable assets/audit/integrity/access keys; only blinded key digests are stored, so keys survive a restart)
- `DATABASE_URL` - asyncpg URL required when `PERSISTENCE_BACKEND=postgres`

## Development

```bash
pip install -e ".[dev]"
python -m app.main          # runs on :8000
pytest                      # unit + integration (uses in-memory fakes)
ruff check .
mypy .
```