# 시험

[English](testing.md) | 한국어

## 예제 돌리기

창을 통해 예제를 실행하고 시간, 최대 메모리, MD5를 보여 줍니다. 배포 폴더에 든 Python으로 실행합니다.

```
runtime\python.exe -X utf8 tests\run_all_windows.py APPFOLDER OUT
AssemblyStudio.app/Contents/Resources/runtime/bin/python3 tests/run_all_macos.py OUT
```

- `tests/guiex.py`: 프로그램 하나의 예제
- `tests/handoff.py`: NextDenovo 예제를 조립한 뒤 NextPolish로 이어서 다듬기 (창이 채워 준 폴더 사용)
- `tests/preprocess.py`: fastp 예제를 돌리고 버튼으로 FastQC, GenomeScope, NextPolish에 이어 주기
- `tests/purge.py`: Racon 예제를 다듬고 버튼으로 purge_dups에 이어 준 뒤, 기준값을 바꿔 다시 실행하기
- `tests/scaffold.py`: Racon 예제를 다듬고 버튼으로 RagTag에 이어 준 뒤, RagTag 예제를 돌리고, 빈칸 추정을 켜서 이어서 실행하고, ntJoin으로 이어 주기
- `tests/cfgrun.py`: 설정 파일 불러오기와 자주 쓰는 설정
- `tests/folders.py`: 다른 프로그램으로 이어갈 때의 저장 폴더 검사. `language.py`처럼 엔진이 필요 없습니다
- `tests/resources.py`: 여러 사양의 컴퓨터에 제안하는 작업 수, 스레드, 메모리와, 메모리 부족으로 중지하는 조건을 확인합니다. 엔진이 필요 없고 리눅스에서도 됩니다.
- `tests/memory_guard.py`: 메모리가 부족하면 실행이 중지되고 엔진이 남지 않는지 (Windows). 메모리가 부족한 것처럼 꾸미기만 하고 실제로 채우지는 않습니다.
- `tests/busco.py`: BUSCO의 시험용 게놈과 조립 결과 넘기기. 데이터셋 `bacteria_odb12.2`와 `eukaryota_odb12.2`가 든 폴더가 필요합니다
- `tests/language.py`: 한국어/영어 전환과 빠진 번역 검사. 엔진 없이 리눅스에서도 돌아갑니다: `QT_QPA_PLATFORM=offscreen python3 tests/language.py app`
- `macos/intel-test/`: Claude 없이 맥에서 직접 돌리는 시험 도구. 스레드 수를 고정했을 때의 기준 MD5가 `evaluate.py`에 있습니다.

## 예제의 정상 결과

| 프로그램 | 컨티그 | 길이 |
|---|---|---|
| fastp | - | 리드 112,428개 |
| FastQC | - | 파일 2개, 실패 없음 |
| GenomeScope | - | 게놈 크기 113,446~113,609 bp |
| NextDenovo | 1 | 약 305 kb |
| NextPolish | 2 | 약 111.5 kb |
| wtdbg2 | 1 | 약 301 kb |
| Flye | 4 | 약 417 kb |
| hifiasm | 1 | 419,332 bp (MD5 `74cf7029`, 스레드 수와 무관) |
| Racon | 2 | 111,285 bp (MD5 `20f15920`, 스레드 수와 무관) |
| purge_dups | 2 | 250,010 bp (MD5 `0049c617`, 스레드 수와 무관) |
| RagTag | 스캐폴드 3, 컨티그 2 | 862,668 bp (MD5 `b82903b1`) |
| ntJoin | 스캐폴드 3 | 892,175 bp (MD5 `b8cf0ea2`) |

## 0.5에서 확인한 것 (개발 중)

purge_dups를 Linux의 원본 1.2.6(커밋 f14dae1)과 비교했습니다. 데이터는 모의로 만든 이배체 조립 결과 두 가지로, 예제(320 kb, HiFi와 비슷한 리드)와 중복 24개를 심은 효모 게놈 3.84 Mb(Nanopore와 비슷한 리드)입니다.

