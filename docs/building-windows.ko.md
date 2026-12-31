# Windows용 빌드

[English](building-windows.md) | 한국어

리눅스(Ubuntu 24.04에서 확인)에서 mingw-w64로 교차 컴파일합니다.

```
sudo apt install mingw-w64 libz-mingw-w64-dev nasm cmake openjdk-21-jdk-headless zip unzip
windows/build.sh                      # 실행 파일과 모든 엔진. 하나만: windows/build.sh flye
windows/package.sh PY_DIR WHEEL_DIR JMODS BUSCO_WHEELS OUT
```

- `PY_DIR`: [NuGet python 3.13](https://www.nuget.org/packages/python) 패키지를 푼 뒤 그 안의 `tools/`
- `WHEEL_DIR`: win_amd64용 wheel. `pip download --only-binary=:all: --no-deps --platform win_amd64 --python-version 3.13 -d WHEEL_DIR PySide6-Essentials==6.9.3 shiboken6==6.9.3 psutil numpy==2.5.5 igraph==1.0.0 texttable==1.7.8`
- `JMODS`: Windows용 JDK 21의 `jmods` 폴더. conda-forge의 `openjdk` 21 (win-64) 패키지를 풀면 `Library/lib/jvm/jmods`에 있습니다. FastQC에 필요한 작은 Java를 여기서 만듭니다. 리눅스에 설치한 JDK와 주 버전이 같아야 합니다.
- `BUSCO_WHEELS`: `ports/busco/requirements.txt`에 적힌 wheel. `pip download --only-binary=:all: --no-deps --platform win_amd64 --python-version 3.13 -r ports/busco/requirements.txt -d BUSCO_WHEELS`
- 빌드하는 동안 Augustus와 BusyBox의 소스를 GitHub에서, BLAST 프로그램을 NCBI에서 내려받습니다 (`ports/busco/fetch.sh`에 버전과 체크섬이 정해져 있습니다).
- 결과는 `OUT/AssemblyStudio/`이며, 압축하면 그대로 배포 파일이 됩니다. 마지막 커밋의 소스가 `source/`에 함께 들어가므로, 커밋한 뒤에 포장하세요.

PySide6는 6.9.3을 씁니다. 더 새 Qt는 Wine 9에 없는 `icuuc.dll`이 필요해서 리눅스에서 시험할 수 없습니다.

## 버전 번호

`windows/launcher.rc`, 설명서(`windows/README-*.txt`, `macos/README-*.txt`), `macos/package.py`, `README.md`, `README.ko.md`를 함께 바꿉니다.
