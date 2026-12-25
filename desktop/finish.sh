#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
bash refresh.sh
node tests/interface.cjs
for file in macos/*.js; do node --check "$file"; done
cd ..
plutil -lint Notar.app/Contents/Info.plist
codesign -dvv Notar.app 2>&1|head -15
ditto -c -k --keepParent Notar.app Notar-Mac-Intel.zip
unzip -tq Notar-Mac-Intel.zip
ls -lh Notar-Mac-Intel.zip
