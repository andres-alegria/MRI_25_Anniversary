#!/usr/bin/env bash
# Re-apply the story wiring to index.html, and the access gate as GATE in
# tools/apply-gate.py says (off since 7 Dec 2026: the gate is then removed).
#
# Run this after dropping a fresh Claude Design export over index.html: the
# export overwrites the wiring, and this puts it back. It changes index.html and
# nothing else. Committing and pushing are left to you: this script used to do
# both on its own, and the site goes live from whatever reaches main.
set -euo pipefail

cd "$(dirname "$0")/.."

python3 tools/apply-content.py
python3 tools/apply-gate.py

if git diff --quiet -- index.html; then
  echo "No change to index.html."
  exit 0
fi

echo "index.html is refreshed and not yet committed."
echo "Look it over, then commit and push it yourself. The live site is built from main:"
echo "  https://andres-alegria.github.io/MRI_25_Anniversary/"
