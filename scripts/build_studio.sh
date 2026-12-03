#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
src=$(bash scripts/prepare-platform.sh | tail -1)
[[ "$src" == "$CACHE"/platform-* && -d "$src/notebooks" ]] || exit 1
trap 'rm -rf "$src"' EXIT
cp studio/{Assistant.jsx,assistant.css} "$src/notebooks/src/shadcn/"
cp studio/vite.agent.ts "$src/notebooks/"
(cd "$src/notebooks" && npm ci --no-audit --no-fund && ./node_modules/.bin/vite build --config vite.agent.ts)
mkdir -p .runtime/studio-ui
cp "$src/notebooks/assistant-dist/"{app.js,style.css} .runtime/studio-ui/
