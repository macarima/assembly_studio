#!/bin/bash
# install_engine.sh DEST: copy what the engine needs at run time to engines/wtdbg2
set -e
cd "$(dirname "$0")/.."; D=$1
mkdir -p "$D/bin" "$D/licenses"
cp build/win64/bin/{wtdbg2,wtpoa-cns,minimap2,samtools}.exe "$D/bin/"
cp wtdbg2_run.py "$D/"; cp LICENSE.txt "$D/licenses/wtdbg2.txt"
cp third_party/minimap2/LICENSE.txt "$D/licenses/minimap2.txt"
cp third_party/samtools/LICENSE "$D/licenses/samtools.txt"; cp third_party/htslib/LICENSE "$D/licenses/htslib.txt"
