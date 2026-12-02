#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
bash scripts/setup.sh
bash scripts/start.sh
run="runs/r$("$PY" -c 'import uuid; print(uuid.uuid4().hex)')"
seed="$(mktemp)"
trap 'rm -f "$seed"' EXIT
"$PY" domains/alloy/alloy_tool.py 0.22 >"$seed"
args=(--domain alloy --run-dir "$run" --seed-result "$seed")
if [[ $# -gt 0 ]]; then args+=(--question "$*"); fi
"$PY" -m engine.research_loop "${args[@]}"
"$PY" -m engine.verify_run "$run" --bind
"$PY" -m domains.alloy.present "$run"
node scripts/publish.mjs "$CACHE/upstream/eigenius" "$run/notebook.json" >"$run/notebook-layer.json"
echo "$ROOT/$run/report.md"
