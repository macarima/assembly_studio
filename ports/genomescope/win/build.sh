#!/bin/bash
# Cross-compiles KMC (counts the k-mers for GenomeScope) for native Windows with mingw-w64 (posix threads).
#   apt install g++-mingw-w64-x86-64-posix libz-mingw-w64-dev && win/build.sh
# Output: build/win64/bin/{kmc,kmc_histogram}.exe
set -eo pipefail
cd "$(dirname "$0")/../kmc"
P=x86_64-w64-mingw32; CC=${CC:-$P-gcc-posix}; CXX=${CXX:-$P-g++-posix}
B=$PWD/../build/win64/bin; O=$PWD/../build/obj; F=$PWD/../../flye/win
rm -rf "$O"; mkdir -p "$B" "$O"/{core,api}
DEF="-D__USE_MINGW_ANSI_STDIO=1 -D_FILE_OFFSET_BITS=64 -D_WIN32_WINNT=0x0A00 -DNOMINMAX -DMAX_K=32"
# GCC cannot align 32-byte vectors on the Windows stack: let the assembler use unaligned moves
CP="$CXX -std=c++14 -O3 -w -fsigned-char $DEF -Wa,-muse-unaligned-vector-move -include cstring -include string -I. -c"
{
for f in compat:win_compat main:win_main wrap:link_wrap; do echo "$CC -O2 $DEF -c $F/${f#*:}.c -o $O/${f%:*}.o"; done
for f in mem_disk_file rev_byte bkb_writer cpu_info bkb_reader fastq_reader timer develop kb_completer kb_storer kmer splitter kb_collector kmc_runner kff_writer; do echo "$CP kmc_core/$f.cpp -o $O/core/$f.o"; done
for f in sse2:-msse2 sse41:-msse4.1 avx:-mavx avx2:-mavx2; do echo "$CP ${f#*:} kmc_core/raduls_${f%:*}.cpp -o $O/core/z_raduls_${f%:*}.o"; done
for f in mmer kmc_file kmer_api; do echo "$CP kmc_api/$f.cpp -o $O/api/$f.o"; done
echo "$CP -Dmain=tool_main kmc_CLI/kmc.cpp -o $O/kmc.o"
echo "$CP -Dmain=tool_main kmc_histogram.cpp -o $O/kmc_histogram.o"
} | xargs -P "$(nproc)" -d '\n' -I{} bash -c '{}'
echo 'int tool_main(int, char **); extern "C" int flye_real_main(int c, char **v) { return tool_main(c, v); }' | $CXX -O2 -x c++ -c - -o "$O/entry.o"
LD="-static -Wl,--stack,16777216 -Wl,--dynamicbase,--nxcompat,--high-entropy-va -Wl,--wrap=fopen,--wrap=fopen64,--wrap=gzopen,--wrap=rand,--wrap=srand"
$CXX "$O"/{kmc,entry,compat,main,wrap}.o "$O"/core/*.o "$O"/api/*.o $LD -lz -lpthread -lpsapi -lshell32 -o "$B/kmc.exe"
$CXX "$O"/{kmc_histogram,entry,compat,main,wrap}.o "$O"/api/*.o $LD -lz -lpthread -lpsapi -lshell32 -o "$B/kmc_histogram.exe"
$P-strip "$B"/*.exe; ls -l "$B"
