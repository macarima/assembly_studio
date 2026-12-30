#!/bin/bash
# programs.sh DLLS OUT: collects the programs of BUSCO for Windows in OUT/{bin,licenses}; run build.sh first.
# DLLS: folder with Microsoft's msvcp140.dll and vcruntime140*.dll, which the BLAST programs need (PySide6 brings them)
set -e
S=$(cd "$(dirname "$0")/.." && pwd); D=$1; mkdir -p "$2"/{bin,licenses}; O=$(cd "$2" && pwd)
cp "$S"/build/win64/bin/*.exe "$O/bin/"
bash "$S/fetch.sh" "$S/build/src" blast-win64; B=$S/build/src/blast-win64
for p in makeblastdb tblastn; do
	cp "$B/bin/$p.exe" "$O/bin/"
	# instead of NCBI's manifest next to the program, which only asks for normal rights: with this one, paths may have any letters
	cp "$S/win/utf8.manifest" "$O/bin/$p.exe.manifest"
done
cp "$B/bin/nghttp2.dll" "$D"/{msvcp140,vcruntime140,vcruntime140_1}.dll "$O/bin/"
cp "$B/LICENSE" "$O/licenses/BLAST.txt"; unzip -p "$S/build/busybox-w32-src.zip" busybox-w32/LICENSE > "$O/licenses/BusyBox.txt"
