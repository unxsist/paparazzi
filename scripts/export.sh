#!/usr/bin/env bash
# Export playable builds into dist/: one folder and one zip per platform, the content/ folder
# next to the executable (the game reads it from there in an export); on macOS inside the app
# bundle (Flash.app/Contents/Resources/content), then the bundle is ad-hoc signed with rcodesign
# so Apple Silicon runs it.
# Usage: scripts/export.sh [linux] [windows] [macos]   (default all three; GODOT= the .NET editor,
#        default godot-net; RCODESIGN= rcodesign, default from PATH; VERSION_TAG= the name in the
#        zip, default dev)
set -euo pipefail
cd "$(dirname "$0")/.."
GODOT="${GODOT:-godot-net}"
RCODESIGN="${RCODESIGN:-rcodesign}"
TAG="${VERSION_TAG:-dev}"
TARGETS=("$@"); [ ${#TARGETS[@]} -eq 0 ] && TARGETS=(linux windows macos)
rm -rf dist; mkdir -p dist
"$GODOT" --headless --path godot --import
for target in "${TARGETS[@]}"; do
  name="flash-$TAG-$target"
  mkdir -p "dist/$name"
  case "$target" in
    linux|windows)
      if [ "$target" = linux ]; then preset="Linux"; bin="Flash.x86_64"; else preset="Windows Desktop"; bin="Flash.exe"; fi
      "$GODOT" --headless --path godot --export-release "$preset" "$PWD/dist/$name/$bin"
      [ -f "dist/$name/$bin" ] || { echo "export failed: $target" >&2; exit 1; }
      cp -r content "dist/$name/content"
      echo "$TAG" > "dist/$name/content/version.txt"   # shown on the title screen
      ;;
    macos)
      # Godot zips a universal (Apple Silicon and Intel) Flash!.app; unpack it, add the content,
      # then sign the finished bundle (signing seals every file in it)
      "$GODOT" --headless --path godot --export-release "macOS" "$PWD/dist/$name.godot.zip"
      [ -f "dist/$name.godot.zip" ] || { echo "export failed: $target" >&2; exit 1; }
      (cd "dist/$name" && unzip -q "../$name.godot.zip")
      rm "dist/$name.godot.zip"
      app="$(find "dist/$name" -maxdepth 1 -name '*.app' | head -n 1)"
      [ -n "$app" ] || { echo "export failed: no .app in the macOS zip" >&2; exit 1; }
      [ "$app" = "dist/$name/Flash.app" ] || mv "$app" "dist/$name/Flash.app"
      cp -r content "dist/$name/Flash.app/Contents/Resources/content"
      echo "$TAG" > "dist/$name/Flash.app/Contents/Resources/content/version.txt"
      if command -v "$RCODESIGN" >/dev/null 2>&1; then
        "$RCODESIGN" sign "dist/$name/Flash.app" >/dev/null
      else
        echo "warning: rcodesign not found, Flash.app is unsigned (Apple Silicon will refuse it)" >&2
      fi
      ;;
    *) echo "unknown target $target" >&2; exit 2 ;;
  esac
  cp README.md CHANGELOG.md "dist/$name/"
  (cd dist && zip -qry "$name.zip" "$name")
  echo "exported dist/$name.zip ($(du -h "dist/$name.zip" | cut -f1))"
done