- 깊이, 기준값, 중복 목록, FASTA 두 개까지 모든 파일이 원본과 같았습니다 (`-e`를 쓸 때와 안 쓸 때 모두). Wine 9에서 돌린 Windows용 프로그램과, macOS 버전과 같은 컴파일러로 만든 Linux용 프로그램도 같았습니다. 심어 둔 중복은 모두 찾았습니다.
- 컨티그 이름에 ":"나 "-"가 있을 때와 중복이 없는 조립 결과: 원본은 좌표가 틀리거나 멈추지만 이 버전은 그렇지 않습니다.
- Wine 9에서 Windows 패키지를 한글과 공백이 있는 폴더에 두고, 창으로 예제와 `tests/purge.py`를 실행했습니다.
- macOS(두 프로세서 모두): 컴파일은 되지만 실행해 보지 않았습니다.
- 확인하지 않은 것: 실제 Windows PC, 실제 맥, 실제 이배체 리드, 더 큰 게놈.

RagTag 2.1.1과 ntJoin 1.1.7을 Linux에서 bioconda의 원본과 비교했습니다. 조립 결과로는 실제 효모 게놈인 *S. cerevisiae* SK1과 *S. paradoxus*를 컨티그로 잘라 썼고, 레퍼런스는 *S. cerevisiae* S288C입니다.

- RagTag의 `correct`와 `scaffold`를 asm5, asm10, asm20으로 실행: AGP, FASTA, 신뢰도, 통계 파일이 원본과 같았습니다. Nanopore와 비슷한 리드로 끊을 곳을 확인하게 했을 때도 끊은 곳이 같았습니다.
- ntJoin을 자르기를 켜고 끄고, 레퍼런스 하나와 두 개, 여러 k와 w로 실행: 스캐폴드, path 파일, AGP가 원본과 같았습니다. 그 뒤 버그 하나를 고쳤습니다. 겹침을 잘라 낸 곳에서 AGP의 빈칸 길이가 FASTA와 맞지 않던 것입니다. 스캐폴드는 여전히 원본과 같습니다.
- Wine 9에서 돌린 Windows용 프로그램은 예제, 레퍼런스 두 개를 쓴 SK1, 리드를 넣은 `correct`에서 Linux와 같은 스캐폴드를 냈습니다. macOS 버전과 같은 컴파일러로 만든 Linux용 프로그램도 예제 결과가 같았습니다.
- 놓인 비율과, 이어진 곳이 맞는지 (실제로 이웃한 컨티그가 맞는 방향으로 이어졌는지):

| 조립 결과 | S288C와의 차이 | 프로그램 | 놓인 비율 | 맞게 / 틀리게 이은 곳 |
|---|---|---|---|---|
| SK1 | 0.7% | RagTag | 99.0% | 199 / 3 |
| SK1 | 0.7% | ntJoin, "가까움" | 98.5% | |
| *S. paradoxus* | 11% | RagTag | 99.0~99.2% | 196 / 6~7 |
| *S. paradoxus* | 11% | ntJoin, "조금 멂" | 96.7% | 177 / 2 |
| *S. paradoxus* | 11% | ntJoin, "아주 가까움" | 75.7% | |

- 모의로 만든 200 Mb 게놈에서 메모리: ntJoin 0.9 GB("아주 가까움")와 2.1 GB("조금 멂"), minimap2 정렬 1.8 GB.
- Wine 9에서 Windows 패키지를 한글과 공백이 있는 폴더에 두고, 창으로 두 예제와 `tests/scaffold.py`, `tests/language.py`를 실행했습니다.
- macOS(두 프로세서 모두): ntJoin의 `indexlr`이 컴파일은 되지만 아무것도 실행해 보지 않았습니다.
- 확인하지 않은 것: 실제 Windows PC, 실제 맥, 200 Mb보다 큰 게놈.

### hifiasm

