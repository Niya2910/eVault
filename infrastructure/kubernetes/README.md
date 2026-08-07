# Kubernetes Manifests

Placeholder for production Kubernetes manifests.

Expected future contents:

- `namespace.yaml` - justicechain namespace
- `deployments/` - Deployment manifests per service
- `services/` - ClusterIP/Services per service
- `ingress/` - Ingress rules for gateway and apps
- `configmaps/` - Shared configuration
- `secrets/` - Secret references (external secret store)
- `persistent-volume-claims/` - Postgres, Redis, MinIO, Qdrant storage

# TODO: Author Kubernetes manifests in a later packet.