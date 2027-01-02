#!/bin/bash
# install_engines.sh BUILD DEST JMODS: copy what the engines need at run time to DEST/engines and DEST/examples
#   BUILD: the output folder of build.sh; JMODS: jmods folder of a JDK 21 for the Mac, see ports/fastqc/build.sh
set -e
S=$(cd "$(dirname "$0")/../ports" && pwd); B=$(cd "$1" && pwd); E=$2/engines; X=$2/examples
for t in nextdenovo nextpolish; do
	mkdir -p "$E/$t/lib/paralleltask" "$X/$t"
	cp -r "$B/$t/bin" "$E/$t/"; cp "$B/$t/lib/"*.so "$S/$t/lib/"*.py "$E/$t/lib/"
	cp "$S/$t/lib/paralleltask/"*.py "$E/$t/lib/paralleltask/"; cp "$S/$t/"{VERSION,LICENSE} "$E/$t/"
done
cp "$S/nextdenovo/nextDenovo" "$E/nextdenovo/nextDenovo.py"; cp "$S/nextpolish/nextPolish" "$E/nextpolish/nextPolish.py"
W=$E/wtdbg2; mkdir -p "$W/licenses"; cp -r "$B/wtdbg2/bin" "$W/"; rm -f "$W/bin/kbm2"; cp "$S/wtdbg2/wtdbg2_run.py" "$W/"
cp "$S/wtdbg2/LICENSE.txt" "$W/licenses/wtdbg2.txt"
cp "$S/wtdbg2/third_party/minimap2/LICENSE.txt" "$W/licenses/minimap2.txt"
for l in samtools htslib; do cp "$S/wtdbg2/third_party/$l/LICENSE" "$W/licenses/$l.txt"; done
F=$E/flye; mkdir -p "$F/licenses"; cp -r "$B/flye/bin" "$F/"; cp -r "$S/flye/flye" "$F/"; rm -rf "$F/flye/tests"
cp "$S/flye/win/run_flye.py" "$S/flye/LICENSE" "$F/"
for l in minimap2/LICENSE.txt samtools-1.9/LICENSE samtools-1.9/htslib-1.9/LICENSE lemon/LICENSE libcuckoo/LICENSE interval_tree/LICENSE; do cp "$S/flye/lib/$l" "$F/licenses/$(echo ${l%/*} | tr / _).txt"; done
mkdir -p "$X/flye" "$X/purge_dups" "$X/scaffolding"
cp "$S/nextdenovo/test_data/reads_test.fa.gz" "$X/nextdenovo/"
cp "$S/nextpolish/test_data/"{lreads.fasta.gz,raw.genome.fasta,sreads.R1.fastq.gz,sreads.R2.fastq.gz} "$X/nextpolish/"
cp "$S/flye/flye/tests/data/ecoli_500kb_reads_hifi.fastq.gz" "$X/flye/"
cp "$S/purge_dups/test_data/"{draft.fasta,reads.fasta.gz} "$X/purge_dups/"
cp "$S/ragtag/test_data/"{draft,reference}.fasta.gz "$X/scaffolding/"
for t in hifiasm fastp genomescope racon purge_dups ragtag ntjoin; do mkdir -p "$E/$t"; cp -r "$B/$t/bin" "$E/$t/"; done
bash "$S/common/install_engines.sh" "$E" "$3"
find "$E" \( -name __pycache__ -o -name '.*.sw?' \) -prune -exec rm -rf {} +
