#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
app="${1:-../Notar.app}"
res="$app/Contents/Resources"
test -f "$res/organizer/desktop.py"
cp macos/{index.html,*.js,*.css} "$res/"
cp -R src/organizer "$res/"
codesign --force --sign - "$app"
codesign --verify --strict --deep "$app"
