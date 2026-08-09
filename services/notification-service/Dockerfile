FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY services/notification-service/pyproject.toml .
COPY services/notification-service/app ./app
COPY shared ./shared

RUN pip install --no-cache-dir -e .

EXPOSE 8000

CMD ["python", "-m", "app.main"]