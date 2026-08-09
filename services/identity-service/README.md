# Identity Service

Identity management service for JusticeChain OS.

## Overview

Handles user authentication, authorization, and identity management for the eVault system.

## Features

- User registration and management
- Role-based access control (RBAC)
- JWT token management
- Session management

## Domain Layer (DDD)

Engineered as a pure Domain-Driven Design foundation under `app/domain/`. The domain
layer is strictly isolated:

- **Zero framework/infrastructure leakage**: no FastAPI, Pydantic, SQLAlchemy, Redis,
  JWT, OAuth, or HTTP imports inside `app/domain/`.
- **Unidirectional dependencies**: Value Objects → Entities → Domain Services.
- **Domain entities are internal** to this service; other services communicate only via
  canonical contracts in `contracts/identity/` or domain events.

### Aggregates & Entities

| Aggregates | Properties | Key Behaviour |
|------------|------------|---------------|
| `User` | id, organization, email, full name, phone, status, roles | assign/revoke role, update profile, disable |
| `Organization` | id, name, type, status | rename, activate, deactivate |

| Entities | Purpose |
|----------|---------|
| `Role` | Grantable/revocable permissions bundled for assignment |
| `Permission` | Single granular capability |
| `Session` | Authentication session lifecycle |
| `IdentityProfile` | Public profile view of a user |

### Value Objects

`UserId`, `OrganizationId`, `RoleId`, `PermissionId`, `SessionId`, `Email`,
`PhoneNumber`, `FullName` — all `frozen=True` dataclasses, hashable/comparable,
self-validating via dedicated validators.

### Domain Service

`IdentityDomainService` exposes: `assign_role`, `revoke_role`, `grant_permission`,
`revoke_permission`, `belongs_to_organization`. Each state change returns a domain
event (e.g. `RoleAssigned`, `PermissionGranted`) and enforces invariants through
domain exceptions (`OrganizationMismatchException`, `DuplicateRoleException`, ...).

### Domain Events

`UserCreated`, `UserUpdated`, `UserDisabled`, `OrganizationCreated`,
`OrganizationUpdated`, `RoleAssigned`, `RoleRevoked`, `PermissionGranted`,
`PermissionRevoked`, `SessionCreated`, `SessionExpired`.

### Repositories

Abstract ports (`UserRepository`, `OrganizationRepository`, `RoleRepository`,
`PermissionRepository`, `SessionRepository`) declared as interfaces.
Concrete persistence adapters are out of scope for the domain layer.

## Canonical Contracts

The public language for inter-service communication lives in `contracts/identity/`
and is intentionally **framework-free**:

- `UserReference`
- `OrganizationReference`
- `RoleReference`
- `PermissionReference`
- `SessionReference`

These contracts do not import the domain package.

## Boundaries for the Future AUTH-002 Packet

The following are explicitly **out of scope** for the Identity Engine domain and must
be delivered in `AUTH-002`: authentication, authorization, password handling, login,
JWT issuance/verification, REST APIs, database/persistence, and middleware. The
`IdentityDomainService`, repository ports, and `Session` entity are the seams those
capabilities will be implemented against.

## API Endpoints

- `GET /health` - Health check endpoint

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
mypy .
```

## Docker

```bash
# Build
docker build -t identity-service .

# Run
docker run -p 8000:8000 identity-service
```

## Configuration

Environment variables (see `.env.example`):

- `DATABASE_URL` - PostgreSQL connection string (required when `PERSISTENCE_BACKEND=postgres`)
- `PERSISTENCE_BACKEND` - `memory` (default, dev) or `postgres` (durable users; fails fast if DB unreachable)
- `REDIS_URL` - Redis connection string
- `SECRET_KEY` - JWT secret key
- `ALGORITHM` - JWT algorithm (default: HS256)
- `ACCESS_TOKEN_EXPIRE_MINUTES` - Token expiry (default: 30)