Linux에서 gcc로 빌드한 원본 0.25.0과 비교했습니다. 리드는 대장균 게놈 일부로 만든 모의 데이터입니다. 하나는 1.5 Mb 이배체(차이 0.8%)에 HiFi·ONT R10과 비슷한 리드, 다른 하나는 두 벌이 똑같은 구간과 30 kb 반복 서열을 넣은 더 어려운 1.06 Mb 이배체에 Hi-C와 초장 리드입니다.

- 여섯 가지 방식에서 컨티그, 그래프, BED, 겹침 파일이 모두 원본과 같았습니다: HiFi, ONT(`--ont`), HiFi+Hi-C, HiFi+초장 리드(`--dual-scaf --telo-m`), 셋 모두, `--primary -l0`. Wine 9에서 돌린 Windows 프로그램과, 맥 버전 컴파일러로 만든 Linux 빌드가 모두 그렇습니다. 일부 `.bin` 파일에는 값을 정하지 않은 바이트가 있어 원본끼리도 실행마다 다릅니다.
- 예제와 Hi-C 실행은 Apple silicon용 코드를 Linux용으로 빌드해 ARM 에뮬레이터에서 돌려도 같았습니다. 실제 맥에서는 `long double`이 64비트라 Hi-C로 나눈 결과가 조금 다를 수 있습니다.
- `-f 0`, `-f 28`, `-f 30`은 겹침과 컨티그가 같습니다.
- 대장균 전체 HiFi 리드(서열 231 Mb, 스레드 4개): 길이 4,642,499 bp의 원형 컨티그 하나, 136초, 메모리 0.62 GB (Wine). Linux의 원본과 결과가 같았습니다.
- Wine 9의 Windows 창(한글과 빈칸이 든 폴더): 예제, 그리고 Hi-C와 초장 리드를 넣은 이배체. 저장된 리드에서 이어하기와, 저장하던 중에 멈춘 뒤 이어하기.

## 0.4에서 확인한 것 (2026-12-30)

리눅스에서 원본 BUSCO 6.1.0과 원래의 Perl 스크립트로 얻은 결과와 비교했습니다. 네 경우 모두 유전자 전체 표가 같았습니다.

| 입력 | 데이터셋 | 유전자 찾기 | 결과 |
|---|---|---|---|
| 효모 전체 게놈 | eukaryota_odb12.2 | Augustus | C:96.0%, n:125 |
| 효모 염색체 일곱 개 | eukaryota_odb12.2 | Augustus | C:28.8%, n:125 |
| 예제의 `eukaryota.fna` | eukaryota_odb12.2 | miniprot | C:7.2%, F:0.8%, n:125, E:22.2% |
| `bacteria.fna`를 3 kb씩 잘라 전사체로 | bacteria_odb12.2 | tblastn | C:17.2%, F:4.3%, n:116 |

- Windows 11(i9-14900K, 64 GB)에서 최종 ZIP으로, 한글과 빈칸이 있는 폴더에서 창을 통해 Prodigal, miniprot, MetaEuk, Augustus(염색체 일곱 개에 126초), 데이터셋 자동 선택을 실행했습니다. miniprot과 Augustus의 표는 리눅스와 같았습니다.
- Windows 배포판을 Wine 9에서 실행: 한글과 빈칸이 있는 폴더에서 창을 통해 Prodigal, miniprot, MetaEuk, Augustus 실행. Augustus는 표와 유전자 서열이 리눅스와 같았습니다.
- MacBook M1 (macOS 26.3.1): 창을 통해 Prodigal, miniprot, MetaEuk, Augustus(염색체 일곱 개에 165초)와 SEPP를 쓰는 데이터셋 자동 선택을 실행했습니다. miniprot과 Augustus의 표는 리눅스와 같았습니다. 자동 선택은 bacteria_odb12.2에 머물러서, 더 가까운 데이터셋을 내려받는 단계는 시험하지 못했습니다. 마지막으로 고친 두 곳은 최종 ZIP이 아니라 같은 내용으로 고친 앱에서 시험했습니다.
- 작은 예제 `eukaryota.fna`에서는 학습할 유전자가 모자라 Augustus가 안내문을 내고 멈춥니다. 원본도 여기서 멈춥니다.
- 나머지 여덟 프로그램은 바뀌지 않아 다시 시험하지 않았습니다.
- macOS, Intel: 빌드만 하고 실행하지 않았습니다.

