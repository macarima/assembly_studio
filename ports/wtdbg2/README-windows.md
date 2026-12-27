# wtdbg2 2.5 for native Windows (no WSL)

Based on https://github.com/ruanjue/wtdbg2 commit b77c565 (GPLv3). Bundled for polishing: minimap2 2.28 (MIT),
samtools/htslib 1.21 (MIT/BSD; view, sort, merge, index only; no regex in filter expressions).

- Build on Linux: `apt install mingw-w64 libz-mingw-w64-dev && win/build.sh`, then `win/install_engine.sh DEST`.
- `wtdbg2_run.py run.json` replaces wtdbg2.pl. It resumes finished steps.
- `win/win_compat.[ch]`: shared with the NextDenovo port. `win/win_main.c`: also expands `@@file` arguments and sets the
  1 ms timer. `win/wt_win.[ch]`: waiting, locks, big blocks that grow in place, open_memstream, rand48, write checks.
- Not available: sharing a kbm index between processes (`kbm2 -R index start`).

Changes that also apply to Linux: CR LF input, .gz files opened one at a time, damaged .gz input stops the run,
lost wake-ups in thread.h.

With `-t 1` the output is identical to Linux. With more threads wtdbg2 depends on timing, on Linux too.
With many threads and few reads the contigs even get shorter (bundled example, 32 threads, original Linux build: 231-300 kb in
25 runs), so wtdbg2_run.py limits the threads of the assembly step for small data. The other steps always use all threads.
