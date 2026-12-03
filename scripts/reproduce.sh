#!/usr/bin/env bash
# Allocate separate ports and a new volume for each independent research run.
source "$(dirname "$0")/common.sh"
bash scripts/setup.sh
export COMPOSE_PROJECT_NAME="scientific-discovery-$( "$PY" -c 'import uuid; print(uuid.uuid4().hex[:16])')"
read -r SCI_KERNEL_PORT SCI_NOTEBOOK_PORT < <("$PY" - <<'PY'
import socket
with socket.socket() as kernel, socket.socket() as notebook:
    kernel.bind(("127.0.0.1", 0))
    notebook.bind(("127.0.0.1", 0))
    print(kernel.getsockname()[1], notebook.getsockname()[1])
PY
)
export SCI_KERNEL_PORT SCI_NOTEBOOK_PORT
export EIGENIUS_URL="http://127.0.0.1:$SCI_NOTEBOOK_PORT"
echo "Docker Compose project $COMPOSE_PROJECT_NAME · Notebook $EIGENIUS_URL/notebooks/"
bash scripts/run_demo.sh "$@"
