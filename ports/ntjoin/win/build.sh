#!/bin/bash
# Cross-compiles indexlr for native Windows with mingw-w64 (posix threads).
#   apt install g++-mingw-w64-x86-64-posix libz-mingw-w64-dev && win/build.sh
# Output: build/win64/bin/indexlr.exe (the minimap2.exe that it works with comes from ports/wtdbg2)
set -eo pipefail
cd "$(dirname "$0")/.."
P=x86_64-w64-mingw32; CC=${CC:-$P-gcc-posix}; CXX=${CXX:-$P-g++-posix}
B=$PWD/build/win64/bin; O=$PWD/build/obj; F=$PWD/../flye/win
rm -rf "$O"; mkdir -p "$B" "$O"
DEF="-D__USE_MINGW_ANSI_STDIO=1 -D_FILE_OFFSET_BITS=64 -D_WIN32_WINNT=0x0A00 -DNOMINMAX"
for f in win_compat win_main link_wrap; do $CC -O2 -w $DEF -c "$F/$f.c" -o "$O/$f.o"; done
$CXX -std=c++17 -O3 -Wall $DEF -Isrc -Dmain=tool_main -c src/indexlr.cpp -o "$O/indexlr.o"
echo 'int tool_main(int, char **); extern "C" int flye_real_main(int c, char **v) { return tool_main(c, v); }' | $CXX -O2 -x c++ -c - -o "$O/entry.o"
$CXX "$O"/*.o -static -Wl,--stack,16777216 -Wl,--dynamicbase,--nxcompat,--high-entropy-va \
	-Wl,--wrap=fopen,--wrap=fopen64,--wrap=gzopen,--wrap=rand,--wrap=srand -lz -lpthread -lpsapi -lshell32 -o "$B/indexlr.exe"
$P-strip "$B/indexlr.exe"; ls -l "$B"
