# Third-party programs

English | [한국어](THIRD_PARTY.ko.md)

The source in `ports/` was changed from the originals to run on Windows and macOS (December 2026). Each folder has the original license file.

| Place | Program | License |
|---|---|---|
| `ports/nextdenovo` | [NextDenovo](https://github.com/Nextomics/NextDenovo) 2.5.2, Nextomics | GPLv3 |
| `ports/nextpolish` | [NextPolish](https://github.com/Nextomics/NextPolish) 1.4.1, Nextomics | GPLv3 |
| `ports/wtdbg2` | [wtdbg2](https://github.com/ruanjue/wtdbg2) 2.5, Jue Ruan | GPLv3 |
| `ports/flye` | [Flye](https://github.com/mikolmogorov/Flye) 2.9.7, Mikhail Kolmogorov | BSD-3-Clause |
| `ports/hifiasm` | [hifiasm](https://github.com/chhylp123/hifiasm) 0.25.0, Haoyu Cheng | MIT |
| `ports/fastp` | [fastp](https://github.com/OpenGene/fastp) 1.4.0, OpenGene | MIT |
| `ports/fastp/third_party` | [ISA-L](https://github.com/intel/isa-l), [libdeflate](https://github.com/ebiggers/libdeflate), [Highway](https://github.com/google/highway) | BSD-3-Clause, MIT, Apache-2.0/BSD-3-Clause |
| `ports/fastp/report` | [plotly.js](https://github.com/plotly/plotly.js) 1.2.0 | MIT |
| `ports/fastqc` | [FastQC](https://github.com/s-andrews/FastQC) 0.13.0, Babraham Bioinformatics | GPLv3 |
| `ports/fastqc/lib` | [htsjdk](https://github.com/samtools/htsjdk), Apache Commons Compress and IO | MIT, Apache-2.0 |
| `ports/genomescope/genomescope` | [GenomeScope 2.0](https://github.com/tbenavi1/genomescope2.0) 2.1, its calculation rewritten in Python | Apache-2.0 |
| `ports/genomescope/kmc` | [KMC](https://github.com/refresh-bio/KMC) 3.2.4 | GPLv3 |
| `ports/racon` | [Racon](https://github.com/isovic/racon) 1.5.0, Robert Vaser and Ivan Sović | MIT |
| `ports/racon/third_party` | spoa, edlib, bioparser, thread_pool | MIT |
| `ports/purge_dups` | [purge_dups](https://github.com/dfguan/purge_dups) 1.2.6, Dengfeng Guan | MIT |
| `ports/ragtag` | [RagTag](https://github.com/malonge/RagTag) 2.1.1, Michael Alonge | MIT |
| `ports/ntjoin` | [ntJoin](https://github.com/BirolLab/ntJoin) 1.1.7, BC Cancer Genome Sciences Centre | GPLv3 |
| `ports/ntjoin/src/btllib` | parts of [btllib](https://github.com/bcgsc/btllib) 1.8.0 | GPLv3 |
| `ports/busco/busco` | [BUSCO](https://gitlab.com/ezlab/busco) 6.1.0, Zdobnov lab | MIT |
| `ports/busco/miniprot` | [miniprot](https://github.com/lh3/miniprot) 0.18, Heng Li | MIT |
| `ports/busco/metaeuk` | [MetaEuk](https://github.com/soedinglab/metaeuk) 7 | GPLv3 |
| `ports/busco/hmmer` | [HMMER](http://hmmer.org) 3.4 | BSD-3-Clause |
| `ports/busco/prodigal` | [Prodigal](https://github.com/hyattpd/Prodigal) 2.6.3 | GPLv3 |
| `ports/busco/augustus` | Changes for [Augustus](https://github.com/Gaius-Augustus/Augustus) 3.6.0, whose source is downloaded for the build. The Windows port comes from [eukgene](https://github.com/macarima/eukgene) | Artistic License 1.0; port MIT |
| `minimap2` inside the programs | [minimap2](https://github.com/lh3/minimap2) 2.17 (modified), 2.22, 2.24, 2.28 | MIT |
| `samtools`, `htslib` inside the programs | [samtools, htslib](https://www.htslib.org) 1.9, 1.21 | MIT/BSD |
| `ports/nextpolish/util/bwa` | [BWA](https://github.com/lh3/bwa) 0.7.17 | GPLv3 |
| `ports/flye/lib` | LEMON, libcuckoo, intervaltree | LICENSE in each folder |
| `macos/include` | [sse2neon](https://github.com/DLTcollab/sse2neon) | MIT |
| `macos/zlib` | [zlib](https://zlib.net) | zlib |

Only in the packages, not in the repository: Python 3.13 (PSF License), PySide6/Qt (LGPLv3), psutil and numpy (BSD), [python-igraph](https://github.com/igraph/python-igraph) 1.0.0 (GPLv2 or later) and texttable (MIT) for ntJoin, OpenJDK 21 (GPLv2 + Classpath Exception). With BUSCO: `makeblastdb` and `tblastn` of [NCBI BLAST+](https://blast.ncbi.nlm.nih.gov) 2.17.0 (public domain), pandas, Biopython, requests and their dependencies (BSD, MIT, Apache-2.0, MPL-2.0), on Windows `sh.exe` of [busybox-w32](https://github.com/rmyorston/busybox-w32) (GPLv2, source in `source/`), on the Mac SEPP and pplacer (GPLv3), DendroPy (BSD) and GSL (GPLv3) from bioconda and conda-forge.
Differences from the originals are described in `ports/*/win/README.md`, `ports/wtdbg2/README-windows.md` and [docs/porting-notes.md](docs/porting-notes.md).
