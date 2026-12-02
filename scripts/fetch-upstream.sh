#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
mkdir -p "$CACHE/upstream"
fetch_source() {
  local slug="$1" commit="$2" expected_tree="$3" dest="$CACHE/upstream/${1##*/}"
  if [[ -d "$dest/.git" && "$(git -C "$dest" rev-parse HEAD)" = "$commit" && "$(git -C "$dest" rev-parse 'HEAD^{tree}')" = "$expected_tree" ]]; then return; fi
  if [[ -e "$dest" ]]; then echo "Unrecognized source directory: $dest" >&2; exit 1; fi
  local tmp
  tmp="$(mktemp -d "$CACHE/upstream/source.XXXXXX")"
  git -C "$tmp" init -q
  git -C "$tmp" fetch -q --depth 1 "https://github.com/$slug.git" "$commit"
  [[ "$(git -C "$tmp" rev-parse 'FETCH_HEAD^{tree}')" = "$expected_tree" ]]
  git -C "$tmp" -c advice.detachedHead=false checkout -q --detach FETCH_HEAD
  echo "$commit" > "$tmp/.source-commit"
  mv "$tmp" "$dest"
}
fetch_source eigenius/eigenius 7e308c322bfd34d0a9129bbc2750c08c71f9d2f0 e13d7f081c21a61761f6c5ebf220dea3bd577a48
fetch_source jkitchin/discopt-calphad 676b808d4fa5fa6206503d22198b13d6baed9270 36bf23dc09e91eea3c560e2c01515065c1e1eb7e
