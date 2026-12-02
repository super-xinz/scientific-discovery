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
if [[ ! -x "$LEAN" ]]; then
  if command -v lean >/dev/null && lean --version | grep -q 'version 4.36.0'; then
    mkdir -p "$CACHE/lean/bin"; ln -sf "$(command -v lean)" "$CACHE/lean/bin/lean"
  elif [[ "$(uname -sm)" == "Darwin arm64" ]]; then
    file=lean-4.36.0-darwin_aarch64.tar.zst
    base='https://mirror.sjtu.edu.cn/elan/leanprover/lean4/releases/download/v4.36.0'
    curl -fL --retry 2 "$base/$file" -o "$CACHE/$file" || curl -fL "https://github.com/leanprover/lean4/releases/download/v4.36.0/$file" -o "$CACHE/$file"
    (cd "$CACHE" && echo "49acada8749ad1343eff1224a3d2510ac61ed53363d37b5e738e8c587e7deabd  $file" | shasum -a 256 -c -)
    mkdir -p "$CACHE/lean"; tar xf "$CACHE/$file" --strip-components 1 -C "$CACHE/lean"
  else
    echo "Set LEAN to a Lean 4.36.0 executable for your operating system." >&2; exit 1
  fi
fi
"$LEAN" --version
"$PY" -c 'from discopt.calphad import databases; print(databases.fetch("alni_dupin"))'
