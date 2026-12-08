#!/usr/bin/env bash
# Publish the current dev HEAD to the public repo as one new commit (no dev history).
# Files in PRIVATE_ONLY (e.g. SAVESTATE.md) are removed from the public copy.
#   bash tools/publish_public.sh "message"
# Dev (private, full history): github.com/jeremyriel/holosmith-dev  (this folder's origin)
# Public (clean history):      github.com/TRAILblazer-Lab-UIC/holosmith
set -euo pipefail
MSG="${1:-Update from development}"
cd "$(dirname "$0")/.."
[ -z "$(git status --porcelain)" ] || { echo "Commit or stash dev changes first."; exit 1; }
WORK="$(mktemp -d)"
git clone -q --depth 1 https://github.com/TRAILblazer-Lab-UIC/holosmith.git "$WORK/pub"
find "$WORK/pub" -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +
git archive HEAD | tar -x -C "$WORK/pub"
# private-only files: kept in holosmith-dev, never published
PRIVATE_ONLY=(SAVESTATE.md bundling.md collateral)
for f in "${PRIVATE_ONLY[@]}"; do rm -rf "$WORK/pub/$f"; done
cd "$WORK/pub"
git config user.name "$(git -C "$OLDPWD" config user.name)"
git config user.email "$(git -C "$OLDPWD" config user.email)"
git add -A
if git diff --cached --quiet; then echo "Public repo already up to date."; exit 0; fi
git commit -q -m "$MSG"
git push -q origin main
echo "Published to https://github.com/TRAILblazer-Lab-UIC/holosmith"
rm -rf "$WORK"
