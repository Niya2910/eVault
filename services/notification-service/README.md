# Notification Service

Identity management service for JusticeChain OS.

## Overview

Handles user authentication, authorization, and identity management for the eVault system.

## Features

- User registration and management
- Role-based access control (RBAC)
- JWT token management
- Session management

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
docker build -t notification-service .

# Run
docker run -p 8000:8000 notification-service
```

## Configuration

Environment variables (see `.env.example`):

- `DATABASE_URL` - PostgreSQL connection string
- `REDIS_URL` - Redis connection string
- `SECRET_KEY` - JWT secret key
- `ALGORITHM` - JWT algorithm (default: HS256)
- `ACCESS_TOKEN_EXPIRE_MINUTES` - Token expiry (default: 30)