#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
export PATH="/opt/homebrew/bin:/usr/local/bin:/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS:/Applications/Codex.app/Contents/Resources:$PATH"
url=http://127.0.0.1:18188
ready() {
  curl -fsS --max-time 3 "$url/api" 2>/dev/null | grep -q '"projects"'
}
if [[ "${1:-}" == --serve ]]; then
  exec "$PY" "$ROOT/studio/server.py"
fi
bundle="$ROOT/.runtime/studio-ui/app.js"
if [[ ! -s "$bundle" || ! -s "$ROOT/.runtime/studio-ui/style.css" ]] ||
   [[ -n "$(find studio platform/shadcn platform/shadcn.patch -type f -newer "$bundle" -print -quit)" ]]; then
  bash scripts/build_studio.sh
fi
if ! ready; then
  if [[ ! -x "$PY" ]]; then bash scripts/setup.sh; fi
  mkdir -p "$ROOT/.runtime/studio"
  log="$ROOT/.runtime/studio/server.log"
  nohup /bin/bash "$ROOT/scripts/studio.sh" --serve </dev/null >>"$log" 2>&1 &
  for i in {1..30}; do ready && break; sleep 1; done
  if ! ready; then echo "工作台未启动，请查看 $log" >&2; exit 1; fi
fi
if ! curl -fsS --max-time 2 "$EIGENIUS_URL/health" >/dev/null 2>&1 && ! pgrep -f '^bash scripts/start.sh$' >/dev/null; then
  nohup bash scripts/start.sh </dev/null >>"$ROOT/.runtime/studio/notebook.log" 2>&1 &
fi
if [[ "${1:-}" == --desktop ]]; then exit 0; fi
if [[ "$OSTYPE" == darwin* ]]; then
  open -a 'Google Chrome' "$url/"
else
  echo "$url/"
fi
