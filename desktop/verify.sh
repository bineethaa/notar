#!/bin/bash
set -eu
cd "$(dirname "$0")"
app="$(cd .. && pwd)/Notar.app"
codesign --verify --strict --deep "$app"
plutil -lint "$app/Contents/Info.plist"
for js in macos/*.js; do node --check "$js"; done
export PYTHONDONTWRITEBYTECODE=1
node tests/interface.cjs
node tests/react.cjs
node tests/vault_ui.cjs
python3 tests/catalog_view.py
python3 tests/assistant.py
python3 tests/bridge.py
failed=0
for suite in vault workspace deep desktop atlas; do
 echo "$suite"
 python3 "tests/${suite}_smoke.py" "$app" || failed=1
done
exit "$failed"
