#!/usr/bin/env bash
# The one check before every commit: build the sim with warnings as errors, run its tests,
# validate the content, and build the Godot project's C#.
set -euo pipefail
cd "$(dirname "$0")/.."
DOTNET="${DOTNET:-dotnet10}"
command -v "$DOTNET" >/dev/null || DOTNET=dotnet
export DOTNET_CLI_TELEMETRY_OPTOUT=1
"$DOTNET" build sim/Flash.slnx -c Release -warnaserror -nologo -v quiet
"$DOTNET" test sim/Flash.slnx -c Release --no-build -nologo -v quiet
if [ -d content ] && [ -n "$(ls -A content 2>/dev/null)" ]; then
  "$DOTNET" run --project sim/Flash.Cli -c Release --no-build -- content validate content
fi
"$DOTNET" build godot/Flash.csproj -c Debug -warnaserror -nologo -v quiet
echo "check: ok"
