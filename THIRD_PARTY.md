# 포함된 다른 프로그램

`ports/`의 소스는 원본을 Windows와 macOS에서 돌도록 고친 것입니다 (2026년 12월). 각 폴더에 원래 라이선스 파일이 있습니다.

| 위치 | 프로그램 | 라이선스 |
|---|---|---|
| `ports/nextdenovo` | [NextDenovo](https://github.com/Nextomics/NextDenovo) 2.5.2, Nextomics | GPLv3 |
| `ports/nextpolish` | [NextPolish](https://github.com/Nextomics/NextPolish) 1.4.1, Nextomics | GPLv3 |
| `ports/wtdbg2` | [wtdbg2](https://github.com/ruanjue/wtdbg2) 2.5, Jue Ruan | GPLv3 |
| `ports/flye` | [Flye](https://github.com/mikolmogorov/Flye) 2.9.7, Mikhail Kolmogorov | BSD-3-Clause |
| 각 프로그램 안의 `minimap2` | [minimap2](https://github.com/lh3/minimap2) 2.17(수정판), 2.22, 2.24, 2.28 | MIT |
| 각 프로그램 안의 `samtools`, `htslib` | [samtools, htslib](https://www.htslib.org) 1.9, 1.21 | MIT/BSD |
| `ports/nextpolish/util/bwa` | [BWA](https://github.com/lh3/bwa) 0.7.17 | GPLv3 |
| `ports/flye/lib` | LEMON, libcuckoo, intervaltree | 각 폴더의 LICENSE |
| `macos/include` | [sse2neon](https://github.com/DLTcollab/sse2neon) | MIT |
| `macos/zlib` | [zlib](https://zlib.net) | zlib |

저장소에는 없고 배포 파일에만 들어가는 것: Python 3.13 (PSF License), PySide6/Qt (LGPLv3), psutil (BSD).
원본과 달라진 점은 `ports/*/win/README.md`, `ports/wtdbg2/README-windows.md`, [docs/porting-notes.md](docs/porting-notes.md)에 있습니다.
