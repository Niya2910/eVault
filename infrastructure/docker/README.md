# Docker Infrastructure

Container configuration assets for JusticeChain OS.

## Contents

- `docker-compose.yml` (root) - Full development stack (PostgreSQL, Redis, MinIO, Qdrant, Gateway, all 12 services)
- `docker-compose.prod.yml` - Production overlay (profiles, resource limits, restart policies)

## Usage

```bash
# Development - full stack
docker compose up -d

# Production
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

## Image Build Context

Every service image is built from the repository root (`context: .`) using its
individual `Dockerfile` so that the `shared/` package is available on the module path.

# TODO: Pin image tags and add image push/pull via registry in a later packet.