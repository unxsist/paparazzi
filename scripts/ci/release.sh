#!/usr/bin/env bash
# CI, after a green build on main: tag this run v<VERSION>.<run number> and publish a GitHub
# release with the builds from dist/ and notes from the changelog and the commits since the last tag.
set -euo pipefail
cd "$(dirname "$0")/../.."
TAG="v$(tr -d '[:space:]' < VERSION).${GITHUB_RUN_NUMBER:?}"
if gh release view "$TAG" >/dev/null 2>&1; then echo "release $TAG exists"; exit 0; fi
PREV="$(git describe --tags --abbrev=0 --match 'v*' 2>/dev/null || true)"
{
  echo "Playable builds of \`$(git rev-parse --short HEAD)\`: unzip and run \`Flash.exe\` (Windows) or \`Flash.x86_64\` (Linux)."
  echo
  echo "### Latest changelog entry"
  awk '/^## /{n++} n==1' CHANGELOG.md | tail -n +2
  echo
  if [ -n "$PREV" ]; then echo "### Commits since $PREV"; git log --format='- %s (%h)' "$PREV..HEAD"
  else echo "### Commits"; git log --format='- %s (%h)' -n 30; fi
} > "$RUNNER_TEMP/notes.md"
gh release create "$TAG" --target "$GITHUB_SHA" --title "Flash! $TAG" --notes-file "$RUNNER_TEMP/notes.md" dist/*.zip
echo "released $TAG"
