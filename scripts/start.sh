#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
if ! docker info >/dev/null 2>&1 && [[ "$(uname -s)" == Darwin ]]; then
  open -a Docker
  for i in {1..60}; do docker info >/dev/null 2>&1 && break; sleep 2; done
fi
if ! docker image inspect research-kernel:7e308c3 research-orchestrator:7e308c3 >/dev/null 2>&1; then
  bash scripts/fetch-upstream.sh
  src="$CACHE/upstream/eigenius"
  (cd "$src" && CARGO_FEATURES='' docker compose build --build-arg CARGO_PROFILE=ci)
  docker tag eigenius-kernel:local research-kernel:7e308c3
  docker tag eigenius-orchestrator:local research-orchestrator:7e308c3
fi
shasum -a 256 -c examples/SHA256SUMS
docker compose up -d
for i in {1..90}; do
  if curl -fsS "$EIGENIUS_URL/health" >/dev/null 2>&1 && docker compose exec -T kernel eigenius --endpoint http://localhost:50051 inspect urn:eigenius:core:Class >/dev/null 2>&1; then
    docker compose cp domains/alloy/alloy.esl kernel:/tmp/discovery-alloy.esl
    docker compose exec -T kernel eigenius --endpoint http://localhost:50051 load /tmp/discovery-alloy.esl
    exit 0
  fi
  sleep 1
done
docker compose logs --tail=15; exit 1
