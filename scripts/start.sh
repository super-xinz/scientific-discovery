#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
if ! docker info >/dev/null 2>&1 && [[ "$(uname -s)" == Darwin ]]; then
  open -a Docker
  for i in {1..60}; do docker info >/dev/null 2>&1 && break; sleep 2; done
fi
if ! docker image inspect f-scientist-kernel:prolog f-scientist-orchestrator:prolog >/dev/null 2>&1; then
  bash scripts/build.sh
fi
docker compose up -d
for i in {1..90}; do
  if curl -fsS "$EIGENIUS_URL/health" >/dev/null 2>&1 && docker compose exec -T kernel eigenius --endpoint http://localhost:50051 inspect urn:eigenius:core:Class >/dev/null 2>&1; then
    docker compose cp domains/alloy/alloy.esl kernel:/tmp/f-scientist-alloy.esl
    docker compose exec -T kernel eigenius --endpoint http://localhost:50051 load /tmp/f-scientist-alloy.esl
    exit 0
  fi
  sleep 1
done
docker compose logs --tail=15; exit 1
