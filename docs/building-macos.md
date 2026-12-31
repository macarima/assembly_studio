# Building for macOS

English | [한국어](building-macos.ko.md)

Everything is cross-compiled on Linux; no Mac or Xcode is needed.

1. `pip install ziglang==0.17.1` and `cargo install apple-codesign` (0.29.0); `apt install nasm openjdk-21-jdk-headless`.
2. `macos/build.sh macos-arm64 BUILD`, then `macos/build.sh macos-arm64 BUILD busco`. The other programs of BUSCO are collected as described in [ports/busco/mac/README.md](../ports/busco/mac/README.md)
3. `python3 -m ziglang cc -target aarch64-macos.12.0 -O2 macos/launcher.c -s -o BUILD/AssemblyStudio`
4. `macos/conda.py REPODATA osx-arm64 PYTHON` downloads Python 3.13 and its libraries from conda-forge
   (REPODATA: https://conda.anaconda.org/conda-forge/osx-arm64/repodata.json.zst).
5. Unpack the macOS wheels of PySide6-Essentials 6.9.3, shiboken6 6.9.3, psutil 7.2.2, numpy 2.5.5, igraph 1.0.0 and texttable 1.7.8 into WHEELS,
   and the `openjdk` 21 package of conda-forge for osx-arm64; JMODS is its folder `lib/jvm/jmods` (FastQC gets a small Java made from it).
6. `python3 macos/package.py BUILD PYTHON WHEELS JMODS RCODESIGN OUT arm64 BUSCO_WHEELS BUSCO_PROGRAMS`
   (BUSCO_WHEELS: `pip download --only-binary=:all: --no-deps --platform macosx_11_0_arm64 --platform macosx_10_13_universal2 --python-version 3.13 -r ports/busco/requirements.txt -d BUSCO_WHEELS`)

`macos/build.sh linux-arm64 DIR` builds the same code with the same compiler for ARM Linux (runs under qemu), and
`macos/build.sh linux-x64 DIR` builds the reference with gcc. `tests/run_all_macos.py` runs the examples through the window on a Mac.

What differs from Linux:
- `macos/mac_compat.[ch]` is included everywhere: 16 MB thread stacks, read/write above 2 GB, stable qsort and glibc's rand.
- SSE code runs through sse2neon (`macos/include`). `-ffp-contract=off` keeps floating point results equal to x86.
- `-fms-volatile`: wtdbg2 passes data between threads with volatile flags, which is only safe on x86 without it.
- wtdbg2: nested functions became clang blocks (`thread.h`); memory and CPU counts come from macOS (`mem_share.h`).
- `app/studio/macguard.py` starts the engines: ends them when the window dies, lowers the priority.

## Intel Macs (macOS 12 to 26)

Same steps with these differences: `macos/build.sh macos-x64 BUILD`; launcher with `-target x86_64-macos.12.0`; `macos/conda.py REPODATA osx-64 PYTHON`
(repodata of osx-64); the wheels `macosx_10_9_x86_64` (psutil), `macosx_10_13_x86_64` (numpy) and `macosx_10_15_x86_64` (igraph); openjdk of osx-64; `python3 macos/package.py BUILD PYTHON WHEELS JMODS RCODESIGN OUT x64`. BUSCO is left out.

- The engines use SSE4.2 and popcnt, no AVX: the oldest Mac with macOS 12, the 2013 Mac Pro, has no AVX2.
- `macos/build.sh linux-x64-zig DIR` builds the same code with the same compiler and libc++ for x86 Linux, to test it without a Mac.
- `macos/intel-test/` is the test kit for a Mac without Claude: put AssemblyStudio.app, run_test.command and README.txt in one folder, the rest in `test/`.
