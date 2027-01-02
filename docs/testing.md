# Testing

English | [한국어](testing.ko.md)

## Running the examples

These scripts run the examples through the window and report time, peak memory and MD5. Run them with the Python inside the package.

```
runtime\python.exe -X utf8 tests\run_all_windows.py APPFOLDER OUT
AssemblyStudio.app/Contents/Resources/runtime/bin/python3 tests/run_all_macos.py OUT
```

- `tests/guiex.py`: the example of one program
- `tests/handoff.py`: assembles the NextDenovo example, then polishes it in NextPolish, in the folder that the window suggests
- `tests/preprocess.py`: runs the fastp example and uses the buttons to continue in FastQC, GenomeScope and NextPolish
- `tests/purge.py`: polishes the Racon example, continues in purge_dups with the button, and runs it again with other cutoffs
- `tests/scaffold.py`: polishes the Racon example, continues in RagTag with the button, runs the example of RagTag, resumes it with estimated gaps, and continues in ntJoin
- `tests/cfgrun.py`: loading setting files, and saved settings
- `tests/folders.py`: output folders when one tool follows another. Needs no engines, like `language.py`
- `tests/resources.py`: the suggested jobs, threads and memory for several computers, and when a run is stopped for lack of memory. Needs no engines and also runs on Linux.
- `tests/memory_guard.py`: a run stops when memory runs short, and no engine is left running (Windows). The PC only pretends to be short of memory.
- `tests/busco.py`: BUSCO's own test genomes and the hand-over of an assembly. It needs a folder with the datasets `bacteria_odb12.2` and `eukaryota_odb12.2`
- `tests/language.py`: switching between Korean and English, and missing translations. Needs no engines and also runs on Linux: `QT_QPA_PLATFORM=offscreen python3 tests/language.py app`
- `macos/intel-test/`: a test kit to run by hand on a Mac without Claude. The reference MD5 values for a fixed number of threads are in `evaluate.py`.

## Normal results of the examples

| Program | Contigs | Length |
|---|---|---|
| fastp | - | 112,428 reads |
| FastQC | - | 2 files, no failed check |
| GenomeScope | - | genome size 113,446 to 113,609 bp |
| NextDenovo | 1 | about 305 kb |
| NextPolish | 2 | about 111.5 kb |
| wtdbg2 | 1 | about 301 kb |
| Flye | 4 | about 417 kb |
| hifiasm | 1 | 419,332 bp (MD5 `74cf7029`, with any number of threads) |
| Racon | 2 | 111,285 bp (MD5 `20f15920`, with any number of threads) |
| purge_dups | 2 | 250,010 bp (MD5 `0049c617`, with any number of threads) |
| RagTag | 3 scaffolds, 2 contigs | 862,668 bp (MD5 `b82903b1`) |
| ntJoin | 3 scaffolds | 892,175 bp (MD5 `b8cf0ea2`) |

## What was checked in 0.5 (in development)

purge_dups was compared with the original 1.2.6 (commit f14dae1) on Linux, with two simulated diploid assemblies: the example (320 kb, HiFi-like reads) and a yeast genome of 3.84 Mb with 24 planted duplicates (Nanopore-like reads).

- All files were identical to the original's: depth, cutoffs, list of duplicates and both FASTA files, with and without `-e`. Same for the Windows programs under Wine 9 and for a Linux build with the compiler of the macOS version. The programs found all planted duplicates.
- Names of contigs with ":" and "-", and an assembly without duplicates: the original gives wrong coordinates or crashes, this version does not.
- Windows package under Wine 9, in a folder with Korean letters and spaces: the example through the window, and `tests/purge.py`.
- macOS, both processors: the programs compile, but have not been run.
- Not checked: a real Windows PC, a real Mac, real reads of a diploid, larger genomes.

RagTag 2.1.1 and ntJoin 1.1.7 were compared with the originals from bioconda on Linux. The assemblies were real yeast genomes cut into contigs, *S. cerevisiae* SK1 and *S. paradoxus*; the reference was *S. cerevisiae* S288C.

