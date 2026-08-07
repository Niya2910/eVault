#!/usr/bin/env bash
set -euo pipefail

# JusticeChain OS bootstrap - installs root tooling and prepares environment.

echo "==> Copying environment template (if absent)"
if [ ! -f .env ]; then
  cp .env.example .env
  echo "    Created .env from .env.example"
fi

echo "==> Installing Python dev tooling"
pip install --upgrade pip
pip install -e ".[dev]"

echo "==> Installing pre-commit hooks"
pre-commit install

echo "==> Bootstrap complete"