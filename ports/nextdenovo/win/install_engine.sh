#!/bin/bash
# install_engine.sh DEST: copy what the engine needs at run time
set -e
cd "$(dirname "$0")/.."; D=$1
mkdir -p "$D/bin" "$D/lib/paralleltask"
cp build/win64/bin/*.exe "$D/bin/"; cp build/win64/lib/*.dll lib/*.py "$D/lib/"; cp lib/paralleltask/*.py "$D/lib/paralleltask/"
cp nextDenovo "$D/nextDenovo.py"; cp VERSION LICENSE "$D/"
