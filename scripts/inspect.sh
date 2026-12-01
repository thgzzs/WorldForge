#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
if [[ $# -lt 2 ]]; then echo "Usage: $0 file.blend result.json [--object NAME]" >&2; exit 2; fi
scene=$1
output=$2
shift 2
if [[ -d "$root/.cache/python" ]]; then
  export PYTHONPATH="$root/.cache/python${PYTHONPATH:+:$PYTHONPATH}"
fi
exec "${BLENDER:-blender}" -b --disable-autoexec --python-use-system-env "$scene" --python-exit-code 1 \
  --python "$root/worldforge/inspect_mcp.py" -- --addon "$root/.cache/mcp-for-blender/addon.py" --output "$output" "$@"
