#!/usr/bin/env bash
# The BMX still comes from the v1 character pipeline (blender/flashchars). Only the bike: the v1
# cast files would overwrite the v2 cast (lou, bodyguard) if built.
set -euo pipefail
cd "$(dirname "$0")/.."
export TMPDIR="$PWD/build/tmp"; mkdir -p "$TMPDIR"
exec ~/.local/bin/blender --background --threads 2 --python blender/build_characters.py -- --out godot/assets/models --only bmx_bike "$@"
