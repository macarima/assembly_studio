#!/bin/bash
# Cross-compiles fastp for native Windows with mingw-w64 (posix threads).
#   apt install g++-mingw-w64-x86-64-posix libz-mingw-w64-dev nasm && win/build.sh
# Output: build/win64/bin/fastp.exe
set -eo pipefail
cd "$(dirname "$0")/.."
P=x86_64-w64-mingw32; CC=${CC:-$P-gcc-posix}; CXX=${CXX:-$P-g++-posix}
B=$PWD/build/win64/bin; O=$PWD/build/obj; F=$PWD/../flye/win; T=third_party
rm -rf "$O"; mkdir -p "$B" "$O"/{c,cc}
DEF="-D__USE_MINGW_ANSI_STDIO=1 -D_FILE_OFFSET_BITS=64 -D_WIN32_WINNT=0x0A00 -DNOMINMAX"
# GCC cannot align 32-byte vectors on the Windows stack: let the assembler use unaligned moves
VEC="-Wa,-muse-unaligned-vector-move"
INC="-I$T/isa-l/include -I$T/isa-l/include/isa-l -I$T/libdeflate -I$T/highway"
par() { xargs -P "$(nproc)" -d '\n' -I{} bash -c '{}'; }
{
echo "$CC -O2 $DEF -c $F/win_compat.c -o $O/c/compat.o"
echo "$CC -O2 $DEF -c $F/win_main.c -o $O/c/main.o"
echo "$CC -O2 $DEF -c $F/link_wrap.c -o $O/c/wrap.o"
for f in $(find $T/libdeflate/lib -name '*.c'); do echo "$CC -O2 $DEF $VEC $INC -c $f -o $O/c/ld_$(echo ${f#$T/libdeflate/lib/} | tr / _).o"; done
for f in $T/isa-l/igzip/igzip_inflate.c $T/isa-l/igzip/hufftables_c.c $T/isa-l/dispatch.c; do echo "$CC -O2 $DEF $INC -c $f -o $O/c/isal_$(basename $f .c).o"; done
for f in igzip_decode_block_stateless_01 igzip_decode_block_stateless_04 rfc1951_lookup; do echo "nasm -f win64 -I $T/isa-l/include/ -I $T/isa-l/igzip/ $T/isa-l/igzip/$f.asm -o $O/c/$f.o"; done
for f in $T/highway/hwy/*.cc; do echo "$CXX -std=c++17 -O2 -w $DEF $VEC $INC -c $f -o $O/cc/hwy_$(basename $f .cc).o"; done
for f in src/*.cpp win/fp_port.cpp; do m=; [ $f = src/main.cpp ] && m=-Dmain=flye_real_main_cxx; echo "$CXX -std=c++17 -O3 -w $DEF $VEC $INC -I. $m -c $f -o $O/cc/$(basename $f .cpp).o"; done
} | par
echo 'int flye_real_main_cxx(int, char **); extern "C" int flye_real_main(int c, char **v) { return flye_real_main_cxx(c, v); }' | $CXX -O2 -x c++ -c - -o "$O/cc/entry.o"
$CXX "$O"/c/*.o "$O"/cc/*.o -static -Wl,--stack,16777216 -Wl,--dynamicbase,--nxcompat,--high-entropy-va \
	-Wl,--wrap=fopen,--wrap=fopen64,--wrap=gzopen,--wrap=rand,--wrap=srand -lz -lpthread -lpsapi -lshell32 -o "$B/fastp.exe"
$P-strip "$B/fastp.exe"; ls -l "$B"
