#!/usr/bin/env bash
# Record painted faces animating in the game (the face studio, src/App/FaceStudio.cs) and make a
# labelled MP4 and GIF of it, plus a still per expression.
# Usage: scripts/faces.sh <out dir> [models, default lou,celeb_kiki,rival_vic] [expressions] [hold seconds]
# Writes <out>/faces.mp4, <out>/faces.gif and <out>/<i>_<expression>.png. About 20 minutes here.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="$(mkdir -p "$1" && cd "$1" && pwd)"
MODELS="${2:-lou,celeb_kiki,rival_vic}"
EXPRS="${3:-neutral,smile,talk,shock,anger,sad,cheer,smug,kiss}"
HOLD="${4:-1.6}"
FPS=15
export TMPDIR="$ROOT/build/tmp"
mkdir -p "$TMPDIR" "$OUT/frames"
rm -f "$OUT"/frames/*.png
SHOT_SIZE="${SHOT_SIZE:-1600x900}" godot-shot --path "$ROOT/godot" --write-movie "$OUT/frames/f.png" --fixed-fps "$FPS" -- \
    --faces "$MODELS" --exprs "$EXPRS" --hold "$HOLD" --sheet "$OUT" --nocrowd --fixedres --quality high --time 16:00 \
    > "$OUT/godot.log" 2>&1 || true
n=$(ls "$OUT"/frames/f*.png 2>/dev/null | wc -l)
[ "$n" -gt 0 ] || { echo "faces: no frames (see $OUT/godot.log)" >&2; exit 1; }
# each expression's name in the corner while it plays
FONT="$(fc-match -f '%{file}' 'Liberation Sans:bold' 2>/dev/null || true)"
filters=""
i=0
IFS=',' read -ra names <<< "$EXPRS"
for e in "${names[@]}"; do
  a=$(awk "BEGIN{print $i * $HOLD}"); b=$(awk "BEGIN{print ($i + 1) * $HOLD}")
  filters+="drawtext=fontfile='$FONT':text='$e':x=36:y=30:fontsize=44:fontcolor=white:borderw=3:bordercolor=black@0.7:enable='between(t,$a,$b)',"
  i=$((i + 1))
done
ffmpeg -y -loglevel error -framerate "$FPS" -i "$OUT/frames/f%08d.png" -vf "${filters}scale=1280:-2" \
    -c:v libx264 -pix_fmt yuv420p -crf 20 "$OUT/faces.mp4"
ffmpeg -y -loglevel error -i "$OUT/faces.mp4" -vf "fps=$FPS,scale=800:-1:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=160[p];[s1][p]paletteuse=dither=bayer" \
    "$OUT/faces.gif"
rm -rf "$OUT/frames"
echo "faces: $n frames -> $OUT/faces.mp4, $OUT/faces.gif"
