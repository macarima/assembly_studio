#!/bin/bash
# build.sh: cross-compiles AssemblyStudio.exe and the engines of all ports (FastQC is Java and is built by package.sh) for 64-bit Windows
#   apt install mingw-w64 libz-mingw-w64-dev nasm cmake && windows/build.sh [TOOL...]
# Output: ports/<tool>/build/win64/, windows/build/AssemblyStudio.exe
set -eo pipefail
H=$(cd "$(dirname "$0")" && pwd); P=x86_64-w64-mingw32
mkdir -p "$H/build"; cd "$H"
$P-windres launcher.rc -O coff -o build/launcher.o
$P-gcc -O2 -municode -mwindows -static -s launcher.c build/launcher.o -o build/AssemblyStudio.exe
for t in ${*:-nextdenovo nextpolish wtdbg2 flye hifiasm fastp genomescope racon purge_dups ntjoin busco}; do echo "== $t"; bash "$H/../ports/$t/win/build.sh"; done
