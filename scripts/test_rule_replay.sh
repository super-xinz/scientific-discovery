#!/usr/bin/env bash
# Restore a disposable snapshot and change just the identity of the deployed rule source.
source "$(dirname "$0")/common.sh"
tmp=$(mktemp -d)
export COMPOSE_PROJECT_NAME="f-scientist-rule-replay-$$"
export SCI_KERNEL_PORT="${SCI_RULE_KERNEL_PORT:-51261}" SCI_NOTEBOOK_PORT="${SCI_RULE_NOTEBOOK_PORT:-18291}"
export EIGENIUS_URL="http://127.0.0.1:$SCI_NOTEBOOK_PORT"
export COMPOSE_FILE="${COMPOSE_FILE:-$ROOT/compose.yaml}"
cleanup() { docker compose down -v >/dev/null; rm -rf "$tmp"; }
trap cleanup EXIT
bash scripts/restore.sh >&2
docker compose exec -T kernel cat /opt/proof/core.pl >"$tmp/revision.pl"
echo '% replay test revision' >>"$tmp/revision.pl"
cat >"$tmp/override.yaml" <<YAML
services:
  kernel:
    volumes:
      - "$tmp/revision.pl:/opt/proof/core.pl:ro"
YAML
export COMPOSE_FILE="$COMPOSE_FILE:$tmp/override.yaml"
bash scripts/start.sh >&2
if "$PY" -m engine.verify_run examples/ni-al-1200k >"$tmp/result"; then
  echo 'previous receipt accepted under revised rules' >&2
  exit 1
fi
cat "$tmp/result"
"$PY" -c 'import json, sys; r=json.load(open(sys.argv[1])); assert r=={"accepted":False,"errors":["checker or proof changed"]}, r' "$tmp/result"
