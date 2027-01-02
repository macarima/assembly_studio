#!/bin/bash
# build.sh TARGET OUT [TOOL...]: builds the engines from ports/{nextdenovo,nextpolish,wtdbg2,flye,hifiasm,fastp,racon,genomescope,purge_dups,ragtag,ntjoin,busco} into OUT/<tool>/{bin,lib}
#   TARGET: macos-arm64, macos-x64 (cross-compiled, needs: pip install ziglang),
#           linux-arm64 (same code and compiler for tests under qemu), linux-x64-zig (same code and compiler as macos-x64),
#           linux-x64 (gcc, reference)
#   X86CPU: processor for the x64 targets of zig (default x86_64_v2 = up to SSE4.2 and popcnt, no AVX: the 2013 Mac Pro has no AVX2, Rosetta may lack AVX)
set -eo pipefail; CLANG=
T=$1; T0=$1; mkdir -p "$2"; OUT=$(cd "$2" && pwd); shift 2; TOOLS=${*:-zlib nextdenovo nextpolish wtdbg2 flye hifiasm fastp racon genomescope purge_dups ragtag ntjoin}
M=$(cd "$(dirname "$0")" && pwd); S=$(dirname "$M")/ports; ZIG="python3 -m ziglang"
case $T in
macos-arm64) CC="$ZIG cc -target aarch64-macos.12.0 -mcpu=apple_m1"; CXX="${CC/ cc / c++ }"; AR="$ZIG ar"; ARM=1; SH="-dynamiclib";;
linux-arm64) CC="$ZIG cc -target aarch64-linux-gnu.2.36"; CXX="${CC/ cc / c++ }"; AR="$ZIG ar"; ARM=1; SH="-shared -fPIC";;
macos-x64) CC="$ZIG cc -target x86_64-macos.12.0 -mcpu=${X86CPU:-x86_64_v2}"; CXX="${CC/ cc / c++ }"; AR="$ZIG ar"; ARM=; CLANG=1; SH="-dynamiclib";;
linux-x64-zig) CC="$ZIG cc -target x86_64-linux-gnu.2.31 -mcpu=${X86CPU:-x86_64_v2}"; CXX="${CC/ cc / c++ }"; AR="$ZIG ar"; ARM=; CLANG=1; SH="-shared -fPIC";;
linux-x64) CC="gcc"; CXX="g++"; AR=ar; ARM=; SH="-shared";;
*) echo "unknown target $T"; exit 1;;
esac
# -UNDEBUG: zig sets NDEBUG when optimizing, but the engines do real work inside assert()
DEF="-UNDEBUG -D_FILE_OFFSET_BITS=64 -D_GNU_SOURCE -D_DARWIN_C_SOURCE -fsigned-char -ffp-contract=off -fPIC -include $M/mac_compat.h -I$M/zlib"
if [ $ARM ]; then DEF="$DEF -fno-sanitize=undefined -fms-volatile -I$M/include"; SIMD="-D__SSE2__ -D__SSE4_1__"; BLK=-fblocks
elif [ $CLANG ]; then DEF="$DEF -fno-sanitize=undefined -fms-volatile"; SIMD=; BLK=-fblocks
else SIMD="-msse4.2 -mpopcnt"; BLK=; fi
W="-w"; LD="-s -lm -lpthread"
O=$OUT/obj; mkdir -p "$O"; rm -f "$O/failed"
# reads "SRC OBJ flags..." lines
par() { xargs -P "$(nproc)" -d '\n' -I{} bash -c '{} || { echo "FAILED: {}" >&2; exit 255; }'; }
c() { local d=$1 f; shift; mkdir -p "$O/$d"; for f in $SRCS; do echo "$CC -O2 $W $DEF $* -c $f -o $O/$d/$(echo ${f%.c} | tr / _).o"; done; }
exe() { local o=$1; shift; mkdir -p "$(dirname "$OUT/$o")"; echo "$CC -O3 $W $DEF -Dmain=nd_real_main $* $O/main.o $O/compat.o $O/libz.a $LD -o $OUT/$o"; }
dll() { local o=$1; shift; mkdir -p "$(dirname "$OUT/$o")"; echo "$CC -O3 $W $DEF $SH $* $O/compat.o $O/libz.a $LD -o $OUT/$o"; }
lib() { rm -f "$O/$1.a"; $AR rcs "$O/$1.a" "$O/$1"/*.o; }
pre() { local p=$1 f; shift; for f in "$@"; do echo "$p/$f.c"; done; }

HTS19="kfunc knetfile kstring bcf_sr_sort bgzf errmod faidx hfile hfile_net hts hts_os md5 multipart probaln realn regidx sam synced_bcf_reader vcf_sweep tbx textutils thread_pool vcf vcfutils cram/cram_codecs cram/cram_decode cram/cram_encode cram/cram_external cram/cram_index cram/cram_io cram/cram_samtools cram/cram_stats cram/files cram/mFILE cram/open_trace_file cram/pooled_alloc cram/rANS_static cram/sam_header cram/string_alloc"
mkdir -p "$O/inc19" "$O/inc121" "$O/incst"
printf '#define %s 1\n' HAVE_FSEEKO HAVE_GMTIME_R HAVE_INTTYPES_H HAVE_LIBZ HAVE_STDINT_H HAVE_DRAND48 HAVE_GETPAGESIZE HAVE_MMAP HAVE_UNISTD_H > "$O/inc19/config.h"
printf '#define HTS_VERSION "1.9"\n#define SAMTOOLS_VERSION "1.9"\n' > "$O/inc19/version.h"
MMK="ksw2_ll_sse ksw2_extz2_sse ksw2_extd2_sse ksw2_exts2_sse"

b_zlib() {
	cd "$M/zlib"
	SRCS=$(ls *.c); c libz -DHAVE_UNISTD_H -I. | par; lib libz
	$CC -O2 -DND_MAC_COMPAT_IMPL $DEF -c "$M/mac_compat.c" -o "$O/compat.o"
	$CC -O2 $DEF -c "$M/mac_main.c" -o "$O/main.o"
	$CC -O2 $DEF -DND_MAIN=flye_real_main -c "$M/mac_main.c" -o "$O/main_flye.o"
}
b_nextdenovo() {
	cd "$S/nextdenovo"; local L=nextdenovo
	{ SRCS=$(pre lib/htslib $HTS19); c nd_hts -I$O/inc19 -Ilib/htslib
	SRCS=$(pre minimap2 kthread kalloc misc bseq sketch sdust options index chain align hit map format pe esterr splitidx main $MMK); c nd_mm $SIMD -DHAVE_KALLOC -Iminimap2 -Dmain=nd_real_main
	SRCS=$(pre util/ng asg ctg edge kit main node opt out); c nd_ng -O3 -DGENOME_SIZE=0 -Dmain=nd_real_main -Iutil/ng; } | par
	lib nd_hts
	{ exe $L/bin/minimap2-nd "$O/nd_mm/*.o" lib/ovl.c lib/bseq.c lib/align.c
	exe $L/bin/nextgraph "$O/nd_ng/*.o" lib/bseq.c lib/index.c lib/ovl.c
	exe $L/bin/seq_dump util/seq_dump.c lib/bseq.c
	exe $L/bin/seq_stat util/seq_stat.c
	exe $L/bin/seq_bit util/seq_bit.c lib/bseq.c
	exe $L/bin/ovl_cvt util/ovl_cvt.c lib/ovl.c
	exe $L/bin/ovl_sort util/ovl_sort.c util/thpool.c lib/ovl.c
	exe $L/bin/bam_sort -Ilib/htslib util/bam_sort.c lib/bsort.c $O/nd_hts.a
	dll $L/lib/nextcorrect.so lib/align.c lib/dag.c lib/nextcorrect.c
	dll $L/lib/ovlseq.so -Dmain=nd_unused_main lib/ovlseq.c lib/bseq.c lib/ovl.c lib/index.c
	dll $L/lib/ckit.so lib/kit.c lib/bseq.c
	dll $L/lib/ctg_cns.so -DLGS_CORRECT -Ilib/htslib lib/bseq.c lib/align.c lib/bsort.c lib/dag.c lib/ctg_cns.c $O/nd_hts.a; } | par
}
b_nextpolish() {
	cd "$S/nextpolish"; local L=nextpolish
	{ SRCS=$(pre lib/htslib $HTS19); c np_hts -I$O/inc19 -Ilib/htslib
	SRCS="$(pre util/samtools bam_aux bam bam_import sam sam_header bam_plbuf bam_index bam_plcmd sam_view bam_cat bam_md bam_reheader bam_sort bedidx bam_rmdup bam_rmdupse bam_mate bam_stat bam_color bamtk bam2bcf bam2bcf_indel sample cut_target phase bam2depth padding bedcov bamshuf faidx dict stats stats_isize bam_flags bam_lpileup bam_quickcheck bam_addrprg bam_markdup tmp_file sam_opts sam_utils lz4/lz4) $M/samtools_stub.c"; c np_sam -I$O/inc19 -Iutil/samtools -Iutil/samtools/lz4 -Ilib/htslib -Dmain=nd_real_main
	SRCS=$(pre util/minimap2 kthread kalloc misc bseq sketch sdust options index lchain align hit seed map format pe esterr splitidx main $MMK); c np_mm $SIMD -DHAVE_KALLOC -Iutil/minimap2 -Dmain=nd_real_main
	SRCS=$(pre util/bwa utils kthread kstring ksw bwt bntseq bwa bwamem bwamem_pair bwamem_extra malloc_wrap QSufSort bwt_gen rope rle is bwtindex bwase bwaseqio bwtgap bwtaln bamlite bwape kopen pemerge maxk bwtsw2_core bwtsw2_main bwtsw2_aux bwt_lite bwtsw2_chain fastmap bwtsw2_pair bwashm main); c np_bwa $SIMD -DHAVE_PTHREAD -DUSE_MALLOC_WRAPPERS -Dmain=nd_real_main; } | par
	lib np_hts
	{ exe $L/bin/minimap2 "$O/np_mm/*.o"
	exe $L/bin/bwa "$O/np_bwa/*.o"
	exe $L/bin/samtools "$O/np_sam/*.o" $O/np_hts.a
	exe $L/bin/seq_split util/seq_split.c util/thpool.c
	exe $L/bin/seq_count util/seq_count.c
	dll $L/lib/nextpolish1.so -Dmain=nd_unused_main -Ilib -Ilib/htslib $(pre lib main snpvalid snpphase kmercount lgspolish scorechain contig base seqlist config) $O/np_hts.a
	dll $L/lib/nextpolish2.so -DLGS_CORRECT -Ilib -Ilib/htslib lib/bseq.c lib/align.c lib/bsort.c lib/dag.c lib/ctg_cns.c $O/np_hts.a
	dll $L/lib/calgs.so lib/calgs.c; } | par
}
b_wtdbg2() {
	cd "$S/wtdbg2"; local L=wtdbg2 P=third_party f
	printf '#define %s 1\n' HAVE_FSEEKO HAVE_GMTIME_R HAVE_LIBZ HAVE_DRAND48 HAVE_GETPAGESIZE HAVE_MMAP HAVE_ATTRIBUTE_CONSTRUCTOR > "$O/inc121/config.h"
	echo '#define HTS_VERSION_TEXT "1.21"' > "$O/inc121/version.h"; echo '#define HTSCODECS_VERSION_TEXT "1.6.1"' > $P/htslib/htscodecs/htscodecs/version.h
	for f in CC CPPFLAGS CFLAGS LDFLAGS LIBS; do echo "#define HTS_$f \"\""; done > "$O/inc121/config_vars.h"
	echo '#define SAMTOOLS_VERSION "1.21"' > "$O/incst/version.h"; : > "$O/incst/config.h"
	{ SRCS="$(pre $P/htslib kfunc kstring bcf_sr_sort bgzf errmod faidx header hfile hts hts_expr hts_os md5 multipart probaln realn regidx region sam sam_mods simd synced_bcf_reader vcf_sweep tbx textutils thread_pool vcf vcfutils) $(ls $P/htslib/cram/*.c $P/htslib/htscodecs/htscodecs/*.c | grep -vE '_(avx2|avx512|sse4)\.c$')"
	c wt_hts -I$O/inc121 -I$P/htslib -I$P/htslib/htscodecs
	SRCS="$(ls $P/samtools/*.c) $P/samtools/lz4/lz4.c win/samtools_main.c"; c wt_sam -Dmain=nd_real_main -I$O/incst -I$P/htslib -I$P/samtools -I$P/samtools/lz4
	SRCS=$(for f in kthread kalloc misc bseq sketch sdust options index lchain align hit seed jump map format pe esterr splitidx main $MMK; do ls $P/minimap2/$f.c 2>/dev/null || true; done); c wt_mm $SIMD -DHAVE_KALLOC -I$P/minimap2 -Dmain=nd_real_main; } | par
	lib wt_hts
	{ for f in wtdbg2:wtdbg.c kbm2:kbm.c wtpoa-cns:wtpoa-cns.c; do exe $L/bin/${f%:*} $SIMD $BLK -DVERSION=2.5 -DRELEASE=20190621 ${f#*:} ksw.c; done
	exe $L/bin/minimap2 "$O/wt_mm/*.o"
	exe $L/bin/samtools "$O/wt_sam/*.o" $O/wt_hts.a; } | par
}
b_flye() {
	cd "$S/flye"; local L=$OUT/flye/bin ST=lib/samtools-1.9 f; mkdir -p "$L"
	{ SRCS=$(pre $ST/htslib-1.9 $HTS19); c fl_hts -I$O/inc19 -I$ST/htslib-1.9
	SRCS="$(pre $ST bam_index sam_view bam_sort bam2depth bedidx sam_opts sam_utils bam bam_aux sam sam_header bam_import bam_plbuf) win/samtools_main.c"; c fl_sam -Dmain=flye_real_main -I$O/inc19 -I$ST -I$ST/htslib-1.9
	SRCS=$(pre lib/minimap2 kthread kalloc misc bseq sketch sdust options index lchain align hit seed map format pe esterr splitidx $MMK); c fl_mm $SIMD -DHAVE_KALLOC -Ilib/minimap2
	SRCS=lib/minimap2/main.c; c fl_mmmain $SIMD -DHAVE_KALLOC -Ilib/minimap2 -Dmain=flye_real_main
	mkdir -p "$O/fl_mod"
	for f in $(cd src && ls */*.cpp main.cpp); do echo "$CXX -std=c++11 -O3 $W $DEF -DNDEBUG -Dmain=flye_modules_main -Ilib/libcuckoo -Ilib/interval_tree -Ilib/lemon -Ilib/minimap2 -c src/$f -o $O/fl_mod/$(echo ${f%.cpp} | tr / _).o"; done
	echo "$CXX -O2 -c win/modules_main.cpp -o $O/fl_mod/entry.o"; } | par
	lib fl_mm
	$CC $O/fl_mmmain/*.o $O/fl_mm.a $O/main_flye.o $O/compat.o $O/libz.a $LD -o $L/flye-minimap2
	$CC $O/fl_sam/*.o $O/fl_hts/*.o $O/main_flye.o $O/compat.o $O/libz.a $LD -o $L/flye-samtools
	$CXX $O/fl_mod/*.o $O/fl_mm.a $O/main_flye.o $O/compat.o $O/libz.a $LD -o $L/flye-modules
}
# C++ programs, whose own main() is compiled as tool_main: link_cxx OUT OBJDIR
link_cxx() { mkdir -p "$(dirname "$OUT/$1")"; $CXX $(ls $O/$2/*.o) $O/main.o $O/compat.o $O/libz.a $LD -o "$OUT/$1"; }
entry() { echo "int tool_main(int, char **); extern \"C\" int nd_real_main(int c, char **v) { return tool_main(c, v); }" > "$O/entry.cpp"; $CXX -O2 -c "$O/entry.cpp" -o "$O/$1/entry.o"; }
b_fastp() {
	cd "$S/fastp"; local T=third_party f m I X="$CXX -std=c++17 -O3 $W $DEF"; mkdir -p "$O/fp"
	I="-I$T/isa-l/include -I$T/isa-l/include/isa-l -I$T/libdeflate -I$T/highway -I."
	{ SRCS=$(find $T/libdeflate/lib -name '*.c'); c fp $I
	SRCS="$T/isa-l/igzip/igzip_inflate.c $T/isa-l/igzip/hufftables_c.c $T/isa-l/dispatch.c"; c fp $I
	if [ $ARM ]; then echo "$CC $DEF -D__ASSEMBLY__ $I -I$T/isa-l/igzip -I$T/isa-l/igzip/aarch64 -c $T/isa-l/igzip/aarch64/igzip_decode_huffman_code_block_aarch64.S -o $O/fp/decode.o" | sed "s/-include [^ ]*//"
	else for f in igzip_decode_block_stateless_01 igzip_decode_block_stateless_04 rfc1951_lookup; do echo "nasm -f $([[ $T0 = macos* ]] && echo macho64 --gprefix _ || echo elf64) -I $T/isa-l/include/ -I $T/isa-l/igzip/ $T/isa-l/igzip/$f.asm -o $O/fp/$f.o"; done; fi
	for f in $T/highway/hwy/*.cc src/*.cpp; do m=; [ $f = src/main.cpp ] && m=-Dmain=tool_main; echo "$X $I $m -c $f -o $O/fp/$(basename ${f%.c*}).cc.o"; done; } | par
	entry fp; link_cxx fastp/bin/fastp fp
}
b_racon() {
	cd "$S/racon"; local T=third_party f m X SSE= A=$O/rc/a; mkdir -p "$O/rc"
	[ $ARM ] && SSE=$SIMD; [ "$T0" = linux-x64 ] && SSE=-msse4.1
	X="$CXX -std=c++14 -O3 $W $DEF -DNDEBUG $([ $ARM ] || echo -DSPOA_GENERATE_DISPATCH) -DVERSION='\"1.5.0\"' -I$T/spoa/include -I$T/edlib -I$T/bioparser/include -I$T/thread_pool/include"
	{ for f in src/{logger,overlap,polisher,sequence,window,main}.cpp $T/edlib/edlib.cpp $T/spoa/src/{alignment_engine,graph,sisd_alignment_engine,simd_alignment_engine_dispatcher,simd_alignment_engine_dispatch}.cpp; do m=; [ $f = src/main.cpp ] && m=-Dmain=tool_main; echo "$X $SSE $m -c $f -o $O/rc/$(basename $f .cpp).o"; done
	# the copy for AVX2 is linked last: the linker keeps the first copy of shared inline functions, and that has to run without AVX2
	[ $ARM ] || echo "$(echo "$X" | sed 's/-mcpu=[^ ]*/-mcpu=x86_64_v3/') $([ $CLANG ] || echo -mavx2) -c $T/spoa/src/simd_alignment_engine_dispatch.cpp -o $O/rc/z_avx2.o"; } | par
	entry rc; link_cxx racon/bin/racon rc
	[ -f "$OUT/wtdbg2/bin/minimap2" ] && cp "$OUT/wtdbg2/bin/minimap2" "$OUT/racon/bin/" || echo "build wtdbg2 first: Racon uses its minimap2" >&2
}
b_genomescope() {
	cd "$S/genomescope/kmc"; local f v X="$CXX -std=c++14 -O3 $W $DEF -DMAX_K=32 -include cstring -include string -I."; mkdir -p "$O"/{gs,gh}
	{ for f in mem_disk_file rev_byte bkb_writer cpu_info bkb_reader fastq_reader timer develop kb_completer kb_storer kmer splitter kb_collector kmc_runner kff_writer; do echo "$X -c kmc_core/$f.cpp -o $O/gs/$f.o"; done
	if [ $ARM ]; then echo "$X -c kmc_core/raduls_neon.cpp -o $O/gs/raduls_neon.o"
	else for f in sse2:x86_64 sse41:x86_64_v2 avx:x86_64_v2+avx avx2:x86_64_v3; do
		v=$(echo ${f%:*} | sed 's/sse41/sse4.1/'); echo "$(echo "$X" | sed "s/-mcpu=[^ ]*/-mcpu=${f#*:}/") $([ $CLANG ] || echo -m$v) -c kmc_core/raduls_${f%:*}.cpp -o $O/gs/z_raduls_${f%:*}.o"; done; fi
	for f in mmer kmc_file kmer_api; do echo "$X -c kmc_api/$f.cpp -o $O/gh/$f.o"; done
	echo "$X -Dmain=tool_main -c kmc_CLI/kmc.cpp -o $O/gs/kmc.o"
	echo "$X -Dmain=tool_main -c kmc_histogram.cpp -o $O/gh/kmc_histogram.o"; } | par
	cp "$O"/gh/{mmer,kmc_file,kmer_api}.o "$O/gs/"
	entry gs; entry gh; link_cxx genomescope/bin/kmc gs; link_cxx genomescope/bin/kmc_histogram gh
}
b_hifiasm() {
	cd "$S/hifiasm"; local f m; mkdir -p "$O/hi"; rm -f "$O"/hi/*.o
	{ for f in port.cpp $(ls -S src/*.cpp); do m=; case $f in port.cpp) m=-DHF_PORT_IMPL;; src/main.cpp) m=-Dmain=tool_main;; esac; echo "$CXX -O3 $W $DEF $SIMD -include port.h $m -c $f -o $O/hi/$(basename $f .cpp).cpp.o"; done
	echo "$CC -O3 $W $DEF $SIMD -c src/ksw2_extz2_sse.c -o $O/hi/ksw2.o"; } | par
	entry hi; link_cxx hifiasm/bin/hifiasm hi
}
b_purge_dups() {
	cd "$S/purge_dups"; local PROGRAMS e src; . ./programs.sh
	while read -r e src; do exe purge_dups/bin/$e -O2 -DDEBUG $src; done <<< "$PROGRAMS" | par
	[ -f "$OUT/wtdbg2/bin/minimap2" ] && cp "$OUT/wtdbg2/bin/minimap2" "$OUT/purge_dups/bin/" || echo "build wtdbg2 first: purge_dups uses its minimap2" >&2
}
b_ragtag() {
	mkdir -p "$OUT/ragtag/bin"
	[ -f "$OUT/wtdbg2/bin/minimap2" ] && [ -f "$OUT/nextpolish/bin/samtools" ] && cp "$OUT/wtdbg2/bin/minimap2" "$OUT/nextpolish/bin/samtools" "$OUT/ragtag/bin/" || echo "build wtdbg2 and nextpolish first: RagTag uses their minimap2 and samtools" >&2
}
b_ntjoin() {
	cd "$S/ntjoin"; mkdir -p "$O/nj"
	$CXX -std=c++17 -O3 $W $DEF -Isrc -Dmain=tool_main -c src/indexlr.cpp -o "$O/nj/indexlr.o"
	entry nj; link_cxx ntjoin/bin/indexlr nj
	[ -f "$OUT/wtdbg2/bin/minimap2" ] && cp "$OUT/wtdbg2/bin/minimap2" "$OUT/ntjoin/bin/" || echo "build wtdbg2 first: ntJoin uses its minimap2" >&2
}
# only bbstats, augustus and etraining; ports/busco/mac/README.md says where the other programs of BUSCO come from
b_busco() {
	local B=$S/busco A=$S/busco/build/src/augustus f m X; mkdir -p "$O"/{ba,bt} "$OUT/busco/bin"
	bash "$B/fetch.sh" "$B/build/src" augustus
	rm -rf "$O/augustus"; mkdir "$O/augustus"; git -C "$A" archive HEAD src include | tar x -C "$O/augustus"
	(cd "$O/augustus" && patch -s -p1 < "$B/augustus/augustus.patch")
	# the random numbers and the stable sort of Linux: Augustus takes samples, and its results depend on them
	X="$CXX -std=c++11 -O3 $W -UNDEBUG -ffp-contract=off -fsigned-char $([ "$T0" = linux-x64 ] || echo -fno-sanitize=undefined) -include $B/augustus/glibc_rand.h -I$O/augustus/include"
	{ for f in genbank properties pp_profile pp_hitseq pp_scoring statemodel namgene types gene evaluation motif geneticcode hints extrinsicinfo projectio intronmodel exonmodel igenicmodel utrmodel merkmal vitmatrix lldouble mea graph meaPath exoncand randseqaccess fasta ncmodel; do echo "$X -c $O/augustus/src/$f.cc -o $O/ba/$f.o"; done
	for f in dummy commontrain igenictrain introntrain exontrain utrtrain augustus etraining; do echo "$X -c $O/augustus/src/$f.cc -o $O/bt/$f.o"; done
	echo "$CC -O2 $W -UNDEBUG -c $B/augustus/stable_qsort.c -o $O/ba/stable_qsort.o"; } | par
	cd "$O/augustus/src"  # the order of the objects matters, see lldouble.hh
	m=$(sed -n '/^OBJS/,/^DUMOBJS/p' Makefile | tr '\\' ' ' | grep -o '[A-Za-z_]*\.o' | grep -v dummy | sed "s|^|$O/ba/|")
	$CXX "$O/bt/augustus.o" $m "$O/bt/dummy.o" "$O/ba/stable_qsort.o" $LD -o "$OUT/busco/bin/augustus"
	$CXX "$O/bt/etraining.o" "$O"/bt/{commontrain,igenictrain,introntrain,exontrain,utrtrain}.o $m "$O/ba/stable_qsort.o" $LD -o "$OUT/busco/bin/etraining"
	$CC -O2 $W -DHAVE_UNISTD_H -I"$M/zlib" "$B/win/bbstats.c" "$O/compat.o" "$O/libz.a" $LD -o "$OUT/busco/bin/bbstats"
}
for t in $TOOLS; do echo "== $t"; b_$t; done
