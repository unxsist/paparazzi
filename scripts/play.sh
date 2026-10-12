#!/usr/bin/env bash
# Play Flash! on this VM. Default: the Compatibility renderer on virgl (the host's integrated GPU does
# the work, playable frame rates, no depth of field). FORWARD=1 runs Forward+ on lavapipe instead:
# the real look, a few frames per second. Extra args go to Godot (e.g. --resolution 1280x720).
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -n "${FORWARD:-}" ]; then
  exec godot-net --path godot "$@"
else
  GODOT_GL=1 exec godot-net --path godot "$@"
fi
