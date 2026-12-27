#!/bin/bash
# Cross-compiles the native Windows programs with mingw-w64 (posix threads).
#   apt install mingw-w64 libz-mingw-w64-dev && win/build.sh
# Output: build/win64/bin/*.exe
set -eo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD
CC=${CC:-x86_64-w64-mingw32-gcc-posix}
AR=${AR:-x86_64-w64-mingw32-ar}
STRIP=${STRIP:-x86_64-w64-mingw32-strip}
B=$ROOT/build/win64/bin; O=$ROOT/build/obj; T=third_party
rm -rf "$O"; mkdir -p $B $O/{mm,hts/cram,hts/htscodecs/htscodecs,hts/os,st,inc_hts,inc_st}
DEF="-D__USE_MINGW_ANSI_STDIO=1 -D_FILE_OFFSET_BITS=64 -D_WIN32_WINNT=0x0A00 -D_POSIX_THREAD_SAFE_FUNCTIONS"
W="-Wall -Wno-unused-function -Wno-unknown-pragmas"
# worker threads inherit the reserve; Linux gives them 8 MB
LD="-static -Wl,--stack,16777216 -Wl,--dynamicbase,--nxcompat,--high-entropy-va"
LIBS="-lz -lm -lpthread -lpsapi -lshell32 -lwinmm"
par() { xargs -P "$(nproc)" -I{} bash -c '{}'; }

for f in win_compat win_main wt_win; do echo "$CC -O2 $W $DEF -c win/$f.c -o $O/$f.o"; done | par
BASE="$O/win_main.o $O/win_compat.o"

# --- samtools 1.21 (view, sort, merge, index) on htslib 1.21, without curl, bz2, lzma and libdeflate
cat > $O/inc_hts/config.h <<'H'
#define HAVE_FSEEKO 1
#define HAVE_GMTIME_R 1
#define HAVE_LIBZ 1
#define HAVE_SETMODE 1
#define HAVE_DECL___CPUID_COUNT 1
#define HAVE_DECL___GET_CPUID_MAX 1
#define HAVE_POPCNT 1
#define HAVE_SSE4_1 1
#define HAVE_SSSE3 1
#define HAVE_ATTRIBUTE_CONSTRUCTOR 1
#define HAVE_ATTRIBUTE_TARGET_SSSE3 1
#define HAVE_BUILTIN_CPU_SUPPORT_SSSE3 1
H
echo '#define HTS_VERSION_TEXT "1.21"' > $O/inc_hts/version.h
echo '#define HTSCODECS_VERSION_TEXT "1.6.1"' > $T/htslib/htscodecs/htscodecs/version.h
echo '#define SAMTOOLS_VERSION "1.21"' > $O/inc_st/version.h
: > $O/inc_st/config.h
cat > $O/inc_hts/config_vars.h <<'H'
#define HTS_CC "mingw-w64"
#define HTS_CPPFLAGS ""
#define HTS_CFLAGS ""
#define HTS_LDFLAGS ""
#define HTS_LIBS ""
H
HTS="kfunc kstring bcf_sr_sort bgzf errmod faidx header hfile hts hts_expr hts_os md5 multipart probaln realn regidx region sam sam_mods simd synced_bcf_reader vcf_sweep tbx textutils thread_pool vcf vcfutils"
for f in $(cd $T/htslib && ls cram/*.c htscodecs/htscodecs/*.c); do HTS="$HTS ${f%.c}"; done
{
for f in $HTS; do
	x=; case $f in htscodecs/*) x=-DND_NO_ZLIB;; esac; case $f in *_avx2) x="$x -mavx2 -mpopcnt";; *_avx512) x="$x -mavx512f -mpopcnt";; *_sse4) x="$x -msse4.1 -mssse3 -mpopcnt";; esac
	echo "$CC -O2 -w $DEF $x -include win/win_compat.h -I$O/inc_hts -Iwin/include -I$T/htslib -I$T/htslib/htscodecs -c $T/htslib/$f.c -o $O/hts/$f.o"
done
for f in $T/samtools/*.c $T/samtools/lz4/lz4.c win/samtools_main.c; do
	m=; [ $f = win/samtools_main.c ] && m=-Dmain=nd_real_main
	echo "$CC -O2 -w $DEF $m -include win/win_compat.h -I$O/inc_st -I$T/htslib -I$T/samtools -I$T/samtools/lz4 -c $f -o $O/st/$(basename $f .c).o"
done
# --- minimap2 2.28
MC="$CC -O2 $W $DEF -DHAVE_KALLOC -include win/win_compat.h -I$T/minimap2 -c"
for f in kthread kalloc misc bseq sketch sdust options index lchain align hit seed jump map format pe esterr splitidx; do
	[ -f $T/minimap2/$f.c ] && echo "$MC $T/minimap2/$f.c -o $O/mm/$f.o"
done
echo "$MC -Dmain=nd_real_main $T/minimap2/main.c -o $O/mm/main.o"
echo "$MC -msse2 $T/minimap2/ksw2_ll_sse.c -o $O/mm/ksw2_ll_sse.o"
for f in extz2 extd2 exts2; do
	echo "$MC -msse4.1 -DKSW_CPU_DISPATCH $T/minimap2/ksw2_${f}_sse.c -o $O/mm/ksw2_${f}_sse41.o"
	echo "$MC -msse2 -mno-sse4.1 -DKSW_CPU_DISPATCH -DKSW_SSE2_ONLY $T/minimap2/ksw2_${f}_sse.c -o $O/mm/ksw2_${f}_sse2.o"
done
echo "$MC -msse4.1 -DKSW_CPU_DISPATCH $T/minimap2/ksw2_dispatch.c -o $O/mm/ksw2_dispatch.o"
} | par
rm -f $O/libhts.a; $AR rcs $O/libhts.a $(find $O/hts -name '*.o')

# --- wtdbg2
WC="$CC -O3 -W -Wall -Wno-unused-but-set-variable $DEF -DVERSION=2.5 -DRELEASE=20190621 -mpopcnt -msse4.2 -include win/wt_win.h -Dmain=nd_real_main"
{
for p in wtdbg2:wtdbg.c kbm2:kbm.c wtpoa-cns:wtpoa-cns.c; do
	echo "$WC ${p#*:} ksw.c $BASE $O/wt_win.o $LD $LIBS -o $B/${p%:*}.exe"
done
echo "$CC $O/mm/*.o $BASE $LD $LIBS -o $B/minimap2.exe"
echo "$CC $O/st/*.o $O/libhts.a $BASE $LD $LIBS -lws2_32 -o $B/samtools.exe"
} | par
$STRIP $B/*.exe
ls -l $B
