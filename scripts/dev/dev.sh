#!/usr/bin/env bash
set -euo pipefail

# JusticeChain OS dev - starts full development stack.

MODE="${1:-up}"

case "$MODE" in
  up)
    echo "==> Starting development stack"
    docker compose up -d
    ;;
  down)
    echo "==> Stopping development stack"
    docker compose down
    ;;
  logs)
    echo "==> Tailing logs"
    docker compose logs -f
    ;;
  *)
    echo "Usage: dev.sh [up|down|logs]"
    exit 1
    ;;
esac