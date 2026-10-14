#!/usr/bin/env bash
# CI: download the Godot .NET editor, the Linux, Windows and macOS release templates and rcodesign
# (ad-hoc signs the macOS app on Linux) into ~/godot.
set -euo pipefail
V="${GODOT_VERSION:?}"
DEST="$HOME/godot"
BASE="https://github.com/godotengine/godot/releases/download/${V}-stable"
mkdir -p "$DEST/templates"
curl -fsSL --retry 3 -o "$RUNNER_TEMP/godot.zip" "$BASE/Godot_v${V}-stable_mono_linux_x86_64.zip"
unzip -q "$RUNNER_TEMP/godot.zip" -d "$DEST"
curl -fsSL --retry 3 -o "$RUNNER_TEMP/templates.tpz" "$BASE/Godot_v${V}-stable_mono_export_templates.tpz"
unzip -q -j "$RUNNER_TEMP/templates.tpz" templates/version.txt templates/linux_release.x86_64 \
  templates/windows_release_x86_64.exe templates/windows_release_x86_64_console.exe templates/macos.zip \
  -d "$DEST/templates"
rm -f "$RUNNER_TEMP/godot.zip" "$RUNNER_TEMP/templates.tpz"
RC=0.29.0
RC_TGZ="apple-codesign-$RC-x86_64-unknown-linux-musl.tar.gz"
RC_SHA=dbe85cedd8ee4217b64e9a0e4c2aef92ab8bcaaa41f20bde99781ff02e600002
curl -fsSL --retry 3 -o "$RUNNER_TEMP/$RC_TGZ" \
  "https://github.com/indygreg/apple-platform-rs/releases/download/apple-codesign%2F$RC/$RC_TGZ"
echo "$RC_SHA  $RUNNER_TEMP/$RC_TGZ" | sha256sum -c -
mkdir -p "$DEST/bin"
tar -xzf "$RUNNER_TEMP/$RC_TGZ" -C "$DEST/bin" --strip-components=1 "apple-codesign-$RC-x86_64-unknown-linux-musl/rcodesign"
rm -f "$RUNNER_TEMP/$RC_TGZ"
