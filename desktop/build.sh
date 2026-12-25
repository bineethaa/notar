#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
node react-build.mjs
export CLANG_MODULE_CACHE_PATH="${TMPDIR:-/tmp}/notar-swift-cache"
mkdir -p "$CLANG_MODULE_CACHE_PATH"
python3 - <<'PY'
from pathlib import Path
s=Path('macos/install.sh').read_text()
s=s.replace('Organizer.app','Notar.app').replace('Organizer.icns','Notar.icns').replace('MacOS/Organizer','MacOS/Notar').replace('CFBundleName="Organizer"','CFBundleName="Notar"').replace('CFBundleExecutable="Organizer"','CFBundleExecutable="Notar"').replace('local.organizer.desktop','local.notar.desktop').replace('Organizer never edits','Notar never edits')
s=s.replace('swift macos/Icon.swift "$icons"', '''python3 - "$icons" <<'ICONS'
import sys
from PIL import Image
logo=Image.open('../public/notar.png').convert('RGBA')
for size in (16,32,128,256,512):
    for scale in [1,2]:
        n=size*scale
        logo.resize((n,n),Image.Resampling.LANCZOS).save(f"{sys.argv[1]}/icon_{size}x{size}{'@2x' if scale==2 else ''}.png")
ICONS''')
s=s.replace('iconutil -c icns "$icons" -o "$res/Notar.icns"', """python3 - "$res/Notar.icns" <<'ICNS'
import sys
from PIL import Image
Image.open('../public/notar.png').convert('RGBA').resize((1024,1024)).save(sys.argv[1],format='ICNS')
ICNS""")
s=s.replace('cp -R macos/vendor','cp macos/notar.* "$res/"\ncp -R macos/vendor')
s=s.replace('swiftc macos/', 'swiftc -module-cache-path "$CLANG_MODULE_CACHE_PATH" macos/')
s=s.replace('echo "$dest"','echo "$dest"\ncodesign --verify --deep --strict "$dest"')
Path('macos/package.sh').write_text(s)
PY
bash macos/package.sh "$PWD/../Notar.app"
