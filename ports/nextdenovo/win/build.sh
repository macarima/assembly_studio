#!/bin/bash
# Cross-compiles the native Windows engines with mingw-w64 (posix threads).
#   apt install mingw-w64 libz-mingw-w64-dev && win/build.sh
# Output: build/win64/{bin/*.exe,lib/*.dll}
set -eo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD
CC=${CC:-x86_64-w64-mingw32-gcc-posix}
WINDRES=${WINDRES:-x86_64-w64-mingw32-windres}
AR=${AR:-x86_64-w64-mingw32-ar}
STRIP=${STRIP:-x86_64-w64-mingw32-strip}
B=$ROOT/build/win64; O=$ROOT/build/obj
mkdir -p $B/bin $B/lib $O/mm $O/ng $O/hts/cram
DEF="-D__USE_MINGW_ANSI_STDIO=1 -D_FILE_OFFSET_BITS=64 -D_WIN32_WINNT=0x0A00 -D_POSIX_THREAD_SAFE_FUNCTIONS"
W="-Wall -Wno-unused-function -Wno-unknown-pragmas"
INC="-include $ROOT/win/win_compat.h"
# worker threads inherit the reserve; Linux gives them 8 MB
LD="-static -Wl,--stack,16777216 -Wl,--dynamicbase,--nxcompat,--high-entropy-va"
LIBS="-lz -lm -lpthread -lpsapi -lshell32"
par() { xargs -P "$(nproc)" -I{} bash -c '{}'; }
export ROOT CC B O DEF W INC LD LIBS

$CC -O2 $W $DEF -c win/win_compat.c -o $O/compat.o
$CC -O2 $W $DEF -c win/win_main.c -o $O/main.o

# --- htslib (BAM only: no curl, bz2, lzma)
cat > lib/htslib/config.h.win <<'H'
#define HAVE_FSEEKO 1
#define HAVE_GMTIME_R 1
#define HAVE_INTTYPES_H 1
#define HAVE_LIBZ 1
#define HAVE_SETMODE 1
#define HAVE_STDINT_H 1
#define HAVE_CLOSESOCKET 1
H
mkdir -p $O/htsinc; cp lib/htslib/config.h.win $O/htsinc/config.h; echo '#define HTS_VERSION "1.9"' > $O/htsinc/version.h
HTS="kfunc knetfile kstring bcf_sr_sort bgzf errmod faidx hfile hfile_net hts hts_os md5 multipart probaln realn regidx sam synced_bcf_reader vcf_sweep tbx textutils thread_pool vcf vcfutils cram/cram_codecs cram/cram_decode cram/cram_encode cram/cram_external cram/cram_index cram/cram_io cram/cram_samtools cram/cram_stats cram/files cram/mFILE cram/open_trace_file cram/pooled_alloc cram/rANS_static cram/sam_header cram/string_alloc"
for f in $HTS; do echo "$CC -O2 -w $DEF $INC -I$O/htsinc -Ilib/htslib -c lib/htslib/$f.c -o $O/hts/$f.o"; done | par
rm -f $O/libhts.a; $AR rcs $O/libhts.a $O/hts/*.o $O/hts/cram/*.o
HL="$O/libhts.a -lws2_32"

# --- minimap2-nd
MM="kthread kalloc misc bseq sketch sdust options index chain align hit map format pe esterr splitidx"
MC="$CC -O2 $W $DEF $INC -DHAVE_KALLOC -Iminimap2 -c"
{
for f in $MM; do echo "$MC minimap2/$f.c -o $O/mm/$f.o"; done
echo "$MC -Dmain=nd_real_main minimap2/main.c -o $O/mm/main.o"
echo "$MC -msse2 minimap2/ksw2_ll_sse.c -o $O/mm/ksw2_ll_sse.o"
for f in extz2 extd2 exts2; do
	echo "$MC -msse4.1 -DKSW_CPU_DISPATCH minimap2/ksw2_${f}_sse.c -o $O/mm/ksw2_${f}_sse41.o"
	echo "$MC -msse2 -mno-sse4.1 -DKSW_CPU_DISPATCH -DKSW_SSE2_ONLY minimap2/ksw2_${f}_sse.c -o $O/mm/ksw2_${f}_sse2.o"
done
echo "$MC -msse4.1 -DKSW_CPU_DISPATCH minimap2/ksw2_dispatch.c -o $O/mm/ksw2_dispatch.o"
for f in asg ctg edge kit main node opt out; do echo "$CC -O3 $W $DEF $INC -DGENOME_SIZE=0 -Dmain=nd_real_main -Iutil/ng -c util/ng/$f.c -o $O/ng/$f.o"; done
} | par

exe() { local o=$1; shift; echo "$CC -O3 $W $DEF $INC -Dmain=nd_real_main $* $O/main.o $O/compat.o $LD $LIBS -o $B/bin/$o.exe"; }
dll() { local o=$1; shift; echo "$CC -std=gnu99 -O3 $W $DEF $INC -shared -Dmain=nd_unused_main $* $O/compat.o $LD $LIBS -o $B/lib/$o.dll"; }
{
exe minimap2-nd "$O/mm/*.o" -O2 lib/ovl.c lib/bseq.c lib/align.c
exe nextgraph "$O/ng/*.o" lib/bseq.c lib/index.c lib/ovl.c -DGENOME_SIZE=0
exe seq_dump util/seq_dump.c lib/bseq.c
exe seq_stat util/seq_stat.c
exe seq_bit util/seq_bit.c lib/bseq.c
exe ovl_cvt util/ovl_cvt.c lib/ovl.c
exe ovl_sort -std=gnu99 util/ovl_sort.c util/thpool.c lib/ovl.c
exe bam_sort -Ilib/htslib util/bam_sort.c lib/bsort.c "$HL"
dll nextcorrect lib/align.c lib/dag.c lib/nextcorrect.c
dll ovlseq lib/ovlseq.c lib/bseq.c lib/ovl.c lib/index.c
dll ckit lib/kit.c lib/bseq.c
dll ctg_cns -DLGS_CORRECT -Ilib/htslib lib/bseq.c lib/align.c lib/bsort.c lib/dag.c lib/ctg_cns.c "$HL"
} | par
$STRIP $B/bin/*.exe $B/lib/*.dll
ls -l $B/bin $B/lib
