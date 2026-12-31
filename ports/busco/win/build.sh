#!/bin/bash
# Cross-compiles all programs of BUSCO for Windows, except NCBI's BLAST programs, which programs.sh downloads
#   apt install mingw-w64 libz-mingw-w64-dev cmake && win/build.sh
# Output: build/win64/bin/*.exe
set -e
H=$(cd "$(dirname "$0")" && pwd)
for s in tools metaeuk augustus busybox; do echo "-- $s"; bash "$H/build_$s.sh"; done
