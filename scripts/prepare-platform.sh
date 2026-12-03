#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
bash scripts/fetch-upstream.sh
src="$CACHE/upstream/eigenius"
tmp=$(mktemp -d "$CACHE/platform.XXXXXX")
trap 'rm -rf "$tmp"' EXIT
# Archive the pinned Git tree. Untracked binaries, dependency caches and local
# source edits can never enter either Docker build context.
git -C "$src" archive 7e308c322bfd34d0a9129bbc2750c08c71f9d2f0 \
  Cargo.toml Cargo.lock cli crates deploy kernel ontologies storage proto patches julia \
  orchestration clients notebooks | tar xf - -C "$tmp"
(cd "$tmp" && GIT_CEILING_DIRECTORIES="$CACHE" git apply "$ROOT/platform/eigenius.patch"
 GIT_CEILING_DIRECTORIES="$CACHE" git apply "$ROOT/platform/notebooks-zh.patch"
 GIT_CEILING_DIRECTORIES="$CACHE" git apply "$ROOT/platform/topology-view.patch"
 GIT_CEILING_DIRECTORIES="$CACHE" git apply "$ROOT/platform/shadcn.patch")
cp -R platform/shadcn "$tmp/notebooks/src/shadcn"
rm -rf "$tmp"/crates/eigenius-lean{,-worker,-runtime} "$tmp/ontologies/lean"
rm -f "$tmp"/notebooks/examples/lean-verification*
mkdir -p "$tmp/ontologies/prolog"
cp platform/kernel/institution.json "$tmp/ontologies/prolog/"
cp platform/kernel/prolog.rs "$tmp/cli/src/"
cp platform/kernel/Cargo.lock "$tmp/Cargo.lock"
mkdir -p "$tmp/proof-runtime"
cp platform/prolog/{core.pl,driver.pl,adapter.py,definitions.json} "$tmp/proof-runtime/"
# Build from this immutable source directory; concurrent prepares can coexist.
dest="$CACHE/platform-$(git hash-object platform/eigenius.patch)-$(date +%s)-$$"
mv "$tmp" "$dest"
echo "$dest"
