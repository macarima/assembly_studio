#!/bin/bash
# Cross-compiles sh.exe (BusyBox for Windows with only what MetaEuk's scripts call). Output: build/win64/bin/sh.exe, build/busybox-w32-src.zip
# The GPL asks for the source next to the program: package.sh puts the zip into source/
set -eo pipefail
cd "$(dirname "$0")/.."; R=$PWD; S=$R/build/src/busybox; mkdir -p build/win64/bin
bash fetch.sh build/src busybox
cd "$S"; git clean -fdxq; cp "$R/win/busybox.config" .config
yes '' | make -s oldconfig > /dev/null || true
make -s -j"$(nproc)" CROSS_COMPILE=x86_64-w64-mingw32- busybox.exe 2>&1 | grep -v warning | tail -3
cp busybox.exe "$R/build/win64/bin/sh.exe"; x86_64-w64-mingw32-strip "$R/build/win64/bin/sh.exe"
git clean -fdxq; git archive --format=zip --prefix=busybox-w32/ -o "$R/build/busybox-w32-src.zip" HEAD; ls -l "$R/build/win64/bin/sh.exe"
