#!/usr/bin/env bash
# Five captures that show the state of the game, into build/tour/: the roaming view at noon and at
# dusk, the viewfinder on Aria and on Dirk with a scored photo each, and the roaming view zoomed in.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT="$PWD/build/tour"; mkdir -p "$OUT"
export SHOT_SIZE="${SHOT_SIZE:-1600x900}"
godot-shot --path godot -- --shot "$OUT/1_roam_noon.png" --frames 30 2>&1 | grep -E "^(shot|photo)" || true
godot-shot --path godot -- --shot "$OUT/2_aim_aria.png" --frames 40 --aim aria_vale --snap --lens 70 2>&1 | grep -E "^(shot|photo)" || true
godot-shot --path godot -- --shot "$OUT/3_aim_dirk.png" --frames 40 --aim dirk_steelman --snap --lens 35 2>&1 | grep -E "^(shot|photo)" || true
godot-shot --path godot -- --shot "$OUT/4_roam_dusk.png" --frames 30 --time 19:40 2>&1 | grep -E "^(shot|photo)" || true
godot-shot --path godot -- --shot "$OUT/5_aim_dusk_flash.png" --frames 40 --time 20:30 --aim kiki_belmont --snap --lens 50 --flash 2>&1 | grep -E "^(shot|photo)" || true
ls -la "$OUT"
