#!/usr/bin/env bash
set -euo pipefail

# JusticeChain OS lint - runs Ruff checks and format verification.

echo "==> Running Ruff"
ruff check .
echo "==> Running Ruff format check"
ruff format --check .
echo "==> Lint complete"