- RagTag `correct` and `scaffold`, with asm5, asm10 and asm20: the AGP, FASTA, confidence and statistics files were identical. The breaks were also identical when Nanopore-like reads check them.
- ntJoin with and without cutting, with one and two references and several values of k and w: scaffolds, path file and AGP were identical. After that one bug was fixed: with trimmed overlaps the gap in the AGP file did not match the FASTA file. The scaffolds are still the same.
- The Windows programs under Wine 9 gave the same scaffolds as Linux for the examples, for *S. cerevisiae* SK1 with two references, and for `correct` with reads. The Linux build with the compiler of the macOS version gave the same results for the examples.
- How much was placed, and how many of the joins are right (contigs next to each other and in the right direction):

| Assembly | Difference from S288C | Program | Placed | Right / wrong joins |
|---|---|---|---|---|
| SK1 | 0.7% | RagTag | 99.0% | 199 / 3 |
| SK1 | 0.7% | ntJoin, "close" | 98.5% | |
| *S. paradoxus* | 11% | RagTag | 99.0 to 99.2% | 196 / 6 to 7 |
| *S. paradoxus* | 11% | ntJoin, "more distant" | 96.7% | 177 / 2 |
| *S. paradoxus* | 11% | ntJoin, "very close" | 75.7% | |

- Memory with a simulated genome of 200 Mb: ntJoin 0.9 GB ("very close") and 2.1 GB ("more distant"), the alignment with minimap2 1.8 GB.
- Windows package under Wine 9, in a folder with Korean letters and spaces: both examples through the window, `tests/scaffold.py` and `tests/language.py`.
- macOS, both processors: `indexlr` of ntJoin compiles, but nothing has been run.
- Not checked: a real Windows PC, a real Mac, genomes larger than 200 Mb.

### hifiasm

hifiasm was compared with the original 0.25.0, built with gcc on Linux. The reads were simulated from parts of the E. coli genome: a diploid of 1.5 Mb (0.8% difference) with HiFi-like and ONT R10-like reads, and a harder one of 1.06 Mb with identical stretches between the two copies, a repeat of 30 kb, Hi-C and ultra-long reads.

- All contigs, graphs, BED files and overlaps were identical to the original's in six modes: HiFi, ONT (`--ont`), HiFi with Hi-C, with ultra-long reads (`--dual-scaf --telo-m`), with both, and `--primary -l0`. Same for the Windows program under Wine 9 and for a Linux build with the compiler of the macOS version. Some `.bin` files hold bytes that were never set; they differ between two runs of the original, too.
- The example and the run with Hi-C: the same with the code for Apple silicon, built for Linux, on an ARM emulator. On a real Mac `long double` has only 64 bits, so the phasing with Hi-C can differ slightly there.
- `-f 0`, `-f 28` and `-f 30` give the same overlaps and contigs.
- Full E. coli HiFi reads (231 Mb of sequence, 4 threads): one circular contig of 4,642,499 bp, in 136 s with 0.62 GB of memory (Wine). Identical to the original on Linux.
- Windows window under Wine 9, in a folder with Korean letters and spaces: the example, and the diploid with Hi-C and ultra-long reads. Resuming with the saved reads, and after a stop while they were being written.

## What was checked in 0.4 (2026-12-30)

BUSCO was compared with the original BUSCO 6.1.0 and its original Perl scripts on Linux. The table of all genes was the same in every case:

| Input | Dataset | Gene finder | Result |
|---|---|---|---|
| Yeast, whole genome | eukaryota_odb12.2 | Augustus | C:96.0%, n:125 |
| Yeast, seven chromosomes | eukaryota_odb12.2 | Augustus | C:28.8%, n:125 |
| `eukaryota.fna` of the examples | eukaryota_odb12.2 | miniprot | C:7.2%, F:0.8%, n:125, E:22.2% |
| `bacteria.fna` in pieces of 3 kb, as a transcriptome | bacteria_odb12.2 | tblastn | C:17.2%, F:4.3%, n:116 |

