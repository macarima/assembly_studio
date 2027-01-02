# 포함된 다른 프로그램

[English](THIRD_PARTY.md) | 한국어

`ports/`의 소스는 원본을 Windows와 macOS에서 돌도록 고친 것입니다 (2026년 12월). 각 폴더에 원래 라이선스 파일이 있습니다.

| 위치 | 프로그램 | 라이선스 |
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
| `ports/fastqc/lib` | [htsjdk](https://github.com/samtools/htsjdk), Apache Commons Compress와 IO | MIT, Apache-2.0 |
| `ports/genomescope/genomescope` | [GenomeScope 2.0](https://github.com/tbenavi1/genomescope2.0) 2.1의 계산을 Python으로 옮긴 것 | Apache-2.0 |
| `ports/genomescope/kmc` | [KMC](https://github.com/refresh-bio/KMC) 3.2.4 | GPLv3 |
| `ports/racon` | [Racon](https://github.com/isovic/racon) 1.5.0, Robert Vaser와 Ivan Sović | MIT |
| `ports/racon/third_party` | spoa, edlib, bioparser, thread_pool | MIT |
| `ports/purge_dups` | [purge_dups](https://github.com/dfguan/purge_dups) 1.2.6, Dengfeng Guan | MIT |
| `ports/ragtag` | [RagTag](https://github.com/malonge/RagTag) 2.1.1, Michael Alonge | MIT |
| `ports/ntjoin` | [ntJoin](https://github.com/BirolLab/ntJoin) 1.1.7, BC Cancer Genome Sciences Centre | GPLv3 |
| `ports/ntjoin/src/btllib` | [btllib](https://github.com/bcgsc/btllib) 1.8.0의 일부 | GPLv3 |
| `ports/busco/busco` | [BUSCO](https://gitlab.com/ezlab/busco) 6.1.0, Zdobnov 연구실 | MIT |
| `ports/busco/miniprot` | [miniprot](https://github.com/lh3/miniprot) 0.18, Heng Li | MIT |
| `ports/busco/metaeuk` | [MetaEuk](https://github.com/soedinglab/metaeuk) 7 | GPLv3 |
| `ports/busco/hmmer` | [HMMER](http://hmmer.org) 3.4 | BSD-3-Clause |
| `ports/busco/prodigal` | [Prodigal](https://github.com/hyattpd/Prodigal) 2.6.3 | GPLv3 |
| `ports/busco/augustus` | [Augustus](https://github.com/Gaius-Augustus/Augustus) 3.6.0에서 고친 부분. 원본 소스는 빌드할 때 내려받습니다. Windows 포팅은 [eukgene](https://github.com/macarima/eukgene)에서 가져왔습니다 | Artistic License 1.0, 포팅 부분은 MIT |
| 각 프로그램 안의 `minimap2` | [minimap2](https://github.com/lh3/minimap2) 2.17(수정판), 2.22, 2.24, 2.28 | MIT |
| 각 프로그램 안의 `samtools`, `htslib` | [samtools, htslib](https://www.htslib.org) 1.9, 1.21 | MIT/BSD |
| `ports/nextpolish/util/bwa` | [BWA](https://github.com/lh3/bwa) 0.7.17 | GPLv3 |
| `ports/flye/lib` | LEMON, libcuckoo, intervaltree | 각 폴더의 LICENSE |
| `macos/include` | [sse2neon](https://github.com/DLTcollab/sse2neon) | MIT |
| `macos/zlib` | [zlib](https://zlib.net) | zlib |

저장소에는 없고 배포 파일에만 들어가는 것: Python 3.13 (PSF License), PySide6/Qt (LGPLv3), psutil과 numpy (BSD), ntJoin용 [python-igraph](https://github.com/igraph/python-igraph) 1.0.0 (GPLv2 이상)과 texttable (MIT), OpenJDK 21 (GPLv2 + Classpath Exception). BUSCO와 함께: [NCBI BLAST+](https://blast.ncbi.nlm.nih.gov) 2.17.0의 `makeblastdb`와 `tblastn` (public domain), pandas, Biopython, requests와 거기에 딸린 것 (BSD, MIT, Apache-2.0, MPL-2.0), Windows에는 [busybox-w32](https://github.com/rmyorston/busybox-w32)의 `sh.exe` (GPLv2, 소스는 `source/`에 있음), Mac에는 bioconda와 conda-forge의 SEPP와 pplacer (GPLv3), DendroPy (BSD), GSL (GPLv3).
원본과 달라진 점은 `ports/*/win/README.md`, `ports/wtdbg2/README-windows.md`, [docs/porting-notes.ko.md](docs/porting-notes.ko.md)에 있습니다.
