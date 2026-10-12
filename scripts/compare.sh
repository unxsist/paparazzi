#!/usr/bin/env bash
# Put a game capture next to the concept for a check-in: scripts/compare.sh build/x.png [concept.png] [out.png]
# Both are scaled to 900 px tall and stacked side by side with labels.
set -euo pipefail
cd "$(dirname "$0")/.."
SHOT="${1:?usage: compare.sh <capture.png> [concept.png] [out.png]}"
CONCEPT="${2:-docs/art/concept/01_boulevard_golden_hour.png}"
OUT="${3:-${SHOT%.png}.compare.png}"
FONT="godot/assets/fonts/Nunito-Variable.ttf"
ffmpeg -v error -y -i "$CONCEPT" -i "$SHOT" -filter_complex \
  "[0]scale=-2:900,drawtext=fontfile=$FONT:text='Concept':x=24:y=20:fontsize=34:fontcolor=white:box=1:boxcolor=black@0.5:boxborderw=10[a];\
   [1]scale=-2:900,drawtext=fontfile=$FONT:text='Game':x=24:y=20:fontsize=34:fontcolor=white:box=1:boxcolor=black@0.5:boxborderw=10[b];\
   [a][b]hstack=inputs=2" "$OUT"
echo "$OUT"
