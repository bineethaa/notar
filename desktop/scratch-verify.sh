#!/bin/bash
set -eu
cd "$(dirname "$0")"
app="/var/folders/m6/cnf7kcl50sgds97y1_lt85h80000gn/T/tmp.q9W3qrHCS0/Test.app"
codesign --verify --strict --deep "$app"
plutil -lint "$app/Contents/Info.plist"
for js in macos/*.js; do node --check "$js"; done
export PYTHONDONTWRITEBYTECODE=1
failed=0
for suite in vault workspace deep desktop atlas; do
 echo "$suite"
 python3 "tests/${suite}_smoke.py" "$app" || failed=1
done
exit "$failed"
