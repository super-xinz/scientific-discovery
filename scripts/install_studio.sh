#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
destination="$HOME/Desktop/F-Scientist.app"
if [[ -e "$destination" ]]; then
  echo "桌面已有 F-Scientist.app，请先确认其来源。" >&2
  exit 1
fi
python3 - "$ROOT/scripts/studio.sh" "$destination" <<'PY'
import json
import shlex
import subprocess
import sys

command = "/bin/bash " + shlex.quote(sys.argv[1])
source = "do shell script " + json.dumps(command, ensure_ascii=False)
subprocess.run(["osacompile", "-o", sys.argv[2], "-e", source], check=True)
PY
