FROM python:3.12-slim

WORKDIR /migrations

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN pip install --no-cache-dir "sqlalchemy>=2.0" "asyncpg>=0.29" "alembic>=1.12"

COPY infrastructure/postgres/ ./infrastructure/postgres/

WORKDIR /migrations/infrastructure/postgres

CMD ["alembic", "upgrade", "head"]