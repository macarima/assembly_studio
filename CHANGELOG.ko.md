# 바뀐 내용

[English](CHANGELOG.md) | 한국어

세 배포판(Windows, macOS Apple silicon, macOS Intel)은 0.2.3부터 같은 번호와 같은 기능으로 나옵니다.

## 다음 버전
- 결과 아래의 [...에서 이어서] 버튼을 누르면 다음 프로그램의 저장 폴더를 이전 작업 폴더 안의 새 폴더로 채웁니다.
- 고른 저장 폴더에 다른 프로그램의 결과나 이번에 입력으로 쓸 결과가 있으면, 그 안에 새 폴더를 만들어 저장할지 묻습니다.
  전에는 처음부터 실행하는 선택만 있었고, NextDenovo에서 NextPolish로 이어갈 때 그것을 고르면 조립 결과가 옮겨져 실행이 실패했습니다.

## 0.3 (2026-12-27)
- 프로그램 목록을 전처리, 조립, 다듬기(Polishing) 세 부분으로 나눴습니다.
- 전처리: fastp 1.4.0, FastQC 0.13.0, GenomeScope 2.1(k-mer는 KMC 3.2.4로 셈)을 추가했습니다. 결과 보고서를 브라우저에서 봅니다.
- 다듬기: Racon 1.5.0을 추가했습니다.
- 결과 아래의 버튼으로 다음 프로그램에 결과를 넘깁니다. fastp로 정리한 리드는 FastQC, GenomeScope, NextPolish로, 조립 결과는 NextPolish와 Racon으로 갑니다.
- NextDenovo, NextPolish, wtdbg2, Flye는 0.2.4와 같습니다.

## 0.2.4 (2026-12-27)
- 화면, 메시지, 설명서를 한국어와 영어로 제공합니다. 왼쪽 아래에서 고르며, 실행 중에도 바꿀 수 있습니다.
- 처음에는 컴퓨터의 언어를 따릅니다. 한국어가 아니면 영어로 열립니다.
- 네 프로그램(엔진)은 0.2.3과 같습니다.

## 0.2.3 (2026-12-26)
- Flye의 메모리 사용량을 줄였습니다. 대장균 RS II 100x 기준 10.5 GB에서 3.4 GB로 줄었습니다.
- 자주 쓰는 설정을 이름 붙여 저장하고 불러옵니다.
- NextDenovo와 NextPolish의 `run.cfg`, 앱에서 내보낸 `.json`, 이전 실행의 `studio.json`을 불러옵니다.

## 0.2.2 (2026-12-26, Windows)
- NextDenovo와 NextPolish의 컨티그 교정(`ctg_cns`)이 메모리를 덜 씁니다. 결과는 같습니다.

## 0.2.1 (2026-12-26)
- Windows: 남은 메모리가 약 7.7 GB보다 적을 때 NextDenovo가 컨티그를 잃던 문제를 고쳤습니다.
- macOS: Flye가 실제 데이터의 repeat 단계에서 멈추던 문제를 고치고, `ctg_cns` 메모리를 줄였습니다.
- macOS Intel용이 처음 나왔습니다.

## 0.2 (2026-12-26)
- NextPolish, wtdbg2, Flye를 추가하고, 조립 결과를 NextPolish로 이어서 다듬는 버튼을 넣었습니다.
- Windows: 파이프에서 데이터를 잃을 수 있던 htslib 문제를 고쳤습니다.
- macOS Apple silicon용이 처음 나왔습니다.

## 0.1 (2026-12-26)
- NextDenovo의 Windows 네이티브 포팅과 창 프로그램 첫 버전입니다.

0.2와 그 이전 버전은 위의 문제가 있으니 쓰지 마세요.
