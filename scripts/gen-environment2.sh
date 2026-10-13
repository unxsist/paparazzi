#!/usr/bin/env bash
# Regenerate the Boulevard environment kit (v3 detail pass: tiling textures, decals, street pieces,
# buildings, props, cars, the backdrop) into godot/assets/{models,textures,decals}/, with Cycles previews
# in blender/previews/v2/.
#
#   scripts/gen-environment2.sh                          # everything, no previews
#   scripts/gen-environment2.sh --preview                # everything + per-asset previews + blvd_block
#   scripts/gen-environment2.sh --only blvd_road_16m,bldg_cafe_8m --preview
#   scripts/gen-environment2.sh --only blvd_block --preview   # just the assembled block renders
#   scripts/gen-environment2.sh --only textures          # just the tiling textures
#   scripts/gen-environment2.sh --only decals            # just the decal PNGs (godot/assets/decals)
#   scripts/gen-environment2.sh --preview --samples 64
#   scripts/gen-environment2.sh --block-from-glb         # re-render the blvd_block views from the exported glbs
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export TMPDIR="$ROOT/build/tmp"
mkdir -p "$TMPDIR"
BLENDER="${BLENDER:-$HOME/.local/bin/blender}"
cd "$ROOT"
set +e
"$BLENDER" --background --threads "${THREADS:-2}" --python blender/build_environment2.py -- \
  --out "$ROOT/godot/assets/models" --textures-dir "$ROOT/godot/assets/textures" \
  --decals-dir "$ROOT/godot/assets/decals" \
  --previews-dir "$ROOT/blender/previews/v2" "$@" 2>&1 \
  | grep -vE '^(Fra:|$)|INFO: (Starting|Extracting|Primitives|Finished)|^Baking|^Bake|Sample [0-9]|Compiling|Updating|Synchroniz|Loading render kernels|Rendered|Denois|Remaining|Mem:|Path Tracing|Initializing|Waiting|Building|Scene|Finishing|Reading|Writing|Saving|Saved:|Time:|Read prefs|Blender quit|Info:'
exit "${PIPESTATUS[0]}"
