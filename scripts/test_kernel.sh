#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
src=$(bash scripts/prepare-platform.sh | tail -1)
recipe=$(mktemp)
trap 'rm -f "$recipe"' EXIT
# Same compiler, same contracts and sources as the service build.
sed '/^# --- Runtime stage/,$d' "$src/deploy/Dockerfile.kernel" >"$recipe"
cat >>"$recipe" <<'DOCKER'
RUN --mount=type=cache,target=/usr/local/cargo/registry \
    --mount=type=cache,id=${SCI_BUILD_ID},target=/build/target \
    cargo test --locked --profile ci -p eigenius-kernel \
      --test certificate_admission --test witness_hash_agreement \
      --test the_institution_result_contract --test axiom_statements_mention_axioms
DOCKER
docker build --progress=plain --build-arg CARGO_PROFILE=ci \
  --build-arg SCI_BUILD_ID="${SCI_BUILD_ID:-f-scientist-prolog}" -f "$recipe" "$src"
