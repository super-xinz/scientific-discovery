#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
bash scripts/setup.sh
bash scripts/start.sh
study_id="${SCI_STUDY_ID:-r$("$PY" -c 'import uuid; print(uuid.uuid4().hex)')}"
[[ "$study_id" =~ ^r[0-9a-f]{32}$ ]] || exit 2
run="runs/$study_id"
args=(--domain alloy --run-dir "$run")
if [[ $# -gt 0 ]]; then args+=("--question=$*"); fi
"$PY" -m engine.research_loop "${args[@]}"
"$PY" -m engine.verify_run "$run" --bind
"$PY" -m domains.alloy.present "$run"
node scripts/publish.mjs "$CACHE/upstream/eigenius" "$run/notebook.json" >"$run/notebook-layer.json"
echo "$ROOT/$run/report.md"
