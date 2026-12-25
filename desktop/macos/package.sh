#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
python_bin="${ORGANIZER_PYTHON:-$HOME/.local/share/uv/tools/organizer/bin/python3}"
"$python_bin" -c 'import sys, pypdf; assert sys.version_info >= (3,11)'
dest="${1:-$HOME/Applications/Notar.app}"
if [[ -e "$dest" && ! -f "$dest/Contents/Resources/organizer/desktop.py" ]]; then
  echo "An unrelated app already exists at $dest" >&2
  exit 1
fi
build="$(mktemp -d)/Notar.app"
res="$build/Contents/Resources"
mkdir -p "$res" "$build/Contents/MacOS" "$(dirname "$dest")"
swiftc -module-cache-path "$CLANG_MODULE_CACHE_PATH" macos/Organizer.swift -o "$build/Contents/MacOS/Notar"
swiftc -module-cache-path "$CLANG_MODULE_CACHE_PATH" macos/Keychain.swift -o "$res/Keychain"
swiftc -module-cache-path "$CLANG_MODULE_CACHE_PATH" macos/ReadMedia.swift -o "$res/ReadMedia"
icons="$(dirname "$build")/Organizer.iconset"
mkdir -p "$icons"
python3 - "$icons" <<'ICONS'
import sys
from PIL import Image
logo=Image.open('../public/notar.png').convert('RGBA')
for size in (16,32,128,256,512):
    for scale in [1,2]:
        n=size*scale
        logo.resize((n,n),Image.Resampling.LANCZOS).save(f"{sys.argv[1]}/icon_{size}x{size}{'@2x' if scale==2 else ''}.png")
ICONS
cp "$icons/icon_256x256@2x.png" "$res/mark.png"
iconutil -c icns "$icons" -o "$res/Notar.icns"
cp macos/notar.* "$res/"
cp -R macos/vendor "$res/"
cp macos/{studio.css,studio.js,app.js,workspace.js,style.css,workspace.css,index.html} "$res/"
cp -R src/organizer "$res/"
find "$res/organizer" -name '*.pyc' -delete
"$python_bin" - "$build/Contents/Info.plist" "$python_bin" <<'PY'
import plistlib,sys,pathlib,shutil,sysconfig
# Copy the uv standalone interpreter and its standard library only. Do not
# package the user's site packages, settings, credentials or local caches.
runtime=pathlib.Path(sys.argv[1]).parent/"Resources/runtime"
(runtime/"bin").mkdir(parents=True)
shutil.copy2(pathlib.Path(sys._base_executable).resolve(),runtime/"bin/python3")
lib=pathlib.Path(sysconfig.get_path("stdlib"))
shutil.copytree(lib,runtime/"lib"/lib.name,
    ignore=shutil.ignore_patterns("site-packages","__pycache__","*.pyc","test","idlelib","tkinter","turtledemo"))
for dylib in pathlib.Path(sys.base_prefix,"lib").glob("libpython*.dylib"):
    shutil.copy2(dylib,runtime/"lib"/dylib.name)
server=pathlib.Path(sys.argv[1]).parent/"Resources/organizer-mcp"
server.write_text('#!/bin/sh\ncd "$(dirname "$0")" || exit 1\nexport ORGANIZER_REQUIRE_VAULT=1 PYTHONPATH="$PWD" PYTHONNOUSERSITE=1\nexec "$PWD/runtime/bin/python3" -B -m organizer.agent_server "$@"\n')
server.chmod(0o755)
with open(sys.argv[1],"wb") as f:
    plistlib.dump(dict(CFBundleName="Notar",CFBundleIdentifier="local.notar.desktop",
        CFBundleExecutable="Notar",CFBundleIconFile="Notar.icns",CFBundlePackageType="APPL",CFBundleVersion="1",
        CFBundleShortVersionString="1.0",LSMinimumSystemVersion="13.0",NSHighResolutionCapable=True,
        NSCalendarsFullAccessUsageDescription="Show events in your daily note and match captures by time. Notar never edits events.",
        NSCalendarsUsageDescription="Read your agenda for daily notes and capture matching.",
        NSDesktopFolderUsageDescription="Scan the Desktop for files you choose to organize.",
        NSDownloadsFolderUsageDescription="Read Downloads and file confident matches in your vault.",
        OrganizerPython="runtime/bin/python3"),f)
PY
(cd "$res" && ./runtime/bin/python3 -I -B -c 'import sys,sqlite3,ssl,os; assert sys.prefix==os.path.abspath("runtime"); sqlite3.connect(":memory:").execute("create virtual table check_search using fts5(x)")')
codesign --force --sign - "$res/Keychain"
codesign --force --sign - "$res/ReadMedia"
codesign --force --sign - "$build"
codesign --verify --deep --strict "$build"
if [[ -e "$dest" ]]; then mv "$dest" "$(dirname "$build")/Previous.app"; fi
mv "$build" "$dest"
echo "$dest"
codesign --verify --deep --strict "$dest"
