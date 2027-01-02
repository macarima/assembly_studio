#!/bin/bash
# install_engines.sh ENGINES JMODS: puts what hifiasm, fastp, FastQC, GenomeScope, Racon, purge_dups, RagTag and ntJoin need at run time, except the programs in bin/,
# into ENGINES; called by windows/package.sh and macos/install_engines.sh. JMODS: see ports/fastqc/build.sh
set -e
S=$(cd "$(dirname "$0")/.." && pwd); E=$1
mkdir -p "$E"/{common,hifiasm,fastp/licenses,fastqc,genomescope/licenses,{racon,purge_dups,ragtag,ntjoin}/licenses}
cp "$S/common/"{steps,scaffold}.py "$E/common/"
cp -r "$S/fastp/"{run_fastp.py,report,LICENSE} "$E/fastp/"
T=$S/fastp/third_party; cp "$T/isa-l/LICENSE" "$E/fastp/licenses/isa-l.txt"; cp "$T/libdeflate/COPYING" "$E/fastp/licenses/libdeflate.txt"; cp "$T/highway/LICENSE" "$E/fastp/licenses/highway.txt"
cp -r "$S/genomescope/"{run_genomescope.py,genomescope} "$E/genomescope/"
cp "$S/genomescope/LICENSE" "$E/genomescope/licenses/GenomeScope.txt"; cp "$S/genomescope/kmc/LICENSE" "$E/genomescope/licenses/KMC.txt"
cp "$S/hifiasm/"{run_hifiasm.py,LICENSE} "$E/hifiasm/"
cp "$S/racon/"{run_racon.py,LICENSE} "$E/racon/"
for l in bioparser edlib spoa thread_pool; do cp "$S/racon/third_party/$l/LICENSE" "$E/racon/licenses/$l.txt"; done
cp "$S/wtdbg2/third_party/minimap2/LICENSE.txt" "$E/racon/licenses/minimap2.txt"
cp "$S/purge_dups/"{run_purge_dups.py,report.py,LICENSE} "$E/purge_dups/"
cp "$S/wtdbg2/third_party/minimap2/LICENSE.txt" "$E/purge_dups/licenses/minimap2.txt"
cp -r "$S/ragtag/"{run_ragtag.py,ragtag,LICENSE} "$E/ragtag/"
cp "$S/nextpolish/util/samtools/LICENSE" "$E/ragtag/licenses/samtools.txt"; cp "$S/nextpolish/lib/htslib/LICENSE" "$E/ragtag/licenses/htslib.txt"
cp -r "$S/ntjoin/"{run_ntjoin.py,ntjoin,LICENSE} "$E/ntjoin/"; cp "$S/ntjoin/src/btllib/LICENSE" "$E/ntjoin/licenses/btllib.txt"
for t in ragtag ntjoin; do cp "$S/wtdbg2/third_party/minimap2/LICENSE.txt" "$E/$t/licenses/minimap2.txt"; done
bash "$S/fastqc/build.sh" "$E/fastqc" "$2"
find "$E" -name __pycache__ -prune -exec rm -rf {} +
