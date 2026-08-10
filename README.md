# JusticeChain OS

Blockchain-based eVault system for legal records - improving access to justice through secure, transparent, and accessible legal record management.

## Overview

JusticeChain OS is a microservices-based platform built on blockchain technology (Hyperledger Fabric) for managing legal records with security, transparency, and accessibility for all stakeholders including lawyers, judges, clients, and court administrators.

## Architecture

```
justicechain-os/
├── apps/                    # Frontend applications
│   ├── web/                 # Public web portal
│   ├── admin/               # Admin dashboard
│   ├── gateway/             # API Gateway
│   └── docs/                # Documentation site
├── services/                # Backend microservices (12 services)
│   ├── identity-service     # Authentication & authorization
│   ├── vault-service        # Document storage & management
│   ├── blockchain-service   # Hyperledger Fabric integration
│   ├── trust-service        # Trust & verification
│   ├── workflow-service     # Legal workflow management
│   ├── ai-service           # AI-powered legal assistance
│   ├── search-service       # Full-text & vector search
│   ├── audit-service        # Audit logging & compliance
│   ├── policy-service       # Policy & access control
│   ├── integration-service  # External system integration
│   ├── notification-service # Notifications & alerts
│   └── analytics-service    # Analytics & reporting
├── shared/                  # Shared libraries
├── contracts/               # API contracts & schemas
├── infrastructure/          # Infrastructure configs
├── scripts/                 # Automation scripts
├── docs/                    # Documentation
└── tests/                   # Test suites
```

## Technology Stack

- **Language**: Python 3.12, TypeScript (Next.js)
- **Framework**: FastAPI, Next.js 14
- **Database**: PostgreSQL 16, Redis 7
- **Storage**: MinIO (S3-compatible)
- **Vector DB**: Qdrant
- **Blockchain**: Hyperledger Fabric (placeholder)
- **Message Queue**: Redis Streams
- **Containerization**: Docker, Docker Compose
- **Orchestration**: Kubernetes (configs in infrastructure/kubernetes)
- **Monitoring**: Prometheus, Grafana (configs in infrastructure/monitoring)
- **CI/CD**: GitHub Actions
- **Code Quality**: Ruff, mypy, pytest, pre-commit

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Python 3.12+ (for local development)
- Node.js 20+ (for frontend apps)

### Development Setup

```bash
# Clone repository
git clone <repository-url>
cd justicechain-os

# Copy environment template
cp .env.example .env

# Start Mission-000 + 001 + 002 + 003 services (gateway, identity, vault, blockchain, web)
docker compose up -d minio blockchain-service vault-service gateway identity-service web

# Gateway aggregates downstream status
curl http://localhost:8000/platform/status

# Frontend dashboard / encrypted upload UI
open http://localhost:3000/dashboard
open http://localhost:3000/dashboard/upload

# Encrypted upload via gateway (requires bearer token, see Mission-002)
TOKEN="$(curl -s -X POST http://localhost:8000/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@justicechain.local","password":"Admin@123"}' \
  | python -c 'import sys,json; print(json.load(sys.stdin)["access_token"])')"
curl -X POST http://localhost:8000/api/assets/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@contract.pdf;type=application/pdf" -F "owner_id=judge-1"
```

### Mission-000 (Connectivity Baseline)

- `GET /platform/status` on the gateway (`http://localhost:8000`) aggregates
  `/info` from identity and vault with per-service timeouts and OFFLINE fallback.
- The Next.js dashboard (`http://localhost:3000/dashboard`) renders gateway and
  service status and degrades gracefully across partial or complete outages.
- Inter-service URLs come from environment (`IDENTITY_SERVICE_URL`,
  `VAULT_SERVICE_URL`, `NEXT_PUBLIC_GATEWAY_URL`).

### Mission-001 (Encrypted Legal Asset Upload)

- Vault (`services/vault-service`) owns the full pipeline: type/size validation,
  **AES-256-GCM** encryption, MinIO blob storage, and metadata persistence.
- Gateway proxies `/api/assets/*` to the Vault Service — it performs no
  encryption and no direct storage access.
- Web `apps/web/app/dashboard/upload` provides a drag & drop upload UI with
  progress, success/error messages, and a newest-first asset list.
- Storage layout: encrypted blobs `{asset_id}/{filename}` in bucket
  `justicechain-assets`; metadata in-memory with a repository contract that can
  swap to Postgres without service changes.
