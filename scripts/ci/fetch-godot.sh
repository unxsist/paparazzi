#!/usr/bin/env bash
# CI: download the Godot .NET editor and the Linux and Windows release templates into ~/godot.
set -euo pipefail
V="${GODOT_VERSION:?}"
DEST="$HOME/godot"
BASE="https://github.com/godotengine/godot/releases/download/${V}-stable"
mkdir -p "$DEST/templates"
curl -fsSL --retry 3 -o "$RUNNER_TEMP/godot.zip" "$BASE/Godot_v${V}-stable_mono_linux_x86_64.zip"
unzip -q "$RUNNER_TEMP/godot.zip" -d "$DEST"
curl -fsSL --retry 3 -o "$RUNNER_TEMP/templates.tpz" "$BASE/Godot_v${V}-stable_mono_export_templates.tpz"
unzip -q -j "$RUNNER_TEMP/templates.tpz" templates/version.txt templates/linux_release.x86_64 \
  templates/windows_release_x86_64.exe templates/windows_release_x86_64_console.exe -d "$DEST/templates"
rm -f "$RUNNER_TEMP/godot.zip" "$RUNNER_TEMP/templates.tpz"
