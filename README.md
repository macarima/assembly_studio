# Assembly Studio

한국어 | [English](README.en.md)

긴 리드 게놈 조립 프로그램 네 개를 창 하나에서 골라 쓰는 Windows·macOS 데스크톱 앱입니다. WSL, 가상 머신, 별도 설치 없이 압축만 풀면 실행됩니다.

| 프로그램 | 하는 일 | 원본 버전 | 라이선스 |
|---|---|---|---|
| [NextDenovo](https://github.com/Nextomics/NextDenovo) | 긴 리드 교정과 조립 | 2.5.2 | GPLv3 |
| [NextPolish](https://github.com/Nextomics/NextPolish) | 조립 결과 다듬기 (짧은/긴 리드) | 1.4.1 | GPLv3 |
| [wtdbg2](https://github.com/ruanjue/wtdbg2) | 빠른 긴 리드 조립 | 2.5 (`b77c565`) | GPLv3 |
| [Flye](https://github.com/mikolmogorov/Flye) | 긴 리드 조립 | 2.9.7 | BSD-3-Clause |

현재 버전은 **0.2.4**입니다. 바뀐 내용은 [CHANGELOG.md](CHANGELOG.md)에 있습니다.

## 주요 기능

- 리드 파일을 끌어다 놓고 리드 종류와 게놈 크기만 정하면, 컴퓨터 사양에 맞는 작업 수와 스레드 수를 채워 줍니다.
- 중지하거나 오류로 멈춘 작업은 같은 저장 폴더에서 이어서 실행합니다.
- 조립이 끝나면 버튼 하나로 NextPolish에서 이어서 다듬습니다.
- 자주 쓰는 설정을 이름 붙여 저장하고, 직접 쓴 `run.cfg`(NextDenovo, NextPolish)를 불러옵니다.
- 화면을 한국어와 영어로 바꿀 수 있습니다.
- 프로그램마다 예제 데이터가 들어 있어 바로 시험할 수 있습니다.

## 지원 환경

| 운영체제 | 확인한 범위 |
|---|---|
| Windows 10/11, 64비트 | Windows 11에서 예제 전체 실행. 0.2.3에서는 설정 불러오기와 저장을 확인 |
| macOS 12 이상, Apple silicon | M1, M4에서 대장균 전체 데이터 조립 (0.2.1). 0.2.3은 M1에서 Flye와 설정 기능 확인 |
| macOS 12 이상, Intel | M1의 Rosetta에서만 확인. 실제 Intel 맥에서는 아직 시험하지 않음 |

수 Mb를 넘는 큰 게놈은 아직 끝까지 시험하지 않았습니다. 측정값은 [docs/testing.md](docs/testing.md)에 있습니다.

## 사용법

이 저장소에는 소스만 있고, 바로 실행할 수 있는 압축 파일은 들어 있지 않습니다. 직접 만들려면 아래 [빌드](#빌드)를 보세요.

실행 방법과 결과 파일 위치는 배포 파일에 들어 있는 설명서와 같습니다.

- [Windows](windows/README-ko.txt)
- [macOS, Apple silicon](macos/README-ko.txt)
- [macOS, Intel](macos/README-intel-ko.txt)

## 폴더 구조

```
app/        창 프로그램 (Python, PySide6). 모든 운영체제가 같은 소스를 씁니다
  studio/assemblers/   프로그램별 입력 양식과 실행 방법
ports/      Windows와 macOS에서 돌도록 고친 네 프로그램의 소스
  <프로그램>/win/       Windows용 호환 코드와 빌드 스크립트
windows/    Windows 실행 파일, 빌드와 포장 스크립트, 설명서
macos/      macOS 호환 코드, 빌드와 포장 스크립트, 설명서, Intel 맥 시험 도구
tests/      창을 통해 예제를 돌리는 시험
docs/       빌드 방법, 포팅 기록, 시험 결과, 원본에도 쓸 수 있는 패치
```

## 빌드

Windows용과 macOS용 모두 리눅스에서 교차 컴파일합니다.

- [Windows용 빌드](docs/building-windows.md)
- [macOS용 빌드](docs/building-macos.md)

새 프로그램을 추가하거나 포팅 코드를 고칠 때는 [docs/porting-notes.md](docs/porting-notes.md)를 먼저 보세요.

## 라이선스

Assembly Studio는 [GPLv3](LICENSE)입니다. `ports/` 안의 프로그램은 다른 분들이 만든 것을 고친 것으로, 각각 원래 라이선스를 따릅니다. 목록은 [THIRD_PARTY.md](THIRD_PARTY.md)에 있습니다.

논문에 결과를 쓸 때는 사용한 조립 프로그램의 원래 논문을 인용해 주세요. 인용 정보는 각 프로그램의 원본 저장소에 있습니다.
