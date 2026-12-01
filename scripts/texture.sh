#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
export TROMPE_CHROME="${TROMPE_CHROME:-$root/.cache/chromium/chromium}"
export TMPDIR="${TMPDIR:-$root/.cache/tmp}"
mkdir -p "$TMPDIR"
exec node "$root/.cache/trompe/scripts/worldforge.mjs" "$@"
