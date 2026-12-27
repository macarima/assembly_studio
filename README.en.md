# Assembly Studio

[한국어](README.md) | English

A desktop app for Windows and macOS that runs four programs for long-read genome assembly from one window. Unpack it and start: no WSL, no virtual machine, no installation.

| Program | What it does | Original version | License |
|---|---|---|---|
| [NextDenovo](https://github.com/Nextomics/NextDenovo) | Corrects and assembles long reads | 2.5.2 | GPLv3 |
| [NextPolish](https://github.com/Nextomics/NextPolish) | Polishes an assembly (short and long reads) | 1.4.1 | GPLv3 |
| [wtdbg2](https://github.com/ruanjue/wtdbg2) | Fast long-read assembly | 2.5 (`b77c565`) | GPLv3 |
| [Flye](https://github.com/mikolmogorov/Flye) | Long-read assembly | 2.9.7 | BSD-3-Clause |

The current version is **0.2.4**. Changes are listed in [CHANGELOG.md](CHANGELOG.md) (in Korean).

## Features

- Drop your read files, set read type and genome size, and the app fills in jobs and threads that suit your computer.
- A run that was stopped or failed resumes from the same output folder.
- One button continues a finished assembly in NextPolish.
- Save settings you use often under a name, and load your own `run.cfg` (NextDenovo, NextPolish).
- The window is available in Korean and English.
- Every program comes with example data for a quick try.

## Supported systems

| System | What was checked |
|---|---|
| Windows 10/11, 64-bit | All examples on Windows 11. In 0.2.3, loading and saving settings |
| macOS 12 or later, Apple silicon | Full E. coli data on M1 and M4 (0.2.1). In 0.2.3, Flye and the setting features on M1 |
| macOS 12 or later, Intel | Only through Rosetta on an M1, not yet on a real Intel Mac |

Genomes larger than a few Mb have not been run to the end yet. Measurements are in [docs/testing.md](docs/testing.md) (in Korean).

## Use

This repository holds the source only, not the ready-to-run archives. To build them yourself, see [Building](#building).

The manuals in the archives explain how to start the app and where the results are:

- [Windows](windows/README-en.txt)
- [macOS, Apple silicon](macos/README-en.txt)
- [macOS, Intel](macos/README-intel-en.txt)

## Folders

```
app/        the window (Python, PySide6), the same source for all systems
  studio/assemblers/   form and start of each program
ports/      source of the four programs, changed to run on Windows and macOS
  <program>/win/       compatibility code and build scripts for Windows
windows/    Windows launcher, build and packaging scripts, manuals
macos/      macOS compatibility code, build and packaging scripts, manuals, test kit for Intel Macs
tests/      tests that run the examples through the window
docs/       building, porting notes, test results, patches that also apply to the originals
```

## Building

Both the Windows and the macOS version are cross-compiled on Linux.

- [Building for Windows](docs/building-windows.md) (in Korean)
- [Building for macOS](docs/building-macos.md)

## License

Assembly Studio is under the [GPLv3](LICENSE). The programs in `ports/` are changed versions of other people's work and keep their own licenses, listed in [THIRD_PARTY.md](THIRD_PARTY.md).

If you publish results, please cite the original papers of the assemblers you used. Their repositories say how.
