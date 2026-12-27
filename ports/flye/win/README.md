# Flye 2.9.7 for native Windows

Changes to upstream tag 2.9.7 (https://github.com/mikolmogorov/Flye, BSD-3-Clause):

- `win/`: mingw-w64 build (`win/build.sh`), UTF-8/long path and binary-mode wrappers, glibc-compatible `rand()`,
  a samtools with only `view sort index depth`, `run_flye.py` launcher, `install_engine.sh DEST`.
- Python: no bash or shell; pipes are connected directly, spaces in paths work, files are written with LF.
- C++: `thread_local` objects with destructors replaced (`src/common/thread_storage.h`), 32-bit `long` fixes, `|` separates read files.
- samtools/htslib: `lseek()` on a pipe is refused on Windows; the sort buffer is committed on demand.
- Resume: an interrupted polishing step no longer leaves duplicated bubbles or old sort files behind.
- `<<<DONE: stage` lines in the log.

Run: `python -X utf8 run_flye.py --nano-hq reads.fastq.gz -g 5m -o out -t 16`