- Async partial/complete outages degrade gracefully (gateway 502, UI messaging).

See `services/vault-service/README.md` for the full pipeline, storage layout, and
encryption protocol. Further infrastructure follows a later mission.

### Mission-002 (Authentication & Simple RBAC)

Login flow:

1. Open `http://localhost:3000/login` and sign in with a demo account below.
2. On success the JWT is stored (session storage wrapper) and the user is
   redirected to `/dashboard`.
3. The gateway validates the `Authorization: Bearer <token>` on every
   `/api/assets/*` request, returning `401` for missing/invalid tokens and
   forwarding the token header to downstream services unchanged.
4. The vault UI applies role-based controls: upload visibility and the
   disabled `Delete` / `Verify` action buttons.

| Role | Email | Password | Can Upload | Views | Actions |
|------|-------|----------|-----------|-------|---------|
| ADMIN | admin@justicechain.local | `Admin@123` | Yes | All assets | Delete (disabled) |
| LAWYER | lawyer@justicechain.local | `Lawyer@123` | Yes | All assets | — |
| JUDGE | judge@justicechain.local | `Judge@123` | No (hidden) | All assets | Verify (disabled) |
| CITIZEN | citizen@justicechain.local | `Citizen@123` | No | Own assets only | — |

Auth endpoints (proxied through the gateway at `/api/auth/*`): `POST /auth/login`,
`POST /auth/logout`, `GET /auth/me`. JWTs are HS256 with `user_id`, `email`,
`role`, `organization_id` (nullable), `iat`, and `exp` (8-hour TTL). Passwords
are bcrypt-hashed. `JWT_SECRET` comes from the environment for both the identity
service and the gateway.

### Mission-003 (Blockchain Integrity & Audit Vertical Slice)

- **Blockchain Service** (`services/blockchain-service`) hosts an append-only
  **Demo Blockchain Ledger** (`DemoLedgerAdapter`) behind a `BlockchainAdapter`
  contract — no real Hyperledger Fabric. It anchors the SHA-256 hash of each
  uploaded asset as a committed record with a deterministic transaction ID
  (`POST /ledger/records`, `GET /ledger/records/{asset_id}`,
  `POST /ledger/records/{asset_id}/verify`).
- **Vault upload pipeline** now computes the SHA-256 hash over the original
  (unencrypted) bytes **before** AES-256-GCM encryption, stores them, then
  registers the hash on the ledger. The response includes `content_hash`,
  `transaction_id`, and `integrity_status`. If ledger registration fails the
  asset stays stored and encrypted with `status=TRUST_REGISTRATION_FAILED`.
- **Verification flow**: `POST /api/assets/{asset_id}/verify` decrypts the stored
  blob, recomputes SHA-256, and compares it to the ledger record, returning
  `VERIFIED`, `FAILED`, or `NOT_REGISTERED` (audit events recorded for each).
- **Trust UI** (`/dashboard/upload`): every asset row shows an Integrity Status
(Pending Trust / Registered / Verified / Integrity Failed), a `[ Verify Integrity ]`
  action (JUDGE role), a `[ View Audit Trail ]` action, and a trust
  result card displaying the SHA-256 and transaction ID. The ledger is clearly
  labeled "Demo Blockchain Ledger".
- **Audit trails** are append-only (`ASSET_UPLOADED`, `INTEGRITY_REGISTERED`,
  `INTEGRITY_VERIFIED`, `INTEGRITY_FAILED`), newest first, at
  `GET /api/assets/{asset_id}/audit`. The gateway forwards the verified actor id
  (`X-Actor-User-Id`) so each event records who performed the action.
- All Mission-003 gateway routes require a valid bearer token (`401` otherwise).

### Mission-004 (AI Intelligence & RAG Vertical Slice)

- **AI Service** (`services/ai-service`) exposes `/api/ai/*` for retrieval-augmented
  generation against vault documents: `index` (extract → chunk → embed → store),
  `query` (grounded answer with citations), `summarize`, and `status`.
- **Local & private by default**: embedding and chat run against **Ollama**
  (`apps/gateway`/`services/ai-service`), not a cloud API. Embeddings use
  `nomic-embed-text` (768-d), the LLM uses `qwen2.5:3b`; providers resolve from
  `AI_EMBEDDING_PROVIDER=ollama`, `AI_LLM_PROVIDER=ollama`,
  `AI_EMBEDDING_MODEL`, `AI_LLM_MODEL`, and `OLLAMA_BASE_URL`.
