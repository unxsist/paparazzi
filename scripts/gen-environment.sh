#!/usr/bin/env bash
# Regenerate the Boulevard environment kit (street tiles, buildings, props, cars)
# into godot/assets/models/ and render previews into blender/previews/.
#
#   scripts/gen-environment.sh                 # everything + previews
#   scripts/gen-environment.sh --only bench    # one asset (add ",kit" for the block preview)
#   PREVIEW=0 scripts/gen-environment.sh       # skip the renders
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export TMPDIR="$ROOT/build/tmp"
mkdir -p "$TMPDIR"
BLENDER="${BLENDER:-$HOME/.local/bin/blender}"
ARGS=(--out "$ROOT/godot/assets/models" --previews-dir "$ROOT/blender/previews")
if [[ "${PREVIEW:-1}" != "0" ]]; then
  ARGS+=(--preview --samples "${SAMPLES:-32}")
fi
cd "$ROOT"
"$BLENDER" --background --python blender/build_environment.py -- "${ARGS[@]}" "$@" 2>&1 \
  | grep -vE '^(Fra:|$)|INFO: (Starting|Extracting|Primitives|Finished)'
