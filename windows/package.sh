#!/bin/bash
# package.sh PY_DIR WHEEL_DIR JMODS BUSCO_WHEELS OUT: puts the portable folder OUT/AssemblyStudio together, after build.sh
#   PY_DIR: tools/ of the "python" NuGet package (3.13); WHEEL_DIR: win_amd64 wheels of PySide6-Essentials, shiboken6, psutil, numpy, igraph and texttable (py3-none-any)
#   JMODS: jmods folder of a JDK 21 for Windows, see ports/fastqc/build.sh; BUSCO_WHEELS: see ports/busco/pylib.sh
# The source of the committed state (git HEAD) goes into source/, as the GPL asks for.
set -e
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); PY=$1; WH=$2; JMODS=$3; D=$5/AssemblyStudio
[ $# = 5 ] || { sed -n '2,4p' "$0"; exit 1; }
rm -rf "$D"; mkdir -p "$D"/{app,runtime,source,examples/{nextdenovo,nextpolish,flye,purge_dups,scaffolding,busco}}
D=$(cd "$D" && pwd); T=$(mktemp -d); trap 'rm -rf "$T"' EXIT

# Python and Qt
cp -r "$PY"/. "$D/runtime/"
rm -rf "$D"/runtime/{include,libs} "$D"/runtime/Lib/{test,idlelib,ensurepip,turtledemo,tkinter,venv,pydoc_data,site-packages}
find "$D/runtime" -name __pycache__ -prune -exec rm -rf {} +
S="$D/runtime/Lib/site-packages"; mkdir -p "$S"
for w in "$WH"/*.whl; do unzip -q -o "$w" -d "$T"; done
cp -r "$T"/{shiboken6,psutil} "$S/"; cp -r "$T"/*.dist-info "$S/"; rm -rf "$S"/psutil/tests
bash "$R/ports/common/copy_numpy.sh" "$T" "$S"
Q="$T/PySide6"; mkdir -p "$S/PySide6/plugins"
cp "$Q"/{__init__,_config,_git_pyside_version}.py "$Q"/Qt{Core,Gui,Widgets}.pyd "$Q"/Qt6{Core,Gui,Widgets}.dll "$Q"/pyside6.abi3.dll "$Q"/{msvcp140,msvcp140_1,msvcp140_2,vcruntime140,vcruntime140_1}.dll "$S/PySide6/"
for p in platforms/qwindows.dll styles imageformats/qico.dll; do mkdir -p "$S/PySide6/plugins/$(dirname $p)"; cp -r "$Q/plugins/$p" "$S/PySide6/plugins/$p"; done
# OK, Cancel and the like in Korean
mkdir -p "$S/PySide6/translations"; cp "$Q/translations/qtbase_ko.qm" "$S/PySide6/translations/"

# engines, examples, window
for t in nextdenovo nextpolish wtdbg2 flye; do bash "$R/ports/$t/win/install_engine.sh" "$D/engines/$t"; done
bash "$R/ports/common/install_engines.sh" "$D/engines" "$JMODS"
for t in hifiasm fastp genomescope racon purge_dups ntjoin; do mkdir -p "$D/engines/$t/bin"; cp "$R/ports/$t/build/win64/bin/"*.exe "$D/engines/$t/bin/"; done
mkdir -p "$D/engines/ragtag/bin"; cp "$D/engines/nextpolish/bin/samtools.exe" "$D/engines/ragtag/bin/"
for t in racon purge_dups ragtag ntjoin; do cp "$D/engines/wtdbg2/bin/minimap2.exe" "$D/engines/$t/bin/"; done
bash "$R/ports/ntjoin/pylib.sh" "$T" "$D/engines/ntjoin/pylib"
bash "$R/ports/busco/win/programs.sh" "$Q" "$T/busco"; bash "$R/ports/busco/install_engine.sh" "$D/engines/busco" "$4" "$T/busco"
cp "$R/ports/busco/build/busybox-w32-src.zip" "$D/source/"
for k in bacteria eukaryota; do cp "$R/ports/busco/test_data/$k/genome.fna" "$D/examples/busco/$k.fna"; done
cp "$R/ports/nextdenovo/test_data/reads_test.fa.gz" "$D/examples/nextdenovo/"
cp "$R/ports/nextpolish/test_data/"{lreads.fasta.gz,raw.genome.fasta,sreads.R1.fastq.gz,sreads.R2.fastq.gz} "$D/examples/nextpolish/"
cp "$R/ports/flye/flye/tests/data/ecoli_500kb_reads_hifi.fastq.gz" "$D/examples/flye/"
cp "$R/ports/purge_dups/test_data/"{draft.fasta,reads.fasta.gz} "$D/examples/purge_dups/"
cp "$R/ports/ragtag/test_data/"{draft,reference}.fasta.gz "$D/examples/scaffolding/"
cp -r "$R/app/main.py" "$R/app/studio" "$D/app/"; find "$D/app" -name __pycache__ -prune -exec rm -rf {} +
cp "$H/icon.ico" "$D/app/"; cp "$H/build/AssemblyStudio.exe" "$H/diagnose.cmd" "$D/"; cp "$R/LICENSE" "$D/LICENSE.txt"
for l in ko en; do sed 's/$/\r/' "$H/README-$l.txt" | sed '1s/^/\xef\xbb\xbf/' > "$D/README-$l.txt"; done
git -C "$R" archive --format=zip --prefix=assembly_studio/ -o "$D/source/assembly_studio-src.zip" HEAD
echo "$D"
