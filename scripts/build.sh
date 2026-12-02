#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
src=$(bash scripts/prepare-platform.sh | tail -1)
build_id=discovery-prolog
for arg in "$@"; do
  if [[ "$arg" == --no-cache ]]; then build_id="discovery-prolog-$(date +%s)-$$"; fi
done
docker build "$@" --build-arg SCI_BUILD_ID="$build_id" --build-arg CARGO_PROFILE=ci -f "$src/deploy/Dockerfile.kernel" -t discovery-kernel:prolog "$src"
docker build "$@" -f "$src/deploy/Dockerfile.orchestration" -t discovery-orchestrator:prolog "$src"
