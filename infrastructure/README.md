# Infrastructure

Infrastructure assets for JusticeChain OS.

## Contents

| Directory | Purpose |
|-----------|---------|
| `docker/` | Docker build & compose documentation |
| `hyperledger/` | Hyperledger Fabric (placeholder - not configured) |
| `kubernetes/` | Kubernetes manifests (placeholder) |
| `monitoring/` | Prometheus & Grafana configuration |
| `postgres/` | PostgreSQL init scripts |
| `redis/` | Redis configuration |
| `qdrant/` | Qdrant configuration |
| `minio/` | MinIO configuration |
| `nginx/` | Reverse proxy configuration |

## Quick Reference

```bash
# Full dev stack
docker compose up -d

# Monitoring
docker compose -f docker-compose.yml -f infrastructure/monitoring/docker-compose.monitoring.yml up -d
```

# TODO: Add monitoring/exporter compose file and full Kubernetes manifests in a later packet.