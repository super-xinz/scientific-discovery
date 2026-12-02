#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CACHE="${SCI_RUNTIME:-$ROOT/.runtime}"
PY="$CACHE/venv/bin/python"
export LEAN="${LEAN:-$CACHE/lean/bin/lean}"
export EIGENIUS_URL="${EIGENIUS_URL:-http://127.0.0.1:${SCI_NOTEBOOK_PORT:-18089}}"
cd "$ROOT"
