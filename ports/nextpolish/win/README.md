# NextPolish 1.4.1, native Windows port

Build: `apt install mingw-w64 libz-mingw-w64-dev && win/build.sh`; install: `win/install_engine.sh DEST`.


Changes against upstream
- no bash, fork or symlinks: `lib/paralleltask`, `lib/tpool.py`; contigs are written in input order, not in random order
- 64-bit file offsets in bwa and minimap2, UTF-8 paths, lazily committed sort buffers, no lseek on pipes in htslib
- the genome may be gzipped or have CRLF line ends
- `deltmp = no` really keeps files; task 3 no longer crashes with long reads and deltmp
- nextpolish1.py lowers its thread count when the contigs would not fit into the free memory (350 bytes per base)
- no version check over the network; new option `sort_memory` (samtools sort -m, default 2g)
- samtools split and tview, and bwa shm, are left out

Test: `python -X utf8 test.py` in `test/` (unzip both archives into one folder). It prints SAME when the MD5 equals the Linux result:
- bundled example, task 551212: 03dc9f0eb1d4b8dee59c2ffa966bd614
- simulated 500 kb, task 55661212, run three times: e052fb811595a9728d53d26ca2143b4b
The same example through the window (example button, any thread count) should give 111,535 bp in 2 contigs.
