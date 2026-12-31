#!/bin/bash
# Cross-compiles the five programs of purge_dups for native Windows with mingw-w64.
#   apt install gcc-mingw-w64-x86-64-posix libz-mingw-w64-dev && win/build.sh
# Output: build/win64/bin/*.exe (the minimap2.exe that they work with comes from ports/wtdbg2)
set -eo pipefail
cd "$(dirname "$0")/.."
P=x86_64-w64-mingw32; CC=${CC:-$P-gcc-posix}; F=$PWD/../flye/win
B=$PWD/build/win64/bin; O=$PWD/build/obj
rm -rf "$O"; mkdir -p "$B" "$O"
DEF="-D__USE_MINGW_ANSI_STDIO=1 -D_FILE_OFFSET_BITS=64 -D_WIN32_WINNT=0x0A00"
C="$CC -O2 -w -Werror=implicit-function-declaration $DEF -DDEBUG -include $F/win_compat.h"
for f in win_compat win_main; do $CC -O2 -w $DEF -c "$F/$f.c" -o "$O/$f.o"; done
. ./programs.sh
while read -r exe src; do
	$C -Dmain=flye_real_main $src "$O/win_main.o" "$O/win_compat.o" -static -Wl,--stack,16777216 \
		-Wl,--dynamicbase,--nxcompat,--high-entropy-va -lz -lm -lpthread -lpsapi -lshell32 -o "$B/$exe.exe"
done <<< "$PROGRAMS"
$P-strip "$B"/*.exe; ls -l "$B"
