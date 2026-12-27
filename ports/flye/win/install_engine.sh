#!/bin/bash
# install_engine.sh DEST: copy what the engine needs at run time
set -e
cd "$(dirname "$0")/.."; D=$1
rm -rf "$D/flye"; mkdir -p "$D/bin"
cp build/win64/bin/*.exe "$D/bin/"; cp -r flye "$D/"; rm -rf "$D/flye/tests"
find "$D/flye" -name __pycache__ -prune -exec rm -rf {} +
cp win/run_flye.py LICENSE "$D/"
find "$D/flye" -name '.*.sw?' -delete
mkdir -p "$D/licenses"
for l in minimap2/LICENSE.txt samtools-1.9/LICENSE samtools-1.9/htslib-1.9/LICENSE lemon/LICENSE libcuckoo/LICENSE interval_tree/LICENSE; do cp "lib/$l" "$D/licenses/$(echo ${l%/*} | tr / _).txt"; done
