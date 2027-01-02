# hifiasm in Assembly Studio

- `src/`: [hifiasm](https://github.com/chhylp123/hifiasm) 0.25.0 with the changes described in [docs/porting-notes.md](../../docs/porting-notes.md). `Output.cpp` is left out; the original does not use it either.
- `port.h`, `port.cpp`: what differs on Windows and macOS
- `run_hifiasm.py`: runs hifiasm and writes its contigs as FASTA files
- `win/build.sh`: build for Windows; the one for macOS is in `macos/build.sh`
