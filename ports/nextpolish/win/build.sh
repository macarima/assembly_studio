#!/bin/bash
# Cross-compiles the native Windows engines with mingw-w64 (posix threads).
#   apt install mingw-w64 libz-mingw-w64-dev && win/build.sh
# Output: build/win64/{bin/*.exe,lib/*.dll}
set -eo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD
CC=${CC:-x86_64-w64-mingw32-gcc-posix}
AR=${AR:-x86_64-w64-mingw32-ar}
STRIP=${STRIP:-x86_64-w64-mingw32-strip}
B=$ROOT/build/win64; O=$ROOT/build/obj
mkdir -p $B/bin $B/lib $O/{mm,bwa,hts/cram,htsinc,sam,saminc}
DEF="-D__USE_MINGW_ANSI_STDIO=1 -D_FILE_OFFSET_BITS=64 -D_WIN32_WINNT=0x0A00 -D_POSIX_THREAD_SAFE_FUNCTIONS"
W="-Wall -Wno-unused-function -Wno-unknown-pragmas"
INC="-include $ROOT/win/win_compat.h"
# worker threads inherit the reserve; Linux gives them 8 MB
LD="-static -Wl,--stack,16777216 -Wl,--dynamicbase,--nxcompat,--high-entropy-va"
LIBS="-lz -lm -lpthread -lpsapi -lshell32"
par() { xargs -P "$(nproc)" -I{} bash -c '{}'; }

$CC -O2 $W $DEF -c win/win_compat.c -o $O/compat.o
$CC -O2 $W $DEF -c win/win_main.c -o $O/main.o

# --- htslib and samtools 1.9 (BAM only: no curl, bz2, lzma; no curses)
cat > $O/htsinc/config.h <<'H'
#define HAVE_FSEEKO 1
#define HAVE_GMTIME_R 1
#define HAVE_INTTYPES_H 1
#define HAVE_LIBZ 1
#define HAVE_SETMODE 1
#define HAVE_STDINT_H 1
#define HAVE_CLOSESOCKET 1
H
cp $O/htsinc/config.h $O/saminc/
echo '#define HTS_VERSION "1.9"' > $O/htsinc/version.h; echo '#define SAMTOOLS_VERSION "1.9"' > $O/saminc/version.h
HTS="kfunc knetfile kstring bcf_sr_sort bgzf errmod faidx hfile hfile_net hts hts_os md5 multipart probaln realn regidx sam synced_bcf_reader vcf_sweep tbx textutils thread_pool vcf vcfutils cram/cram_codecs cram/cram_decode cram/cram_encode cram/cram_external cram/cram_index cram/cram_io cram/cram_samtools cram/cram_stats cram/files cram/mFILE cram/open_trace_file cram/pooled_alloc cram/rANS_static cram/sam_header cram/string_alloc"
SAM="bam_aux bam bam_import sam sam_header bam_plbuf bam_index bam_plcmd sam_view bam_cat bam_md bam_reheader bam_sort bedidx bam_rmdup bam_rmdupse bam_mate bam_stat bam_color bamtk bam2bcf bam2bcf_indel sample cut_target phase bam2depth padding bedcov bamshuf faidx dict stats stats_isize bam_flags bam_lpileup bam_quickcheck bam_addrprg bam_markdup tmp_file sam_opts sam_utils lz4/lz4"
MM="kthread kalloc misc bseq sketch sdust options index lchain align hit seed map format pe esterr splitidx"
BWA="utils kthread kstring ksw bwt bntseq bwa bwamem bwamem_pair bwamem_extra malloc_wrap QSufSort bwt_gen rope rle is bwtindex bwase bwaseqio bwtgap bwtaln bamlite bwape pemerge maxk bwtsw2_core bwtsw2_main bwtsw2_aux bwt_lite bwtsw2_chain fastmap bwtsw2_pair bwa_win"
MC="$CC -O2 $W $DEF $INC -DHAVE_KALLOC -Iutil/minimap2 -c"
BC="$CC -O2 $W -Wno-format $DEF $INC -DHAVE_PTHREAD -DUSE_MALLOC_WRAPPERS -Iwin/include -include win/include/bwa_win.h -c"
{
for f in $HTS; do echo "$CC -O2 -w $DEF $INC -I$O/htsinc -Ilib/htslib -c lib/htslib/$f.c -o $O/hts/$f.o"; done
echo "$CC -O2 $W -c win/samtools_win.c -o $O/sam/samtools_win.o"
for f in $SAM; do echo "$CC -O2 -w $DEF $INC -I$O/saminc -Iutil/samtools -Iutil/samtools/lz4 -Ilib/htslib $([ $f = bamtk ] && echo -Dmain=nd_real_main) -c util/samtools/$f.c -o $O/sam/$(basename $f).o"; done
for f in $MM; do echo "$MC util/minimap2/$f.c -o $O/mm/$f.o"; done
echo "$MC -Dmain=nd_real_main util/minimap2/main.c -o $O/mm/main.o"
echo "$MC -msse2 util/minimap2/ksw2_ll_sse.c -o $O/mm/ksw2_ll_sse.o"
for f in extz2 extd2 exts2; do
	echo "$MC -msse4.1 -DKSW_CPU_DISPATCH util/minimap2/ksw2_${f}_sse.c -o $O/mm/ksw2_${f}_sse41.o"
	echo "$MC -msse2 -mno-sse4.1 -DKSW_CPU_DISPATCH -DKSW_SSE2_ONLY util/minimap2/ksw2_${f}_sse.c -o $O/mm/ksw2_${f}_sse2.o"
done
echo "$MC -msse4.1 -DKSW_CPU_DISPATCH util/minimap2/ksw2_dispatch.c -o $O/mm/ksw2_dispatch.o"
for f in $BWA; do echo "$BC util/bwa/$f.c -o $O/bwa/$f.o"; done
echo "$BC -Dmain=nd_real_main util/bwa/main.c -o $O/bwa/main.o"
} | par
rm -f $O/libhts.a; $AR rcs $O/libhts.a $O/hts/*.o $O/hts/cram/*.o
HL="$O/libhts.a -lws2_32"

exe() { local o=$1; shift; echo "$CC -O3 $W $DEF $INC -Dmain=nd_real_main $* $O/main.o $O/compat.o $LD $LIBS -o $B/bin/$o.exe"; }
dll() { local o=$1; shift; echo "$CC -std=gnu99 -O3 $W $DEF $INC -shared -Dmain=nd_unused_main $* $O/compat.o $LD $LIBS -o $B/lib/$o.dll"; }
NP1=$(printf 'lib/%s.c ' main snpvalid snpphase kmercount lgspolish scorechain contig base seqlist config)
{
exe minimap2 "$O/mm/*.o"
exe bwa "$O/bwa/*.o"
exe samtools "$O/sam/*.o" "$HL"
exe seq_split util/seq_split.c util/thpool.c
exe seq_count util/seq_count.c
dll nextpolish1 -Ilib -Ilib/htslib $NP1 "$HL"
dll nextpolish2 -DLGS_CORRECT -Ilib -Ilib/htslib lib/bseq.c lib/align.c lib/bsort.c lib/dag.c lib/ctg_cns.c "$HL"
dll calgs lib/calgs.c
} | par
$STRIP $B/bin/*.exe $B/lib/*.dll
ls -l $B/bin $B/lib
