# Porting notes

English | [한국어](porting-notes.ko.md)

## Adding a program

1. Create a subclass of `Assembler` in `app/studio/assemblers/` and add it to the list in `__init__.py`. `section` sets its place in the list on the left (preprocessing, assembly, polishing, post-processing / scaffolding, assessment), `group` an optional smaller heading inside the section (`GROUPS`), and the window builds the form from `fields()`.
   For a program that runs several commands in turn, use `ScriptTool` in `steps.py` and `ports/common/steps.py`. Fill in `follows()` and `from_run()` to get a button below the result of the previous step.
2. Put the source in `ports/<id>/` and write `win/build.sh` and `win/install_engine.sh`. The app looks for programs in `engines/<id>/`.
3. Add it to `windows/build.sh`, `windows/package.sh`, `macos/build.sh` and `macos/install_engines.sh`.

To work on the window alone from the source folder, set `STUDIO_ROOT` to an unpacked package (the folder with `engines` and `examples`) and run `python app/main.py`.

## Windows

- Memory from `malloc` counts as committed even if it is never touched. Large, sparsely used buffers use `nd_lazy_malloc` of `win_compat` (NextDenovo example: 8.6 GB instead of 33 GB).
- `fd_seek()` of htslib calls `lseek()` on pipes too, which can lose data. This happens only on real Windows, not under Wine.
- `long` has 32 bits. File positions and sizes use 64-bit types.
- No bash, fork or symbolic links. Python connects the pipes directly.
- Tests under Wine need an existing `XDG_RUNTIME_DIR` and `LC_ALL=C.UTF-8`. If "free(): invalid pointer" appears, pass only the needed variables with `env -i`.

## macOS

- zig sets `NDEBUG` when optimizing. NextDenovo and NextPolish do real work inside `assert()`, so they need `-UNDEBUG`.
- A mutex filled with zeros does not lock on macOS. Always call `pthread_mutex_init`.
- Code whose threads signal each other through `volatile` variables needs `-fms-volatile` on ARM.
- clang has no nested functions, so those of wtdbg2 became blocks.
- The defaults are 512 KB of stack per thread and 256 open files; both are raised.
- `std::sort` of libc++ uses `it[n]` when it falls back to heap sort. Flye's iterator moved itself there and the program stopped.

## Preprocessing programs and Racon

- GenomeScope depends on R and `minpack.lm`, so its calculation was rewritten with numpy (`ports/genomescope/genomescope`). It follows the original down to the LM iterations, and for ploidy 1 to 3 the output is the same as the original's. For ploidy 4 and above, if the peaks are not clear, rounding can make the result differ within the original's margin of error.
- fastp writes the command it was run with into its JSON file as it is, and the backslashes of Windows paths broke the JSON. They are now escaped.
- FastQC is still Java and comes with a Java of about 50 MB made with `jlink`. Fast5 input was removed. Java on Windows does not start if the path of the app has non-ASCII letters such as Korean; only then it is copied once to `%LOCALAPPDATA%\AssemblyStudio` (or `%PROGRAMDATA%`, if that path has such letters too) and runs from there.
- The fastp report normally loads plotly from the internet. The run script puts the bundled plotly into the report.
- `std::sort` does not define the order of equal values, so Racon's results differ between libc++ and libstdc++. `ports/racon/src/gnu_sort.hpp` uses the order of libstdc++.
- Objects compiled for AVX2 are linked last. The linker keeps the first copy of a shared inline function, so if they came first the program would crash on computers without AVX2.
- `stat()` on Windows does not find paths with Korean letters. Use `ports/common/utf8_stat.h`.

## hifiasm

- `ports/hifiasm/src` is hifiasm 0.25.0. Two kinds of changes: `long` became `int64_t` or `long long`, because it has 32 bits on Windows (also in the formats of printf), and `sys.cpp` reads time and memory of the process on Windows.
- `port.h` is included in front of every source file. It splits `fread` and `fwrite` of more than 256 MB, ends the program when a file could not be written completely, and writes `X.bin` under the name `X.bin.part` until it is complete. hifiasm goes on from these files and does not notice one that was cut off.
- Windows: blocks of 32 MB and more come from `wt_malloc` of wtdbg2, so that they grow in place as on Linux.
- hifiasm ends with code 0 after a wrong option. `run_hifiasm.py` checks that the assembly is there.
- `run_hifiasm.py` chooses the size of the bloom filter (`-f`) from the amount of reads. The default of 37 needs 16 GB. Further options of the user come last, so they win.
- The results do not depend on the number of threads.

## purge_dups

