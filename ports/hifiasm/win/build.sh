#!/bin/bash
# Cross-compiles hifiasm for native Windows with mingw-w64 (posix threads).
#   apt install g++-mingw-w64-x86-64-posix libz-mingw-w64-dev && win/build.sh
# Output: build/win64/bin/hifiasm.exe
set -eo pipefail
cd "$(dirname "$0")/.."
P=x86_64-w64-mingw32; CC=${CC:-$P-gcc-posix}; CXX=${CXX:-$P-g++-posix}
B=$PWD/build/win64/bin; O=$PWD/build/obj; F=$PWD/../flye/win; WT=$PWD/../wtdbg2/win
rm -rf "$O"; mkdir -p "$B" "$O"
DEF="-D__USE_MINGW_ANSI_STDIO=1 -D_FILE_OFFSET_BITS=64 -D_WIN32_WINNT=0x0A00"
INC="-include $F/win_compat.h -include port.h"
{
for f in compat:win_compat main:win_main; do echo "$CC -O2 $DEF -c $F/${f#*:}.c -o $O/$f.o" | sed 's/:[a-z_]*\.o$/.o/'; done
echo "$CC -O2 -w $DEF -c $WT/wt_win.c -o $O/wt_win.o"
echo "$CC -O3 -w $DEF -msse4.2 -mpopcnt -c src/ksw2_extz2_sse.c -o $O/ksw2.o"
echo "$CXX -O2 $DEF $INC -DHF_PORT_IMPL -c port.cpp -o $O/port.o"
for f in $(ls -S src/*.cpp); do m=; [ $f = src/main.cpp ] && m=-Dmain=tool_main
echo "$CXX -O3 -w -Wformat $DEF $INC $m -msse4.2 -mpopcnt -fomit-frame-pointer -c $f -o $O/$(basename $f .cpp).cpp.o"; done
} | xargs -P "$(nproc)" -d '\n' -I{} bash -c '{}'
echo 'int tool_main(int, char **); extern "C" int flye_real_main(int c, char **v) { return tool_main(c, v); }' | $CXX -O2 -x c++ -c - -o "$O/entry.o"
$CXX "$O"/*.o -static -Wl,--stack,16777216 -Wl,--dynamicbase,--nxcompat,--high-entropy-va -lz -lpthread -lpsapi -lshell32 -lwinmm -o "$B/hifiasm.exe"
$P-strip "$B/hifiasm.exe"; ls -l "$B"
