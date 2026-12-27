#!/bin/bash
# Cross-compiles racon for native Windows with mingw-w64 (posix threads).
#   apt install g++-mingw-w64-x86-64-posix libz-mingw-w64-dev && win/build.sh
# Output: build/win64/bin/racon.exe (the minimap2.exe that it works with comes from ports/wtdbg2)
set -eo pipefail
cd "$(dirname "$0")/.."
P=x86_64-w64-mingw32; CC=${CC:-$P-gcc-posix}; CXX=${CXX:-$P-g++-posix}
B=$PWD/build/win64/bin; O=$PWD/build/obj; F=$PWD/../flye/win; T=third_party
rm -rf "$O"; mkdir -p "$B" "$O"
DEF="-D__USE_MINGW_ANSI_STDIO=1 -D_FILE_OFFSET_BITS=64 -D_WIN32_WINNT=0x0A00 -DNOMINMAX"
# GCC cannot align 32-byte vectors on the Windows stack: let the assembler use unaligned moves
VEC="-Wa,-muse-unaligned-vector-move"
INC="-I$T/spoa/include -I$T/edlib -I$T/bioparser/include -I$T/thread_pool/include"
CP="$CXX -std=c++14 -O3 -w -DNDEBUG $DEF $VEC $INC -DVERSION='\"1.5.0\"' -DSPOA_GENERATE_DISPATCH -c"
{
for f in compat:win_compat main:win_main wrap:link_wrap; do echo "$CC -O2 $DEF -c $F/${f#*:}.c -o $O/${f%:*}.o"; done
for f in src/{logger,overlap,polisher,sequence,window}.cpp $T/edlib/edlib.cpp $T/spoa/src/{alignment_engine,graph,sisd_alignment_engine,simd_alignment_engine_dispatcher}.cpp; do echo "$CP -msse4.1 $f -o $O/$(basename $f .cpp).o"; done
echo "$CP -msse4.1 -Dmain=racon_main src/main.cpp -o $O/racon.o"
echo "$CP -msse4.1 $T/spoa/src/simd_alignment_engine_dispatch.cpp -o $O/simd_sse41.o"
echo "$CP -mavx2 $T/spoa/src/simd_alignment_engine_dispatch.cpp -o $O/z_simd_avx2.o"
} | xargs -P "$(nproc)" -d '\n' -I{} bash -c '{}'
echo 'int racon_main(int, char **); extern "C" int flye_real_main(int c, char **v) { return racon_main(c, v); }' | $CXX -O2 -x c++ -c - -o "$O/entry.o"
# z_simd_avx2.o last: the linker keeps the first copy of shared inline functions, and that has to run without AVX2
$CXX "$O"/*.o -static -Wl,--stack,16777216 -Wl,--dynamicbase,--nxcompat,--high-entropy-va \
	-Wl,--wrap=fopen,--wrap=fopen64,--wrap=gzopen,--wrap=rand,--wrap=srand -lz -lpthread -lpsapi -lshell32 -o "$B/racon.exe"
$P-strip "$B/racon.exe"; ls -l "$B"
