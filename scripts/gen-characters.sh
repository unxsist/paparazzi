#!/usr/bin/env bash
# Regenerate the Flash! cast, BMX bike and camera prop with previews.
# Usage: scripts/gen-characters.sh [--only lou,bodyguard] [extra build_characters.py args]
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export TMPDIR="$ROOT/build/tmp"
mkdir -p "$TMPDIR" "$ROOT/blender/previews" "$ROOT/godot/assets/models"
BLENDER="${BLENDER:-$HOME/.local/bin/blender}"
exec "$BLENDER" --background --python "$ROOT/blender/build_characters.py" -- \
    --out "$ROOT/godot/assets/models" --preview "$@"
