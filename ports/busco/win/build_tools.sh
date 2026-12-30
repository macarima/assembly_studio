#!/bin/bash
# Cross-compiles hmmsearch, miniprot and prodigal for Windows x64 with mingw-w64.
#   apt install mingw-w64 libz-mingw-w64-dev && win/build_tools.sh
# Output: build/win64/bin/*.exe
set -eo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD; CC=${CC:-x86_64-w64-mingw32-gcc-posix}
B=$ROOT/build/win64/bin; O=$ROOT/build/obj; mkdir -p $B $O/{hm,mp,pr,easel}
DEF="-D__USE_MINGW_ANSI_STDIO=1 -D_FILE_OFFSET_BITS=64 -D_WIN32_WINNT=0x0A00 -D_POSIX_THREAD_SAFE_FUNCTIONS"
INC="-I$ROOT/win/shim -include $ROOT/win/win_compat.h"
LD="-static -Wl,--stack,16777216 -Wl,--dynamicbase,--nxcompat,--high-entropy-va"
LIBS="-lz -lm -lpthread -lpsapi -lshell32"
par() { while read -r l; do o=${l##* -o }; c=${l##* -c }; c=${c%% -o *}; [ $o -nt $c ] && [ $o -nt win/build_tools.sh ] || echo "$l"; done | xargs -P "$(nproc)" -d '\n' -I{} bash -c '{}'; }
$CC -O2 -Wall $DEF -c win/win_compat.c -o $O/compat.o
$CC -O2 -Wall $DEF -c win/win_main.c -o $O/main.o
$CC -O2 -Wall $DEF -Iwin/shim -c win/win_posix.c -o $O/posix.o
C="$CC -O3 -w -msse2 $DEF $INC -Dmain=nd_real_main"
HI="-Iwin/cfg -Ihmmer/easel -Ihmmer/src"
{
for f in hmmer/easel/esl_*.c hmmer/easel/easel.c; do n=$(basename $f .c); case $n in *_neon|*_vmx|*_avx|*_avx512|esl_mpi) continue;; esac
	echo "$C $HI -include sys/mman.h -c $f -o $O/easel/$n.o"; done
for f in hmmer/src/*.c hmmer/src/impl_sse/*.c; do n=$(basename $f .c); case $n in hmmd*|hmmpgmd*|hmmc2|hmmerfm*|nhmmer|makehmmerdb|jackhmmer|phmmer|hmmscan|nhmmscan|hmmalign|hmmbuild|hmm[celps]*|cachedb*|alimask|p7_hmmcache|mpisupport|p7_hmmd*|vitscore|*benchmark*|*example*|hmmpress|hmmpgmd) [ $n = hmmsearch ] || [ $n = hmmer ] || continue;; esac
	echo "$C $HI -Dhmmer_dummy -c $f -o $O/hm/$n.o"; done
for f in miniprot/*.c; do case $f in */example.c) ;; *) echo "$C -std=gnu99 -c $f -o $O/mp/$(basename $f .c).o";; esac; done
for f in prodigal/*.c; do echo "$C -std=gnu99 -c $f -o $O/pr/$(basename $f .c).o"; done
} | par
rm -f $O/lib*.a
x86_64-w64-mingw32-ar rcs $O/libhm.a $(ls $O/hm/*.o | grep -v hmmsearch.o) $O/easel/*.o
P="$O/main.o $O/compat.o $O/posix.o $LD"
$CC $O/hm/hmmsearch.o $O/libhm.a $P $LIBS -o $B/hmmsearch.exe
$CC $O/mp/*.o $P $LIBS -o $B/miniprot.exe
$CC $O/pr/*.o $P $LIBS -o $B/prodigal.exe
$CC -O2 -Wall -Dmain=nd_real_main $DEF $INC win/bbstats.c $P $LIBS -o $B/bbstats.exe
x86_64-w64-mingw32-strip $B/*.exe; ls -l $B
