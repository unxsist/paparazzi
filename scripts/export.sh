#!/usr/bin/env bash
# Export playable builds into dist/: one folder and one zip per platform, the content/ folder
# next to the executable (the game reads it from there in an export).
# Usage: scripts/export.sh [linux] [windows]   (default both; GODOT= the .NET editor, default godot-net;
#        VERSION_TAG= the name in the zip, default dev)
set -euo pipefail
cd "$(dirname "$0")/.."
GODOT="${GODOT:-godot-net}"
TAG="${VERSION_TAG:-dev}"
TARGETS=("$@"); [ ${#TARGETS[@]} -eq 0 ] && TARGETS=(linux windows)
rm -rf dist; mkdir -p dist
"$GODOT" --headless --path godot --import
for target in "${TARGETS[@]}"; do
  case "$target" in
    linux) preset="Linux"; bin="Flash.x86_64" ;;
    windows) preset="Windows Desktop"; bin="Flash.exe" ;;
    *) echo "unknown target $target" >&2; exit 2 ;;
  esac
  name="flash-$TAG-$target"
  mkdir -p "dist/$name"
  "$GODOT" --headless --path godot --export-release "$preset" "$PWD/dist/$name/$bin"
  [ -f "dist/$name/$bin" ] || { echo "export failed: $target" >&2; exit 1; }
  cp -r content "dist/$name/content"
  cp README.md CHANGELOG.md "dist/$name/"
  (cd dist && zip -qr "$name.zip" "$name")
  echo "exported dist/$name.zip ($(du -h "dist/$name.zip" | cut -f1))"
done