- **Vector store**: chunk vectors live in **Qdrant** (`qdrant:6333`,
  collection `legal_documents`, COSINE). Retrieval is filtered to the caller's
  asset before ranking, so an answer can only cite evidence from that document.
  A dev collection created with a different dimension (e.g. 1536) is recreated
  at the configured size (768) rather than mixing incompatible vectors.
- **Grounded answers**: the query/summarize prompt contains only retrieved chunk
  text; no matching evidence → the request is refused instead of hallucinated.
  Responses include citations (`page_or_section` + chunk text) and a
  `SUPPORTED`/qualitative confidence tier.
- **Ownership enforced end-to-end**: the AI service forwards the caller's JWT to
  the vault to fetch decrypted content, and both the vault and the AI service
  gate access by the token's role/ownership (a citizen can only index their own
  asset; staff/admin can index any).
- **Gateway proxy**: `apps/gateway` forwards `/api/ai/*` to the AI service with
  the caller's verified bearer token and an `AI_TIMEOUT_SECONDS` timeout
  (default 180s; LLM inference needs more than the 2s generic proxy timeout).

```bash
# Start the AI slice with its infrastructure
docker compose up -d qdrant ai-service gateway vault-service identity-service minio

# Login and upload a document (see Mission-001), then:
TOKEN="$(curl -s -X POST http://localhost:8000/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@justicechain.local","password":"Admin@123"}' \
  | python -c 'import sys,json; print(json.load(sys.stdin)["access_token"])')"
curl -X POST http://localhost:8000/api/ai/index \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"asset_id":"<ASSET_ID>"}'
curl -X POST http://localhost:8000/api/ai/query \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"asset_id":"<ASSET_ID>","question":"What is the monthly rent?"}'
```

### Mission-005 (Durable PostgreSQL Persistence)

Identity, Vault, and their repos now persist to shared PostgreSQL (no more
in-memory-only state that resets on container restart).

- **Postgres-backed repositories**: `PostgresUserRepository` (identity),
  `PostgresAssetRepository` (assets + version history),
  `PostgresAuditRepository` (append-only), and
  `PostgresIntegrityRepository` (durable ledger mirror) — all accessed through
  the shared async `Database` bridge in `shared/database`.
- **Durable integrity despite an in-memory ledger**: the demo ledger service is
  untouched; a `PersistentIntegrityAdapter` writes-through each registration to
  `vault.integrity_records`, so integrity state survives restarts of the ledger.
- **No silent fallback**: services run with `PERSISTENCE_BACKEND=postgres` in
  Docker and fail fast at startup if `DATABASE_URL` is missing or unreachable.
  Unit tests keep the explicit `memory` default.
- **Schema management**: `infrastructure/postgres` holds the Alembic migration
  (`0001_initial`); the `migrations` compose service applies it automatically.
  New Postgres integration tests (gated on `POSTGRES_TEST_URL`) run in CI and
  locally against `docker compose up -d postgres`.

```bash
# Start Postgres + apply schema, then run the live repository tests
docker compose up -d postgres migrations
POSTGRES_TEST_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/justicechain \
  pytest services/identity-service/tests/test_postgres_repository.py \
         services/vault-service/tests/test_postgres_repositories.py

# Full stack: identity/vault start with durable state; restart-proof integrity
docker compose up -d --build
```

### Mission-006 (Server-Side Authorization Hardening)

The gateway still guards the perimeter, but every service now re-verifies the
JWT itself and enforces identity, role, and ownership server-side - the
frontend is not a security boundary.

- **Authenticated upload with actor binding**: Vault `POST /assets/upload`
  requires a valid bearer token. A CITIZEN can only upload for themselves (any
  client-supplied `owner_id` is ignored); staff roles (ADMIN/LAWYER/JUDGE) may
  record an explicit owner. The acting user is always taken from the verified
  JWT, never from a header or form field, and is recorded in the audit event.
- **Strict JWT validation everywhere**: the gateway (`require_bearer`), the
  vault (`bearer_claims`), and the AI service (`decode_token`) all require the
  `user_id`, `role`, and `exp` claims and reject tokens carrying roles outside
  the known set (`ADMIN`, `LAWYER`, `JUDGE`, `CITIZEN`). A missing or unknown
  role is no longer silently downgraded to CITIZEN.
