#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
./build.sh
./verify.sh
ditto -c -k --keepParent ../Notar.app ../Notar-Mac-Intel.zip
unzip -tq ../Notar-Mac-Intel.zip
