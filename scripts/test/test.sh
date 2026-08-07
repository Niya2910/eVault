#!/usr/bin/env bash
set -euo pipefail

# JusticeChain OS test - runs the test suite.

echo "==> Running unit tests"
pytest -v --tb=short

echo "==> Test complete"