- **AI status records are ownership-gated**: `GET /api/ai/status` and
  `GET /api/ai/status/{asset_id}` now resolve the asset owner from the vault
  before responding. Staff roles see all records; a CITIZEN only sees records
  for assets they own (403 otherwise), closing the cross-tenant status leak.
- **Authorization precedes idempotency**: `index_document` performs the
  ownership check before its in-flight-indexing short-circuit, so a caller
  cannot probe a foreign asset's index state.
- **Gateway AI proxy hygiene**: spoofable identity headers (e.g.
  `X-Actor-User-Id`, `X-User-Id`) are stripped before forwarding to the AI
  service, which trusts only the verified bearer token.
- **Sanitized error responses**: gateway JSON 502s and AI dependency errors no
  longer echo `str(exc)` (internal hostnames/exceptions). Fake error strings
  are not exposed.
- **Restricted CORS**: the gateway allows only `GET`/`POST`/`OPTIONS` and the
  `Authorization`/`Content-Type`/`Accept` headers (no wildcard methods/headers)
  for the single web origin.

> **NOTE: Rate limiting is NOT implemented.** Protecting auth and upload
> endpoints against brute-force or DoS is out of Mission-006 scope and should
> be a follow-up mission (gateway middleware or a API gateway layer).

### Local Development (Python Services)

```bash
# Install dependencies
pip install -e ".[dev]"

# Run a specific service
cd services/identity-service
python -m app.main

# Run tests
pytest

# Lint
ruff check .

# Type check
mypy .
```

### Frontend Development

```bash
cd apps/web
npm install
npm run dev
```

## Services & Ports

| Service | Port | Description |
|---------|------|-------------|
| Gateway | 8000 | API Gateway |
| Identity | 8001 | Authentication & Authorization |
| Vault | 8002 | Document Storage |
| Blockchain | 8003 | Hyperledger Fabric Integration |
| Trust | 8004 | Trust & Verification |
| Workflow | 8005 | Legal Workflow Management |
| AI | 8006 | AI-Powered Legal Assistance |
| Search | 8007 | Full-text & Vector Search |
| Audit | 8008 | Audit Logging |
| Policy | 8009 | Policy & Access Control |
| Integration | 8010 | External System Integration |
| Notification | 8011 | Notifications & Alerts |
| Analytics | 8012 | Analytics & Reporting |

## Health Checks

Services expose `GET /health`, `GET /version`, and `GET /info` endpoints:

```json
{
  "status": "UP",
  "service": "identity-service",
  "timestamp": "2026-08-08T02:51:00+00:00"
}
```

The gateway additionally exposes `GET /platform/status` returning
`{"gateway": "UP", "services": [{"service": "...", "status": "UP|OFFLINE", "details": {...}}]}`.

## Configuration

Environment variables are managed through `.env` files:

- `.env.example` - Template with all variables
- `.env` - Local development overrides
- `.env.prod` - Production configuration

See [Configuration Guide](docs/engineering/configuration.md) for details.

## Testing

```bash
# Run all tests
pytest

# Run specific service tests
cd services/identity-service && pytest

# Run with coverage
pytest --cov=shared --cov=services

# Run integration tests
pytest tests/integration/

# Run gateway tests (proxy + status)
pytest apps/gateway/tests

# Run vault tests (upload pipeline, encryption, repository)
cd services/vault-service && pytest

# Run frontend status/upload tests (Node)
cd apps/web && npm test
```

## Code Quality

```bash
# Lint
ruff check .

# Format
ruff format .

# Type check
mypy .

# Pre-commit hooks
pre-commit install
pre-commit run --all-files
```

## Deployment

### Docker Compose (Development/Staging)

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

### Kubernetes (Production)

```bash
kubectl apply -f infrastructure/kubernetes/
```

See [Deployment Guide](docs/deployment/production.md) for details.

## Documentation

- [Architecture Overview](docs/architecture/overview.md)
- [API Documentation](docs/api/)
- [ADR Index](docs/adr/)
- [Security Guidelines](docs/security/)
- [Testing Strategy](docs/testing/)
- [SIH Submission](docs/sih/)

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make changes with tests
4. Run lint, typecheck, and tests
5. Submit a pull request

See [Contributing Guide](docs/engineering/contributing.md) for details.

## License

MIT License - see [LICENSE](LICENSE) for details.

## Acknowledgments

Built for the SIH (Smart India Hackathon) - Blockchain & Cybersecurity category.