- The five C programs of 1.2.6 are used with the minimap2 of wtdbg2. `run_purge_dups.py` runs the steps of the manual of purge_dups; the original script needs the job manager `runner`.
- Changes: 64-bit counts in `PB.stat` (`long` has 32 bits on Windows), an array in `calcuts` that was one element too short, a check for incomplete files when the disk is full, an empty `dups.bed` in `get_seqs`, and contig names with `:` or `-` in `purge_dups`. For other names the output is the same as the original's.
- `purge_dups` sorts records with equal keys, so it needs the stable `qsort` of `win_compat` and `mac_compat`.
- Everything after the alignments takes little time and always runs. Its settings are `resource` fields, so the window offers to resume after a change of the cutoffs.
- `ngscstat` (short reads) is left out: its author calls it untested.
- The example is simulated (`test_data/simulate.py`), because it must be small and its answer known.

## RagTag and ntJoin

- `ports/common/scaffold.py` holds what both share. To suggest a closeness it aligns 200 pieces of 20 kb of the assembly to the reference with `minimap2 -cx asm20` and takes the median of `de`.
- RagTag needs pysam only to read FASTA files and to call samtools. `ports/ragtag/ragtag/pysam.py` does both, with the samtools 1.9 of NextPolish. `patch` and `merge` were left out; without them networkx is not needed.
- RagTag's presets asm5 and asm10 give the same placement, because it aligns without base-level alignment (`-c`). The difference between them is in the scores of the alignment.
- ntJoin: `src/indexlr.cpp` replaces `indexlr` of btllib with the same hash functions and the same output, `_portable.py` replaces bedtools and the FASTA reader of btllib, and `run_ntjoin.py` replaces the makefile. python-igraph and texttable come as wheels (`pylib.sh`). The Mann-Kendall test (`mkt`) was left out.
- ntJoin numbers its scaffolds in the order of Python's sets. `PYTHONHASHSEED=0` makes that the same in every run.
- Changed in ntJoin: `get_adjusted_sequence` stores the gap that it writes, so that AGP and path file match the FASTA file after an overlap was trimmed.
- Contigs are not cut by default (`--no_cut`), other than in the original.
- The example is made from real yeast genomes, see `ports/ragtag/test_data/make_example.py`.

## BUSCO

- BUSCO has its own page (`app/studio/busco/`), because it works through a list of jobs. `ports/busco/busco` is the original Python code; `_portable.py` holds what differs on Windows and the Mac: threads instead of a process pool, hard links, LF line ends, names of temporary files. With `BUSCO_THREADS=1` Linux takes the same way, so most of it can be tested there.
- `bbstats` replaces the Java program `stats.sh`. MetaEuk runs its steps as shell scripts, for which Windows gets a small BusyBox as `sh.exe`.
- Augustus: `_augustus_scripts.py` replaces the Perl scripts `gff2gbSmallDNA.pl` and `new_species.pl`; the output is the same. `optimize_augustus.pl` (BUSCO's `--long`) was not ported.
- Augustus writes what it learns into its configuration folder. Every run gets a copy in its output folder (`augustus_config`, removed at the end), with the species that it needs from `species.zip`.
- The results of Augustus depend on the random numbers of the C library and on the order of equal records, so `glibc_rand.h` and `stable_qsort.c` give the ones of Linux.
- `pp_scoring.cc` of Augustus moved an iterator before the first element of a map. GCC's library forgives it, clang's crashes; the patch fixes it.
- BLAST takes a space in a path for the start of another file. It runs in the output folder and gets relative paths. `makeblastdb` still checks its result with the whole path and then reports an error although the database is complete; BUSCO accepts this one error.
- BLAST reports each use to NCBI unless `BLAST_USAGE_REPORT=false` is set, as it is here.
- NCBI's manifest files next to the Windows programs are replaced, so that paths may have Korean letters.
- SEPP and pplacer do not exist for Windows. There the automatic choice compares only the datasets of bacteria, archaea and eukaryotes.

## Results that change from run to run

The originals on Linux do the same. Fix the number of threads when comparing.

- wtdbg2, Flye: with several threads
- NextDenovo: with a different number of jobs or order of input files
- NextPolish: with a different `parallel_jobs` (example: 111,535 or 111,536 bp)

## Patches

[patches/](patches/) has the changes that may also help the original programs, as separate files. All of them are already in the source of this repository.

## Texts in the window (Korean/English)

- Write both languages where the text is used: `T('한국어', 'English')` (`app/studio/lang.py`).
- Texts that stay on the screen must be set with `say(widget, 'setText', '한국어', 'English')` or `follow()`, so that they change at once with the language.
- Do not store `T()` in class or module variables: it would keep the language of the moment the program was loaded. Use properties, as for `summary` and `stages`.
- After a change, run `tests/language.py`. It finds Korean left in the English window and texts that are too wide.