- Windows 11 (i9-14900K, 64 GB), final ZIP, in a folder with Korean letters and spaces: Prodigal, miniprot, MetaEuk, Augustus (126 s for the seven chromosomes) and the automatic choice of a dataset through the window. The tables of miniprot and Augustus were the same as on Linux.
- Windows package under Wine 9: Prodigal, miniprot, MetaEuk and Augustus through the window, in a folder with Korean letters and spaces. With Augustus the table and the gene sequences were the same as on Linux.
- MacBook M1 (macOS 26.3.1): Prodigal, miniprot, MetaEuk and Augustus (165 s for the seven chromosomes) and the automatic choice of a dataset, with SEPP, through the window. The tables of miniprot and Augustus were the same as on Linux. The automatic choice stayed at bacteria_odb12.2, so the download of a closer dataset was not tested. The last two fixes were tested in a patched copy of the app, not in the final ZIP.
- Augustus stops on the small `eukaryota.fna` with a message, because it finds too few genes to learn from. The original stops there too.
- The other eight programs were not changed and not tested again.
- macOS, Intel: built, but not run.

## What was checked in 0.3.1 (2026-12-30)

- Windows 11, i9-14900K, 64 GB: the examples of all eight programs, NextDenovo to NextPolish and fastp to FastQC and GenomeScope passed, with 8 threads and with the suggested 28 of 32. Together they took 138 s and 96 s.
- Same PC: NextDenovo assembled the E. coli RS II reads (all of SRR1284073) into one contig of 4,652,863 bp in 81 s with the suggested 28 threads, peak 6.3 GB; with 8 threads 162 s and 3.9 GB. Runs that last for hours were not tested.
- Same PC: `folders.py`, `resources.py`, `language.py` and `memory_guard.py` passed.
- macOS, Apple silicon: the examples of all eight programs, both continued runs and `folders.py`, `resources.py`, `language.py` passed on a MacBook M1 (16 GB).
- macOS, Intel: built, but not run.

## What was checked in 0.3 (2026-12-27)

- Windows: the examples of all eight programs passed through the window under Wine 9 on Linux.
- macOS, Apple silicon: the examples of all eight programs and the language switch passed on a MacBook M1 (macOS 26.3.1).
- macOS, Intel: built, but not run.

## Full E. coli data

Reads: HiFi SRR10971019 50x, RS II SRR1284073 100x, public ONT R10 data 100x, Illumina SRR13921555 60x.

Accuracy (MUMmer dnadiff against the reference MG1655):

| Assembly | Contigs | Length | Identity |
|---|---|---|---|
| wtdbg2 HiFi | 1 | 4,642,816 | 99.992% |
| NextDenovo HiFi | 1 | 4,656,221 | 99.989% |
| Flye HiFi | 1 | 4,642,499 | 99.992% |
| wtdbg2 RS II | 16 | 4,723,037 | 99.974% |
| NextDenovo RS II | 1 | 4,652,854 | 99.965% |
| NextDenovo RS II + NextPolish (Illumina) | 1 | 4,652,920 | 99.989% |

Time and peak memory on a Mac mini M4 (24 GB, version 0.2.1):

| Run | Seconds | Peak GB |
|---|---|---|
| NextDenovo RS II | 136 | 5.85 |
| NextPolish RS II | 272 | 5.57 |
| Flye HiFi | 104 | 2.41 |
| Flye ONT | 241 | 3.68 |
| Flye RS II | 263 | 10.58 |

## Memory savings in Flye (0.2.3)

Peak memory on x86 Linux with 4 threads:

| Data | Before | 0.2.3 |
|---|---|---|
| RS II 100x | 10.49 GB | 3.42 GB |
| ONT R10 100x | 3.61 GB | 2.25 GB |
| HiFi 50x | 2.42 GB | 1.40 GB |

For ONT and HiFi the final files are identical. For RS II with several threads the repeat stage gives one of two results; the original does the same.

## Not tested yet

- Complete assembly of genomes larger than a few Mb
- hifiasm on a real Windows PC and on a Mac, its memory with large genomes, real reads of a diploid, real Hi-C and ultra-long reads
- purge_dups on a real Windows PC, on a Mac, and with real reads of a diploid
- RagTag and ntJoin on a real Windows PC and on a Mac
- A real Intel Mac, macOS 12