## 0.3.1에서 확인한 범위 (2026-12-30)

- Windows 11, i9-14900K, 64 GB: 여덟 프로그램의 예제, NextDenovo에서 NextPolish로 이어하기, fastp에서 FastQC와 GenomeScope로 이어하기를 스레드 8개와 자동 설정(32개 중 28개)으로 실행해 모두 통과. 전부 합쳐 138초와 96초 걸렸습니다.
- 같은 PC에서 NextDenovo로 대장균 RS II 리드(SRR1284073 전체)를 조립: 자동 설정(28스레드)으로 81초, 메모리 최대 6.3 GB에 4,652,863 bp 컨티그 1개. 8스레드로는 162초, 3.9 GB. 몇 시간씩 걸리는 실행은 시험하지 않았습니다.
- 같은 PC에서 `folders.py`, `resources.py`, `language.py`, `memory_guard.py`도 통과.
- macOS Apple silicon용: MacBook M1(16 GB)에서 여덟 프로그램의 예제, 이어하기 두 가지, `folders.py`, `resources.py`, `language.py` 통과.
- macOS Intel용: 빌드만 하고 실행하지 않았습니다.

## 0.3에서 확인한 범위 (2026-12-27)

- Windows용: 리눅스의 Wine 9에서 여덟 프로그램의 예제를 창으로 실행해 모두 통과.
- macOS Apple silicon용: MacBook M1 (macOS 26.3.1)에서 여덟 프로그램의 예제와 언어 전환 통과.
- macOS Intel용: 빌드만 하고 실행하지 않았습니다.

## 대장균 전체 데이터

리드: HiFi SRR10971019 50x, RS II SRR1284073 100x, ONT R10 공개 데이터 100x, Illumina SRR13921555 60x.

정확도 (MUMmer dnadiff, 기준 서열 MG1655):

| 조립 | 컨티그 | 길이 | 일치율 |
|---|---|---|---|
| wtdbg2 HiFi | 1 | 4,642,816 | 99.992% |
| NextDenovo HiFi | 1 | 4,656,221 | 99.989% |
| Flye HiFi | 1 | 4,642,499 | 99.992% |
| wtdbg2 RS II | 16 | 4,723,037 | 99.974% |
| NextDenovo RS II | 1 | 4,652,854 | 99.965% |
| NextDenovo RS II + NextPolish (Illumina) | 1 | 4,652,920 | 99.989% |

Mac mini M4 (24 GB, 0.2.1)에서 걸린 시간과 최대 메모리:

| 실행 | 초 | 최대 GB |
|---|---|---|
| NextDenovo RS II | 136 | 5.85 |
| NextPolish RS II | 272 | 5.57 |
| Flye HiFi | 104 | 2.41 |
| Flye ONT | 241 | 3.68 |
| Flye RS II | 263 | 10.58 |

## Flye 메모리 절감 (0.2.3)

x86 리눅스, 4스레드, 최대 메모리:

| 데이터 | 이전 | 0.2.3 |
|---|---|---|
| RS II 100x | 10.49 GB | 3.42 GB |
| ONT R10 100x | 3.61 GB | 2.25 GB |
| HiFi 50x | 2.42 GB | 1.40 GB |

ONT와 HiFi는 최종 파일이 완전히 같습니다. RS II는 스레드가 여러 개면 repeat 단계 결과가 두 가지로 나오며, 원본도 같습니다.

## 아직 시험하지 않은 것

- 수 Mb를 넘는 게놈의 전체 조립
- 실제 Windows PC와 맥에서의 hifiasm, 큰 게놈에서의 메모리, 실제 이배체 리드, 실제 Hi-C와 초장 리드
- 실제 Windows PC와 맥에서의 purge_dups, 실제 이배체 리드
- 실제 Windows PC와 맥에서의 RagTag와 ntJoin
- 실제 Intel 맥, macOS 12
