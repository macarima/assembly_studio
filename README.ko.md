# Assembly Studio

[English](README.md) | 한국어

리드 전처리부터 롱리드 게놈 조립, 다듬기(Polishing), 후처리, 완성도 평가까지 필요한 프로그램을 창 하나에서 골라 쓰는 Windows·macOS 데스크톱 앱입니다. WSL, 가상 머신, 별도 설치 없이 압축만 풀면 실행됩니다.

| 단계 | 프로그램 | 하는 일 | 원본 버전 | 라이선스 |
|---|---|---|---|---|
| 전처리 | [fastp](https://github.com/OpenGene/fastp) | 숏리드 어댑터·저품질 부분 제거 | 1.4.0 | MIT |
| 전처리 | [FastQC](https://github.com/s-andrews/FastQC) | 리드 품질 검사 | 0.13.0 | GPLv3 |
| 전처리 | [GenomeScope 2.0](https://github.com/tbenavi1/genomescope2.0) | k-mer로 게놈 크기, 이형접합도, 반복 비율 추정 (R 코드를 Python으로 옮김) | 2.1 | Apache-2.0 |
| 전처리 | [KMC](https://github.com/refresh-bio/KMC) | GenomeScope에 넣을 k-mer 세기 | 3.2.4 | GPLv3 |
| 조립 | [NextDenovo](https://github.com/Nextomics/NextDenovo) | 긴 리드 교정과 조립 | 2.5.2 | GPLv3 |
| 조립 | [wtdbg2](https://github.com/ruanjue/wtdbg2) | 빠른 긴 리드 조립 | 2.5 (`b77c565`) | GPLv3 |
| 조립 | [Flye](https://github.com/mikolmogorov/Flye) | 긴 리드 조립 | 2.9.7 | BSD-3-Clause |
| 조립 | [hifiasm](https://github.com/chhylp123/hifiasm) | PacBio HiFi·ONT R10 리드를 일배체형별로 조립 | 0.25.0 | MIT |
| 다듬기 | [NextPolish](https://github.com/Nextomics/NextPolish) | 조립 결과 다듬기 (짧은/긴 리드) | 1.4.1 | GPLv3 |
| 다듬기 | [Racon](https://github.com/isovic/racon) | 롱리드로 빠르게 다듬기 | 1.5.0 | MIT |
| 후처리/스캐폴딩 | [purge_dups](https://github.com/dfguan/purge_dups) | 이배체 조립 결과에서 haplotig와 겹침을 리드 깊이로 찾아 빼기 | 1.2.6 | MIT |
| | [RagTag](https://github.com/malonge/RagTag) | 근연종 게놈에 정렬해 컨티그를 순서대로 이어 스캐폴드 만들기 | 2.1.1 | MIT |
| | [ntJoin](https://github.com/BirolLab/ntJoin) | 같은 일을 minimizer로, 레퍼런스 여러 개도 가능 | 1.1.7 | GPLv3 |
| 게놈 평가 | [BUSCO](https://gitlab.com/ezlab/busco) | 게놈, 단백질, 전사체의 완성도 평가 (Windows와 Apple silicon) | 6.1.0 | MIT |
| 게놈 평가 | [miniprot](https://github.com/lh3/miniprot), [MetaEuk](https://github.com/soedinglab/metaeuk), [Prodigal](https://github.com/hyattpd/Prodigal), [Augustus](https://github.com/Gaius-Augustus/Augustus) | BUSCO에 필요한 유전자 찾기 | 0.18, 7, 2.6.3, 3.6.0 | MIT, GPLv3, GPLv3, Artistic |

현재 버전은 **0.5**입니다. 바뀐 내용은 [CHANGELOG.ko.md](CHANGELOG.ko.md)에 있습니다.

## 주요 기능

- 리드 파일을 끌어다 놓고 리드 종류와 게놈 크기만 정하면, 컴퓨터 사양에 맞는 작업 수와 스레드 수를 채워 줍니다.
- 중지하거나 오류로 멈춘 작업은 같은 저장 폴더에서 이어서 실행합니다.
- 한 단계가 끝나면 버튼 하나로 결과를 다음 프로그램에 넘깁니다. 예: fastp에서 FastQC로, 조립 결과를 NextPolish, Racon, purge_dups, RagTag, ntJoin으로.
- BUSCO: ODB 데이터셋을 메뉴에서 받고, 여러 작업을 차례로 실행하고, 결과를 HTML 리포트로 저장합니다. 조립 결과는 버튼 하나로 BUSCO에 넘깁니다.
- 전처리 프로그램의 보고서는 인터넷 없이 브라우저에서 열립니다.
- purge_dups: 리드 깊이 그래프에서 기준값을 확인하고, 정렬을 다시 하지 않고 다른 기준값을 시험할 수 있습니다.
- RagTag와 ntJoin: 레퍼런스가 얼마나 가까운지 재서 설정을 골라 줍니다.
- 자주 쓰는 설정을 이름 붙여 저장하고, 직접 쓴 `run.cfg`(NextDenovo, NextPolish)를 불러옵니다.
- 화면을 한국어와 영어로 바꿀 수 있습니다.
- 프로그램마다 예제 데이터가 들어 있어 바로 시험할 수 있습니다.

## 지원 환경

| 운영체제 | 확인한 범위 |
|---|---|
| Windows 10/11, 64비트 | 0.3.1은 Windows 11(i9-14900K, 64 GB)에서 여덟 프로그램의 예제와 대장균 전체 데이터(NextDenovo) 실행. 0.4는 같은 PC에서 BUSCO를 네 가지 유전자 찾기로 실행 |
| macOS 12 이상, Apple silicon | M1, M4에서 대장균 전체 데이터 조립 (0.2.1). 0.3.1은 M1에서 여덟 프로그램의 예제 실행. 0.4는 M1에서 BUSCO를 네 가지 유전자 찾기로 실행 |
| macOS 12 이상, Intel | 0.3부터는 빌드만 하고 실행하지 않음. 이전 버전은 M1의 Rosetta에서만 확인 |

수 Mb를 넘는 큰 게놈은 아직 끝까지 시험하지 않았습니다. 측정값은 [docs/testing.ko.md](docs/testing.ko.md)에 있습니다.

## 사용법

바로 실행할 수 있는 ZIP 파일은 [릴리스 페이지](https://github.com/macarima/assembly_studio/releases/latest)에서 내려받을 수 있습니다. 직접 만들려면 아래 [빌드](#빌드)를 보세요.

실행 방법과 결과 파일 위치는 배포 파일에 들어 있는 설명서와 같습니다.

- [Windows](windows/README-ko.txt)
- [macOS, Apple silicon](macos/README-ko.txt)
- [macOS, Intel](macos/README-intel-ko.txt)

## 폴더 구조

```
app/        창 프로그램 (Python, PySide6). 모든 운영체제가 같은 소스를 씁니다
  studio/assemblers/   프로그램별 입력 양식과 실행 방법
  studio/busco/        BUSCO 화면: 데이터셋, 작업 목록, 리포트
ports/      Windows와 macOS에서 돌도록 고친 프로그램들의 소스
  <프로그램>/win/       Windows용 호환 코드와 빌드 스크립트
windows/    Windows 실행 파일, 빌드와 포장 스크립트, 설명서
macos/      macOS 호환 코드, 빌드와 포장 스크립트, 설명서, Intel 맥 시험 도구
tests/      창을 통해 예제를 돌리는 시험
docs/       빌드 방법, 포팅 기록, 시험 결과, 원본에도 쓸 수 있는 패치
```

## 빌드

Windows용과 macOS용 모두 리눅스에서 교차 컴파일합니다.

- [Windows용 빌드](docs/building-windows.ko.md)
- [macOS용 빌드](docs/building-macos.ko.md)

새 프로그램을 추가하거나 포팅 코드를 고칠 때는 [docs/porting-notes.ko.md](docs/porting-notes.ko.md)를 먼저 보세요.

## 라이선스

Assembly Studio는 [GPLv3](LICENSE)입니다. `ports/` 안의 프로그램은 다른 분들이 만든 것을 고친 것으로, 각각 원래 라이선스를 따릅니다. 목록은 [THIRD_PARTY.ko.md](THIRD_PARTY.ko.md)에 있습니다.

논문에 결과를 쓸 때는 사용한 프로그램의 원래 논문을 인용해 주세요. 인용 정보는 각 프로그램의 원본 저장소에 있습니다.
