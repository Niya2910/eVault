#!/usr/bin/env bash
set -euo pipefail

# JusticeChain OS release - runs quality gates before release.

VERSION="${1:-0.1.0}"

echo "==> Running tests"
pytest -v --tb=short

echo "==> Running lint"
ruff check .

echo "==> Running type check"
mypy .

echo "==> Preparing release v${VERSION}"
# TODO: Tagging, changelog, and image push defined in a later packet.