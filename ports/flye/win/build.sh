#!/bin/bash
# Cross-compiles the native Windows programs of Flye with mingw-w64 (posix threads).
#   apt install g++-mingw-w64-x86-64-posix libz-mingw-w64-dev && win/build.sh
# Output: build/win64/bin/*.exe
set -eo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD
P=x86_64-w64-mingw32
CC=${CC:-$P-gcc-posix}; CXX=${CXX:-$P-g++-posix}; AR=${AR:-$P-ar}; STRIP=${STRIP:-$P-strip}
B=$ROOT/build/win64/bin; O=$ROOT/build/obj
mkdir -p $B $O/{mm,sam,hts/cram,inc}
DEF="-D__USE_MINGW_ANSI_STDIO=1 -D_FILE_OFFSET_BITS=64 -D_WIN32_WINNT=0x0A00 -D_POSIX_THREAD_SAFE_FUNCTIONS"
INC="-include $ROOT/win/win_compat.h"
W="-Wall -Wno-unused-function -Wno-unknown-pragmas"
# worker threads inherit the reserve; Linux gives them 8 MB
LD="-static -Wl,--stack,16777216 -Wl,--dynamicbase,--nxcompat,--high-entropy-va"
LIBS="-lz -lm -lpthread -lpsapi -lshell32"
# KEEP=1 reuses objects that are newer than their source (headers are not checked)
par() { python3 -c 'import os,re,sys
for l in sys.stdin:
    m=re.search(r" -c (\S+) -o (\S+)",l)
    if not (os.environ.get("KEEP") and m and os.path.exists(m[2]) and os.path.getmtime(m[2])>os.path.getmtime(m[1])): sys.stdout.write(l)' | xargs -r -P "$(nproc)" -d '\n' -I{} bash -c '{}'; }

HT=lib/samtools-1.9/htslib-1.9; ST=lib/samtools-1.9
cat > $O/inc/config.h <<'H'
#define HAVE_FSEEKO 1
#define HAVE_GMTIME_R 1
#define HAVE_INTTYPES_H 1
#define HAVE_LIBZ 1
#define HAVE_SETMODE 1
#define HAVE_STDINT_H 1
#define HAVE_CLOSESOCKET 1
H
printf '#define HTS_VERSION "1.9"\n#define SAMTOOLS_VERSION "1.9"\n' > $O/inc/version.h

HTS="kfunc knetfile kstring bcf_sr_sort bgzf errmod faidx hfile hfile_net hts hts_os md5 multipart probaln realn regidx sam synced_bcf_reader vcf_sweep tbx textutils thread_pool vcf vcfutils cram/cram_codecs cram/cram_decode cram/cram_encode cram/cram_external cram/cram_index cram/cram_io cram/cram_samtools cram/cram_stats cram/files cram/mFILE cram/open_trace_file cram/pooled_alloc cram/rANS_static cram/sam_header cram/string_alloc"
SAM="bam_index sam_view bam_sort bam2depth bedidx sam_opts sam_utils bam bam_aux sam sam_header bam_import bam_plbuf"
MM="kthread kalloc misc bseq sketch sdust options index lchain align hit seed map format pe esterr splitidx"
MC="$CC -O2 $W $DEF $INC -DHAVE_KALLOC -Ilib/minimap2 -c"
CXXF="-Wall -Wextra -Wno-missing-field-initializers -std=c++11 -O3 -DNDEBUG $DEF -DNOMINMAX -DWIN32_LEAN_AND_MEAN -DNOGDI -Iwin/include -Ilib/libcuckoo -Ilib/interval_tree -Ilib/lemon -Ilib/minimap2"
MOD=$(cd src && ls */*.cpp main.cpp)
{
for f in compat:win_compat main:win_main wrap:link_wrap; do echo "$CC -O2 $W $DEF -c win/${f#*:}.c -o $O/${f%:*}.o"; done
for f in $HTS; do echo "$CC -O2 -w $DEF $INC -I$O/inc -I$HT -c $HT/$f.c -o $O/hts/$f.o"; done
for f in $SAM; do echo "$CC -O2 -w $DEF $INC -I$O/inc -I$ST -I$HT -c $ST/$f.c -o $O/sam/$f.o"; done
echo "$CC -O2 $W $DEF $INC -Dmain=flye_real_main -I$O/inc -I$ST -I$HT -c win/samtools_main.c -o $O/sam/main.o"
for f in $MM; do echo "$MC lib/minimap2/$f.c -o $O/mm/$f.o"; done
echo "$MC -Dmain=flye_real_main lib/minimap2/main.c -o $O/mm_main.o"
echo "$MC -msse2 lib/minimap2/ksw2_ll_sse.c -o $O/mm/ksw2_ll_sse.o"
for f in extz2 extd2 exts2; do
	echo "$MC -msse4.1 -DKSW_CPU_DISPATCH lib/minimap2/ksw2_${f}_sse.c -o $O/mm/ksw2_${f}_sse41.o"
	echo "$MC -msse2 -mno-sse4.1 -DKSW_CPU_DISPATCH -DKSW_SSE2_ONLY lib/minimap2/ksw2_${f}_sse.c -o $O/mm/ksw2_${f}_sse2.o"
done
echo "$MC -msse4.1 -DKSW_CPU_DISPATCH lib/minimap2/ksw2_dispatch.c -o $O/mm/ksw2_dispatch.o"
for f in $MOD; do mkdir -p $O/mod/$(dirname $f); M=; [ $f = main.cpp ] && M=-Dmain=flye_modules_main; echo "$CXX $CXXF $M -c src/$f -o $O/mod/${f%.cpp}.o"; done
} | par
rm -f $O/libmm.a; $AR rcs $O/libmm.a $O/mm/*.o
WRAP="-Wl,--wrap=fopen,--wrap=fopen64,--wrap=gzopen,--wrap=rand,--wrap=srand"
$CXX -O2 -c win/modules_main.cpp -o $O/modules_main.o
$CC $O/mm_main.o $O/libmm.a $O/main.o $O/compat.o $LD $LIBS -o $B/flye-minimap2.exe
$CC $O/sam/*.o $O/hts/*.o $O/hts/cram/*.o $O/main.o $O/compat.o $LD $LIBS -lws2_32 -o $B/flye-samtools.exe
$CXX $(find $O/mod -name '*.o') $O/modules_main.o $O/libmm.a $O/main.o $O/compat.o $O/wrap.o $WRAP $LD $LIBS -o $B/flye-modules.exe
$STRIP $B/*.exe
ls -l $B
