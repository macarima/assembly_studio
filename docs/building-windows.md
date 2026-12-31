# Building for Windows

English | [한국어](building-windows.ko.md)

Everything is cross-compiled on Linux (checked on Ubuntu 24.04) with mingw-w64.

```
sudo apt install mingw-w64 libz-mingw-w64-dev nasm cmake openjdk-21-jdk-headless zip unzip
windows/build.sh                      # launcher and all engines; only one: windows/build.sh flye
windows/package.sh PY_DIR WHEEL_DIR JMODS BUSCO_WHEELS OUT
```

- `PY_DIR`: the folder `tools/` of the unpacked [NuGet package python 3.13](https://www.nuget.org/packages/python)
- `WHEEL_DIR`: wheels for win_amd64. `pip download --only-binary=:all: --no-deps --platform win_amd64 --python-version 3.13 -d WHEEL_DIR PySide6-Essentials==6.9.3 shiboken6==6.9.3 psutil numpy==2.5.5 igraph==1.0.0 texttable==1.7.8`
- `JMODS`: the `jmods` folder of a JDK 21 for Windows. In the unpacked conda-forge package `openjdk` 21 (win-64) it is `Library/lib/jvm/jmods`. The small Java that FastQC needs is made from it. The JDK installed on Linux must have the same major version.
- `BUSCO_WHEELS`: the wheels of `ports/busco/requirements.txt`. `pip download --only-binary=:all: --no-deps --platform win_amd64 --python-version 3.13 -r ports/busco/requirements.txt -d BUSCO_WHEELS`
- The build downloads the sources of Augustus and BusyBox from GitHub and NCBI's BLAST programs (`ports/busco/fetch.sh`, versions and checksums are fixed there).
- The result is `OUT/AssemblyStudio/`; zip it and it is the release file. The source of the last commit goes into `source/`, so commit before packaging.

PySide6 stays at 6.9.3: newer versions of Qt need `icuuc.dll`, which Wine 9 does not have, so they cannot be tested on Linux.

## Version number

Change it together in `windows/launcher.rc`, the manuals (`windows/README-*.txt`, `macos/README-*.txt`), `macos/package.py`, `README.md` and `README.ko.md`.
