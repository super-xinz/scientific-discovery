#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
# Restore only to an unused Compose project. Never overwrite a live DB.
export COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-discovery-prolog-replay}"
export SCI_KERNEL_PORT="${SCI_KERNEL_PORT:-51160}" SCI_NOTEBOOK_PORT="${SCI_NOTEBOOK_PORT:-18190}"
export EIGENIUS_URL="http://127.0.0.1:$SCI_NOTEBOOK_PORT"
volume="${COMPOSE_PROJECT_NAME}_research_db"
docker volume create --label "com.docker.compose.project=$COMPOSE_PROJECT_NAME" --label com.docker.compose.volume=research_db "$volume" >/dev/null
docker run --rm -i -v "$volume:/db" --entrypoint sh discovery-kernel:prolog -ec 'test -z "$(ls -A /db)"; tar xzf - -C /db' <examples/evidence-db.tar.gz
bash scripts/start.sh
"$PY" -m engine.verify_run examples/ni-al-1200k
