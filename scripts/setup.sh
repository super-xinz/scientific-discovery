#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
bash scripts/fetch-upstream.sh
if [[ ! -x "$PY" ]] || ! "$PY" -c 'from discopt.calphad import databases; import pycalphad, pytest, matplotlib' 2>/dev/null; then
  uvbin="${UV:-$(command -v uv || true)}"
  if [[ -z "$uvbin" && -x "$CACHE/uv" ]]; then uvbin="$CACHE/uv"; fi
  if [[ -z "$uvbin" ]]; then
    python3 -m venv "$CACHE/bootstrap"
    "$CACHE/bootstrap/bin/pip" install uv==0.13.8
    uvbin="$CACHE/bootstrap/bin/uv"
  fi
  proj="$CACHE/upstream/discopt-calphad"
  if [[ -n "${SCI_WHEEL_MIRROR:-}" ]]; then
    mkdir -p "$CACHE/mirror"
    cp "$proj/pyproject.toml" "$CACHE/mirror/"
    "$uvbin" run --no-project --python 3.12 python -c 'from pathlib import Path; import sys; p,m,d=sys.argv[1:]; Path(d).write_text(Path(p).read_text().replace("https://files.pythonhosted.org",m.rstrip("/")))' "$proj/uv.lock" "$SCI_WHEEL_MIRROR" "$CACHE/mirror/uv.lock"
    UV_PROJECT_ENVIRONMENT="$CACHE/venv" "$uvbin" sync --project "$CACHE/mirror" --frozen --no-install-project --python 3.12
    "$uvbin" pip install --python "$PY" --no-deps -e "$proj"
  else
    UV_PROJECT_ENVIRONMENT="$CACHE/venv" "$uvbin" sync --project "$proj" --frozen --python 3.12
  fi
fi
"$PY" -c 'from discopt.calphad import databases; print(databases.fetch("alni_dupin"))'
