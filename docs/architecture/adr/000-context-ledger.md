# ADR 000 - JusticeChain OS Context Ledger

- **Status**: Accepted
- **Date**: 2026-08-08
- **Owner**: JusticeChain OS Lead Full Stack Engineer

## Context

JusticeChain OS is a blockchain-based eVault for legal records. This ledger is the
single source of architectural truth, recording the baseline components, their
connectivity state, and the evolution of inter-service communication across
missions.

This ledger is updated at the end of every mission. It is **not** a substitute for
domain code—it records context and connectivity.

## Baseline Components (Repository Foundation)

The repository foundation (pre-Mission-000) established the following components:

| Component | Path | Purpose | Connectivity |
|-----------|------|---------|--------------|
| `shared/config` | `shared/config` | Base/Dev/Prod config loaders | None (library) |
| `shared/logging` | `shared/logging` | Structured JSON logger | None (library) |
| 12 services | `services/*` | Per-domain microservices (health stub) | None |
| `contracts/identity` | `contracts/identity` | Canonical identity contracts | None (library) |
| `infrastructure/` | `infrastructure/` | Postgres, Redis, MinIO, Qdrant, Nginx, monitoring | Docker network (declared) |
| Docker Compose | `docker-compose.yml` | Orchestration | Docker network |

## Mission-000 Baseline (Connectivity & Dashboard)

### In-Scope Components

| Component | Lifecycle | Role |
|-----------|-----------|------|
| Gateway | NEW implementation | Aggregates downstream `/info`; surface `/health` |
| Identify Service | Baseline → extended | `/health`, `/version`, `/info` |
| Vault Service | Baseline → extended | `/health`, `/version`, `/info` |
| Web (Next.js) | Frontend scaffolding | Landing page + Platform Dashboard |

Strictly out of scope for Mission-000: auth, JWT, RBAC, DB models, blockchain, AI,
file upload, legal assets, and all other services.

### Inter-Service Connectivity Routes

All inter-service traffic uses Docker service DNS aliases (never `localhost`), and
URLs are configurable via environment variables.

| From | To | URL (default) | Env Var |
|------|----|----------------|---------|
| Gateway | Identity | `http://identity-service:8000` | `IDENTITY_SERVICE_URL` |
| Gateway | Vault | `http://vault-service:8000` | `VAULT_SERVICE_URL` |
| Web | Gateway | `http://gateway:8000` | `GATEWAY_URL` |
| Gateway | Public UI | `http://localhost:8000` (host) | - |

### Endpoints

| Service | Endpoint | Returns |
|---------|----------|---------|
| Identity | `GET /health` | `{status,service,timestamp}` |
| Identity | `GET /version` | `{service,version}` |
| Identity | `GET /info` | `{service,version,description,status}` |
| Vault | `GET /health` | `{status,service,timestamp}` |
| Vault | `GET /version` | `{service,version}` |
| Vault | `GET /info` | `{service,version,description,status}` |
| Gateway | `GET /health` | `{status,service,timestamp}` |
| Gateway | `GET /platform/status` | aggregated `{gateway, services: [...]}` |
| Web | `GET /` | Landing page |
| Web | `GET /dashboard` | Platform status dashboard |

### Resilience Contract

- Gateway MUST tolerate one or both downstream services being OFFLINE.
- Web dashboard MUST render even when Gateway is unreachable (renders DEGRADED).
- Every downstream fetch has a timeout; failures produce `OFFLINE,DEGRADED` JSON,
  are not exception.

## Decision Log

- **0001** - Services communicate over Docker DNS aliases only; configure via env vars.
- **0002** - Gateway entry exposes `/platform/status` as a lightweight JSON aggregate
  for UI dashboards.
- **0003** - Frontend renders even when the backend is OFFLINE (graceful degradation).
- **0004** - AES-256-GCM with random 12-byte nonce; stored blob `nonce + ciphertext`;
  key from `ENCRYPTION_KEY` env var (with dev fallback).
- **0005** - Encrypted blobs stored in MinIO bucket `justicechain-assets` at key
  `{asset_id}/{id}`; no plaintext at rest.
- **0006** - Metadata lives in `InMemoryAssetRepository`, abstracted so a future
  PostgreSQL swap requires no service code changes.
- **0007** - Gateway proxies asset traffic without encryption/storage access;
  only the Vault Service owns encryption and storage.
- **0008** - Identity guards login with bcrypt-hashed in-memory seeded users and
  issues HS256 JWTs (8h TTL) with claims `user_id, email, role,
  organization_id (nullable), exp, iat`; `JWT_SECRET` env var with dev fallback.
- **0009** - Gateway validates JWT signatures (shared `JWT_SECRET`) on all
  `/api/assets/*` routes and returns `401` on missing/invalid/expired tokens,
  forwarding the bearer header unchanged to the Vault Service.
- **0010** - RBAC is a UI-layer concern: `canUpload` (ADMIN, LAWYER),
  `canViewAll` (ADMIN, LAWYER, JUDGE), `canDelete` (ADMIN, disabled button),
  `canVerify` (JUDGE, disabled button); CITIZEN sees only assets owned by them.

## Latest State (post Mission-002)

### Mission-001 (historical, superseded)

- Vault: `POST /assets/upload`, `GET /assets`, `GET /assets/{asset_id}` (33 tests).
- Gateway: `POST /api/assets/upload`, `GET /api/assets` proxy-only (now JWT-guarded).
- `LegalAsset` metadata domain; MinIO `justicechain-assets` encrypted blobs;
  in-memory repository contract; `END_TO_END_OK` gate passed over HTTP.

Verified end-to-end over real HTTP (identity + gateway + fake vault):
`AUTH_E2E_OK` — unauthenticated `/api/assets` -> 401; gateway `/api/auth/login`
returns a JWT; `/api/auth/me` resolves the token to a role; authorized
`/api/assets` proxies through; invalid tokens and bad credentials -> 401.

| Component | Path | Test/Status |
|-----------|------|-------------|
| Identity auth routes | `services/identity-service/app/auth/` | 12 auth tests pass |
| Identity suite | `services/identity-service/tests` | 85 passed; ruff + mypy clean |
| Gateway JWT guard | `apps/gateway/auth.py`, `assets.py`, `auth_proxy.py` | 20 tests; ruff + mypy clean |
| Web auth + RBAC helpers | `apps/web/lib/auth.mjs` | Node tests pass |
| Web login page | `apps/web/app/login/` | static build ok |
| Dashboards RBAC | `/dashboard`, `/dashboard/upload` | role-gated upload/actions |
| Docker Compose | `docker-compose.yml` | identity + gateway share `JWT_SECRET` |

### Mission-002 Auth Endpoints & Policies

| Service | Endpoint | Behavior |
|---------|----------|----------|
| Identity | `POST /auth/login` | bcrypt check; issues JWT, sets httpOnly cookie |
| Identity | `POST /auth/logout` | clears session cookie |
| Identity | `GET /auth/me` | returns auth profile from bearer token |
| Gateway | `POST /api/auth/login` | proxies to identity |
| Gateway | `POST /api/auth/logout` | proxies to identity |
| Gateway | `GET /api/auth/me` | proxies to identity |
| Gateway | `/api/assets/*` | requires valid bearer token (401 otherwise) |

Seeded demo personas: `admin`, `judge`, `lawyer`, `citizen`
(`@justicechain.local`, passwords `Admin@123` / `Judge@123` / `Lawyer@123` /
`Citizen@123`) with roles `ADMIN` / `JUDGE` / `LAWYER` / `CITIZEN`.

---
[End of Mission-002 ledger]