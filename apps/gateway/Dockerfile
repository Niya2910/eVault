FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

COPY pyproject.toml .
COPY ./shared ./shared
COPY ./apps/gateway ./apps/gateway

RUN pip install --no-cache-dir fastapi uvicorn[standard] pydantic-settings httpx python-json-logger PyJWT python-multipart

EXPOSE 8000

CMD ["uvicorn", "apps.gateway.main:app", "--host", "0.0.0.0", "--port", "8000"]