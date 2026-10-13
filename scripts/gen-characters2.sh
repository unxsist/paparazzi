#!/usr/bin/env bash
# Regenerate the Flash! v2 characters (cast, crowd, dog, hand props) with previews.
# Usage: scripts/gen-characters2.sh [--only lou,celeb_aria] [--preview] [--samples 32] [extra build_characters2.py args]
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export TMPDIR="$ROOT/build/tmp"
mkdir -p "$TMPDIR" "$ROOT/blender/previews/v2" "$ROOT/godot/assets/models"
BLENDER="${BLENDER:-$HOME/.local/bin/blender}"
exec "$BLENDER" --background --threads 2 --python "$ROOT/blender/build_characters2.py" -- \
    --out "$ROOT/godot/assets/models" "$@"
