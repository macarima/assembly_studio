# Assembly Studio

English | [한국어](README.ko.md)

A desktop app for Windows and macOS that runs everything from read preprocessing to long-read genome assembly, polishing, post-processing and assessment from one window. Unpack it and start: no WSL, no virtual machine, no installation.

| Step | Program | What it does | Original version | License |
|---|---|---|---|---|
| Preprocessing | [fastp](https://github.com/OpenGene/fastp) | Trims adapters and poor quality from short reads | 1.4.0 | MIT |
| Preprocessing | [FastQC](https://github.com/s-andrews/FastQC) | Checks read quality | 0.13.0 | GPLv3 |
| Preprocessing | [GenomeScope 2.0](https://github.com/tbenavi1/genomescope2.0) | Genome size, heterozygosity and repeats from k-mers (R code rewritten in Python) | 2.1 | Apache-2.0 |
| Preprocessing | [KMC](https://github.com/refresh-bio/KMC) | Counts the k-mers for GenomeScope | 3.2.4 | GPLv3 |
| Assembly | [NextDenovo](https://github.com/Nextomics/NextDenovo) | Corrects and assembles long reads | 2.5.2 | GPLv3 |
| Assembly | [wtdbg2](https://github.com/ruanjue/wtdbg2) | Fast long-read assembly | 2.5 (`b77c565`) | GPLv3 |
| Assembly | [Flye](https://github.com/mikolmogorov/Flye) | Long-read assembly | 2.9.7 | BSD-3-Clause |
| Assembly | [hifiasm](https://github.com/chhylp123/hifiasm) | Assembles PacBio HiFi or ONT R10 reads into separate haplotypes | 0.25.0 | MIT |
| Polishing | [NextPolish](https://github.com/Nextomics/NextPolish) | Polishes an assembly (short and long reads) | 1.4.1 | GPLv3 |
| Polishing | [Racon](https://github.com/isovic/racon) | Fast polishing with long reads | 1.5.0 | MIT |
| Post-processing / Scaffolding | [purge_dups](https://github.com/dfguan/purge_dups) | Removes haplotigs and overlaps from a diploid assembly by read depth | 1.2.6 | MIT |
| | [RagTag](https://github.com/malonge/RagTag) | Orders contigs into scaffolds along a related genome, by alignment | 2.1.1 | MIT |
| | [ntJoin](https://github.com/BirolLab/ntJoin) | The same with minimizers, also with several references | 1.1.7 | GPLv3 |
| Assessment | [BUSCO](https://gitlab.com/ezlab/busco) | Completeness of a genome, protein set or transcriptome (Windows and Apple silicon) | 6.1.0 | MIT |
| Assessment | [miniprot](https://github.com/lh3/miniprot), [MetaEuk](https://github.com/soedinglab/metaeuk), [Prodigal](https://github.com/hyattpd/Prodigal), [Augustus](https://github.com/Gaius-Augustus/Augustus) | Find the genes for BUSCO | 0.18, 7, 2.6.3, 3.6.0 | MIT, GPLv3, GPLv3, Artistic |

The current version is **0.5**. Changes are listed in [CHANGELOG.md](CHANGELOG.md).

## Features

- Drop your read files, set read type and genome size, and the app fills in jobs and threads that suit your computer.
- A run that was stopped or failed resumes from the same output folder.
- One button hands a finished result to the next program, for example from fastp to FastQC, or an assembly to NextPolish, Racon, purge_dups, RagTag or ntJoin.
- BUSCO: download ODB datasets from a menu, queue several jobs, and save the results as an HTML report. An assembly goes to BUSCO with one button.
- Reports of the preprocessing programs open in the browser without internet.
- purge_dups: a plot of the read depth shows the cutoffs, and other cutoffs can be tried without aligning the reads again.
- RagTag and ntJoin: the app measures how close the reference is and chooses the settings.
- Save settings you use often under a name, and load your own `run.cfg` (NextDenovo, NextPolish).
- The window is available in Korean and English.
- Every program comes with example data for a quick try.

## Supported systems

| System | What was checked |
|---|---|
| Windows 10/11, 64-bit | 0.3.1: examples of all eight programs and full E. coli data in NextDenovo on Windows 11 (i9-14900K, 64 GB). 0.4: BUSCO with all four gene finders on the same PC |
| macOS 12 or later, Apple silicon | Full E. coli data on M1 and M4 (0.2.1). 0.3.1: examples of all eight programs on M1. 0.4: BUSCO with all four gene finders on M1 |
| macOS 12 or later, Intel | Versions since 0.3 were built but not run. Earlier versions ran only through Rosetta on an M1 |

Genomes larger than a few Mb have not been run to the end yet. Measurements are in [docs/testing.md](docs/testing.md).

## Use

Download the ready-to-run ZIP files from the [release page](https://github.com/macarima/assembly_studio/releases/latest). To build them yourself, see [Building](#building).

The manuals in the archives explain how to start the app and where the results are:

- [Windows](windows/README-en.txt)
- [macOS, Apple silicon](macos/README-en.txt)
- [macOS, Intel](macos/README-intel-en.txt)

## Folders

```
app/        the window (Python, PySide6), the same source for all systems
  studio/assemblers/   form and start of each program
  studio/busco/        page of BUSCO: datasets, job queue, report
ports/      source of the programs, changed to run on Windows and macOS
  <program>/win/       compatibility code and build scripts for Windows
windows/    Windows launcher, build and packaging scripts, manuals
macos/      macOS compatibility code, build and packaging scripts, manuals, test kit for Intel Macs
tests/      tests that run the examples through the window
docs/       building, porting notes, test results, patches that also apply to the originals
```

## Building

Both the Windows and the macOS version are cross-compiled on Linux.

- [Building for Windows](docs/building-windows.md)
- [Building for macOS](docs/building-macos.md)

Read [docs/porting-notes.md](docs/porting-notes.md) before you add a program or change the ported code.

## License

Assembly Studio is under the [GPLv3](LICENSE). The programs in `ports/` are changed versions of other people's work and keep their own licenses, listed in [THIRD_PARTY.md](THIRD_PARTY.md).

If you publish results, please cite the original papers of the programs you used. Their repositories say how.
