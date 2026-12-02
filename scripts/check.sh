#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
"$PY" -m pytest -q tests
"$PY" -m engine.verify_run examples/ni-al-1200k
