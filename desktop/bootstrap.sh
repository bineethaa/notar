#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
src="$HOME/Applications/Organizer.app/Contents"
dst="$(mktemp -d)/Notar.app"
export dst
mkdir -p "$dst/Contents/MacOS"
cp "$src/MacOS/Organizer" "$dst/Contents/MacOS/Notar"
res="$dst/Contents/Resources"
mkdir -p "$res"
ditto "$src/Resources/runtime" "$res/runtime"
cp "$src/Resources/"{Keychain,ReadMedia,organizer-mcp} "$res/"
cp "$src/Info.plist" "$dst/Contents/"
cp -R macos/vendor "$res/"
cp -R src/organizer "$res/"
python3 - <<'PY'
from PIL import Image
import os,plistlib,pathlib
p=pathlib.Path(os.environ['dst'])/'Contents'
info=plistlib.loads((p/'Info.plist').read_bytes())
info.update(CFBundleName='Notar',CFBundleDisplayName='Notar',CFBundleIdentifier='local.notar.desktop',CFBundleExecutable='Notar',CFBundleIconFile='Notar.icns')
(p/'Info.plist').write_bytes(plistlib.dumps(info))
logo=Image.open('../public/notar.png').convert('RGBA')
logo.resize((512,512),Image.Resampling.LANCZOS).save(p/'Resources/mark.png')
logo.resize((1024,1024),Image.Resampling.LANCZOS).save(p/'Resources/Notar.icns',format='ICNS')
PY
bash refresh.sh "$dst"
if [[ ! -e ../Notar.app ]];then mv "$dst" ../Notar.app;fi
node tests/interface.cjs
bash verify.sh
