# macOS용 빌드

[English](building-macos.md) | 한국어

모두 리눅스에서 교차 컴파일합니다. 맥이나 Xcode는 필요 없습니다.

1. `pip install ziglang==0.17.1`, `cargo install apple-codesign` (0.29.0), `apt install nasm openjdk-21-jdk-headless`
2. `macos/build.sh macos-arm64 BUILD`, 이어서 `macos/build.sh macos-arm64 BUILD busco`. BUSCO의 나머지 프로그램은 [ports/busco/mac/README.md](../ports/busco/mac/README.md)대로 모읍니다
3. `python3 -m ziglang cc -target aarch64-macos.12.0 -O2 macos/launcher.c -s -o BUILD/AssemblyStudio`
4. `macos/conda.py REPODATA osx-arm64 PYTHON`: conda-forge에서 Python 3.13과 필요한 라이브러리를 내려받습니다
   (REPODATA: https://conda.anaconda.org/conda-forge/osx-arm64/repodata.json.zst).
5. macOS용 wheel인 PySide6-Essentials 6.9.3, shiboken6 6.9.3, psutil 7.2.2, numpy 2.5.5, igraph 1.0.0, texttable 1.7.8를 WHEELS에 풀고,
   conda-forge의 osx-arm64용 `openjdk` 21 패키지도 풉니다. JMODS는 그 안의 `lib/jvm/jmods` 폴더입니다 (FastQC에 필요한 작은 Java를 여기서 만듭니다).
6. `python3 macos/package.py BUILD PYTHON WHEELS JMODS RCODESIGN OUT arm64 BUSCO_WHEELS BUSCO_PROGRAMS`
   (BUSCO_WHEELS: `pip download --only-binary=:all: --no-deps --platform macosx_11_0_arm64 --platform macosx_10_13_universal2 --python-version 3.13 -r ports/busco/requirements.txt -d BUSCO_WHEELS`)

`macos/build.sh linux-arm64 DIR`은 같은 코드를 같은 컴파일러로 ARM 리눅스용으로 만들고(qemu에서 실행),
`macos/build.sh linux-x64 DIR`은 gcc로 비교 기준을 만듭니다. `tests/run_all_macos.py`는 맥에서 창을 통해 예제를 돌립니다.

리눅스와 다른 점:
- `macos/mac_compat.[ch]`를 모든 곳에 포함합니다: 스레드 스택 16 MB, 2 GB가 넘는 read/write, 순서가 유지되는 qsort, glibc의 rand.
- SSE 코드는 sse2neon(`macos/include`)으로 돌립니다. `-ffp-contract=off`로 부동소수점 결과를 x86과 같게 유지합니다.
- `-fms-volatile`: wtdbg2는 스레드 사이에서 volatile 변수로 데이터를 넘기는데, 이 옵션이 없으면 x86에서만 안전합니다.
- wtdbg2: 중첩 함수를 clang block으로 바꿨고(`thread.h`), 메모리와 CPU 수는 macOS에서 읽습니다(`mem_share.h`).
- 엔진은 `app/studio/macguard.py`가 시작합니다. 창이 사라지면 엔진을 끝내고, 우선순위를 낮춥니다.

## Intel 맥 (macOS 12~26)

같은 순서에서 다음만 다릅니다: `macos/build.sh macos-x64 BUILD`, launcher는 `-target x86_64-macos.12.0`, `macos/conda.py REPODATA osx-64 PYTHON`
(osx-64의 repodata), wheel은 `macosx_10_9_x86_64`(psutil), `macosx_10_13_x86_64`(numpy), `macosx_10_15_x86_64`(igraph), openjdk는 osx-64용, `python3 macos/package.py BUILD PYTHON WHEELS JMODS RCODESIGN OUT x64`. BUSCO는 넣지 않습니다.

- 엔진은 SSE4.2와 popcnt까지만 쓰고 AVX는 쓰지 않습니다. macOS 12가 돌아가는 가장 오래된 맥인 2013년 Mac Pro에 AVX2가 없기 때문입니다.
- `macos/build.sh linux-x64-zig DIR`은 같은 코드를 같은 컴파일러와 libc++로 x86 리눅스용으로 만듭니다. 맥 없이 시험할 때 씁니다.
- `macos/intel-test/`는 Claude 없이 맥에서 돌리는 시험 도구입니다. AssemblyStudio.app, run_test.command, README.txt를 한 폴더에 두고 나머지는 `test/`에 넣습니다.
